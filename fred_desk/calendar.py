"""US economic calendar for the next N days (expected / previous when available)."""

from __future__ import annotations

import json
import re
import ssl
from dataclasses import asdict, dataclass
from datetime import date, datetime, timedelta, timezone
from html import unescape
from pathlib import Path
from zoneinfo import ZoneInfo

import httpx

from fred_desk.paths import CACHE_DIR

CACHE_PATH = CACHE_DIR / "calendar_cache.json"
CACHE_TTL = timedelta(minutes=30)
DEFAULT_HORIZON_DAYS = 15
CT = ZoneInfo("America/Chicago")
ET = ZoneInfo("America/New_York")

INVESTING_URL = (
    "https://www.investing.com/economic-calendar/Service/getCalendarFilteredData"
)
USA_COUNTRY_ID = "5"
INVESTING_TZ_ID = "8"

IMPACT_MAP = {
    "bull1": "Low",
    "bull2": "Medium",
    "bull3": "High",
}

FF_WEEK_URLS = (
    "https://nfs.faireconomy.media/ff_calendar_thisweek.json",
    "https://cdn-nfs.faireconomy.media/ff_calendar_thisweek.json",
)

BROWSER_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)


@dataclass(frozen=True)
class EconomicEvent:
    when: datetime
    country: str
    impact: str
    title: str
    actual: str
    forecast: str
    previous: str
    source: str


@dataclass
class CalendarResult:
    events: list[EconomicEvent]
    fetched_at: datetime
    source: str
    error: str | None = None
    horizon_days: int = DEFAULT_HORIZON_DAYS


def ssl_verify() -> ssl.SSLContext | bool:
    try:
        import truststore

        return truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    except Exception:
        return True


def _clean_html(value: str) -> str:
    text = re.sub(r"<[^>]+>", "", value or "")
    return unescape(re.sub(r"\s+", " ", text)).strip()


def _as_ct(when: datetime) -> datetime:
    if when.tzinfo is None:
        when = when.replace(tzinfo=ET)
    return when.astimezone(CT)


def _parse_investing_rows(html: str) -> list[EconomicEvent]:
    rows = re.findall(r'<tr id="eventRowId_.*?/tr>', html, flags=re.S)
    events: list[EconomicEvent] = []
    for row in rows:
        dt_match = re.search(r'data-event-datetime="([^"]+)"', row)
        bull = re.search(r'data-img_key="(bull\d)"', row)
        name = re.search(r'data-name\s*=\s*"([^"]+)"', row)
        currency = re.search(
            r"flagCur[^>]*>.*?</span>\s*([A-Z]{3})\s*</td>",
            row,
            flags=re.S,
        )
        actual_m = re.search(r'id="eventActual_[^"]*"[^>]*>(.*?)</td>', row, re.S)
        forecast_m = re.search(r'id="eventForecast_[^"]*"[^>]*>(.*?)</td>', row, re.S)
        previous_m = re.search(r'id="eventPrevious_[^"]*"[^>]*>(.*?)</td>', row, re.S)
        if not dt_match or not name:
            continue
        try:
            when = datetime.strptime(dt_match.group(1), "%Y/%m/%d %H:%M:%S")
        except ValueError:
            continue
        impact = IMPACT_MAP.get(bull.group(1) if bull else "", "Low")
        events.append(
            EconomicEvent(
                when=_as_ct(when),
                country=(currency.group(1) if currency else "USD"),
                impact=impact,
                title=unescape(name.group(1)).strip(),
                actual=_clean_html(actual_m.group(1) if actual_m else ""),
                forecast=_clean_html(forecast_m.group(1) if forecast_m else ""),
                previous=_clean_html(previous_m.group(1) if previous_m else ""),
                source="Investing.com",
            )
        )
    events.sort(key=lambda event: event.when)
    return events


def _fetch_investing(client: httpx.Client, start: date, end: date) -> list[EconomicEvent]:
    response = client.post(
        INVESTING_URL,
        data={
            "country[]": [USA_COUNTRY_ID],
            "importance[]": ["2", "3"],
            "dateFrom": start.isoformat(),
            "dateTo": end.isoformat(),
            "timeZone": INVESTING_TZ_ID,
            "timeFilter": "timeRemain",
            "currentTab": "custom",
            "limit_from": "0",
        },
    )
    response.raise_for_status()
    payload = response.json()
    html = payload.get("data") or ""
    if not isinstance(html, str) or not html.strip():
        raise RuntimeError("empty calendar payload from Investing.com")
    return _parse_investing_rows(html)


def _parse_ff_events(raw: list[dict], start: date, end: date) -> list[EconomicEvent]:
    events: list[EconomicEvent] = []
    for row in raw:
        country = str(row.get("country") or "").upper()
        if country not in {"USD", "US"}:
            continue
        impact = str(row.get("impact") or "Low").title()
        if impact not in {"High", "Medium"}:
            continue
        title = str(row.get("title") or "").strip()
        date_str = str(row.get("date") or "").strip()
        if not title or not date_str:
            continue
        try:
            when = datetime.fromisoformat(date_str.replace("Z", "+00:00"))
        except ValueError:
            continue
        when = _as_ct(when)
        day = when.date()
        if day < start or day > end:
            continue
        events.append(
            EconomicEvent(
                when=when,
                country="USD",
                impact=impact,
                title=title,
                actual=str(row.get("actual") or "").strip(),
                forecast=str(row.get("forecast") or "").strip(),
                previous=str(row.get("previous") or "").strip(),
                source="Forex Factory",
            )
        )
    events.sort(key=lambda event: event.when)
    return events


def _fetch_forex_factory(
    client: httpx.Client, start: date, end: date
) -> list[EconomicEvent]:
    last_error: Exception | None = None
    for url in FF_WEEK_URLS:
        try:
            response = client.get(url)
            response.raise_for_status()
            payload = response.json()
            if not isinstance(payload, list):
                raise RuntimeError("unexpected Forex Factory payload")
            return _parse_ff_events(payload, start, end)
        except Exception as exc:  # noqa: BLE001
            last_error = exc
    raise RuntimeError(f"Forex Factory calendar failed: {last_error}")


def _load_cache(path: Path | None = None) -> CalendarResult | None:
    cache_path = path or CACHE_PATH
    if not cache_path.exists():
        return None
    try:
        raw = json.loads(cache_path.read_text(encoding="utf-8"))
        fetched_at = datetime.fromisoformat(raw["fetched_at"])
        if fetched_at.tzinfo is None:
            fetched_at = fetched_at.replace(tzinfo=timezone.utc)
        events = [
            EconomicEvent(
                when=datetime.fromisoformat(event["when"]),
                country=event["country"],
                impact=event["impact"],
                title=event["title"],
                actual=event.get("actual", ""),
                forecast=event.get("forecast", ""),
                previous=event.get("previous", ""),
                source=event.get("source", "cache"),
            )
            for event in raw.get("events", [])
        ]
        return CalendarResult(
            events=events,
            fetched_at=fetched_at,
            source=raw.get("source", "cache"),
            error=None,
            horizon_days=int(raw.get("horizon_days", DEFAULT_HORIZON_DAYS)),
        )
    except (OSError, json.JSONDecodeError, KeyError, TypeError, ValueError):
        return None


def _save_cache(result: CalendarResult, path: Path | None = None) -> None:
    cache_path = path or CACHE_PATH
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "fetched_at": result.fetched_at.isoformat(),
        "source": result.source,
        "horizon_days": result.horizon_days,
        "events": [
            {
                **asdict(event),
                "when": event.when.isoformat(),
            }
            for event in result.events
        ],
    }
    cache_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def _cache_is_fresh(result: CalendarResult) -> bool:
    fetched = result.fetched_at
    if fetched.tzinfo is None:
        fetched = fetched.replace(tzinfo=timezone.utc)
    age = datetime.now(timezone.utc) - fetched.astimezone(timezone.utc)
    return age <= CACHE_TTL


def fetch_economic_calendar(
    horizon_days: int = DEFAULT_HORIZON_DAYS,
    important_only: bool = True,
    use_cache: bool = True,
) -> CalendarResult:
    """Fetch important US economic events for the next ``horizon_days`` days."""
    if use_cache:
        cached = _load_cache()
        if cached and _cache_is_fresh(cached) and cached.horizon_days >= horizon_days:
            events = [
                event
                for event in cached.events
                if (not important_only) or event.impact in {"High", "Medium"}
            ]
            return CalendarResult(
                events=events,
                fetched_at=cached.fetched_at,
                source=f"{cached.source} (cache)",
                horizon_days=horizon_days,
            )

    start = date.today()
    end = start + timedelta(days=horizon_days)
    headers = {
        "User-Agent": BROWSER_UA,
        "Accept": "application/json, text/javascript, */*; q=0.01",
        "X-Requested-With": "XMLHttpRequest",
        "Referer": "https://www.investing.com/economic-calendar/",
        "Origin": "https://www.investing.com",
    }
    timeout = httpx.Timeout(30.0, connect=10.0)
    errors: list[str] = []
    events: list[EconomicEvent] = []
    source = ""

    with httpx.Client(
        headers=headers,
        timeout=timeout,
        follow_redirects=True,
        verify=ssl_verify(),
    ) as client:
        try:
            events = _fetch_investing(client, start, end)
            source = "Investing.com"
        except Exception as exc:  # noqa: BLE001
            errors.append(f"Investing.com: {exc}")
            try:
                events = _fetch_forex_factory(client, start, end)
                source = "Forex Factory (this week only)"
            except Exception as exc2:  # noqa: BLE001
                errors.append(f"Forex Factory: {exc2}")
                cached = _load_cache()
                if cached and cached.events:
                    return CalendarResult(
                        events=cached.events,
                        fetched_at=cached.fetched_at,
                        source=f"{cached.source} (stale cache)",
                        error="; ".join(errors),
                        horizon_days=horizon_days,
                    )
                return CalendarResult(
                    events=[],
                    fetched_at=datetime.now(timezone.utc),
                    source="none",
                    error="; ".join(errors),
                    horizon_days=horizon_days,
                )

    if important_only:
        events = [event for event in events if event.impact in {"High", "Medium"}]

    events = [event for event in events if start <= event.when.date() <= end]

    result = CalendarResult(
        events=events,
        fetched_at=datetime.now(timezone.utc),
        source=source,
        horizon_days=horizon_days,
    )
    _save_cache(result)
    return result


def format_event_when(when: datetime) -> str:
    local = when.astimezone(CT) if when.tzinfo else when.replace(tzinfo=CT)
    hour = local.strftime("%I").lstrip("0") or "12"
    return f"{local.strftime('%a %m/%d')} {hour}:{local.strftime('%M %p')} CT"


def build_calendar_briefing(result: CalendarResult) -> str:
    upcoming = [
        event
        for event in result.events
        if event.when >= datetime.now(CT)
    ]
    high = [event for event in upcoming if event.impact == "High"]
    focus_events = high[:3] if high else upcoming[:3]
    if not focus_events:
        next_line = "No remaining important US events in this window."
    else:
        parts = []
        for event in focus_events:
            expected = event.forecast or "not published yet"
            previous = event.previous or "n/a"
            parts.append(
                f"{event.title} on {format_event_when(event.when)} "
                f"(expected {expected}; previous {previous})"
            )
        next_line = "; ".join(parts) + "."
    source = result.source
    note = f" Note: {result.error}" if result.error else ""
    return "\n".join(
        [
            (
                "[b]What this calendar is[/b]  Next major US economic releases for "
                "the coming 15 days, with expected and previous values when published."
            ),
            f"[b]Next major events[/b]  {next_line}",
            (
                "[b]How to read it[/b]  High-impact prints such as jobs, CPI, PCE, "
                "GDP, and FOMC usually move rates, the dollar, and risk assets. "
                "Compare Expected with Previous before the release, then Actual after. "
                "Select a row with a Chart name to open the matching FRED report."
            ),
            (
                f"[b]Source[/b]  {len(result.events)} important events  |  {source}  |  "
                f"times in CT{note}"
            ),
        ]
    )
