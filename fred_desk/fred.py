from __future__ import annotations

import csv
import io
import json
import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from fred_desk.cache import (
    SeriesMeta,
    cache_is_fresh,
    read_cached_csv,
    read_cached_meta,
    write_cache,
)
from fred_desk.http import FetchError, fetch_text
from fred_desk.series import SOFR, SeriesConfig, series_by_id
from fred_desk.sources import fetch_external_csv, next_monday

CT = ZoneInfo("America/Chicago")

CALENDAR_DATE_RE = re.compile(
    r"(Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)\s+"
    r"(January|February|March|April|May|June|July|August|September|"
    r"October|November|December)\s+(\d{1,2}),\s+(\d{4})"
)
UPDATED_RE = re.compile(
    r'Updated:.*?title="([^"]+)"',
    re.DOTALL,
)
BLS_DATE_RE = re.compile(
    r"(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\.\s+"
    r"(\d{1,2}),\s+(\d{4})"
)
MONTHS = {
    "January": 1,
    "February": 2,
    "March": 3,
    "April": 4,
    "May": 5,
    "June": 6,
    "July": 7,
    "August": 8,
    "September": 9,
    "October": 10,
    "November": 11,
    "December": 12,
}
BLS_MONTHS = {
    "Jan": 1,
    "Feb": 2,
    "Mar": 3,
    "Apr": 4,
    "May": 5,
    "Jun": 6,
    "Jul": 7,
    "Aug": 8,
    "Sep": 9,
    "Oct": 10,
    "Nov": 11,
    "Dec": 12,
}


@dataclass(frozen=True)
class Observation:
    date: date
    value: float


@dataclass
class SeriesSnapshot:
    meta: SeriesMeta
    observations: list[Observation]


def now_ct() -> datetime:
    return datetime.now(CT)


def format_ct(moment: datetime) -> str:
    local = moment.astimezone(CT)
    hour = local.strftime("%I").lstrip("0") or "12"
    return f"{local.date().isoformat()} {hour}:{local.strftime('%M %p')} CT"


def parse_observations(csv_text: str) -> list[Observation]:
    reader = csv.DictReader(io.StringIO(csv_text))
    if not reader.fieldnames or len(reader.fieldnames) < 2:
        raise FetchError("Series CSV did not contain the expected columns")

    date_key = reader.fieldnames[0]
    value_key = reader.fieldnames[1]
    observations: list[Observation] = []
    for row in reader:
        raw_value = (row.get(value_key) or "").strip()
        raw_date = (row.get(date_key) or "").strip()
        if not raw_date or raw_value in {"", "."}:
            continue
        observations.append(
            Observation(date=date.fromisoformat(raw_date), value=float(raw_value))
        )
    if not observations:
        raise FetchError("Series CSV contained no usable observations")
    return observations


def parse_release_dates(html: str) -> list[date]:
    found: list[date] = []
    seen: set[date] = set()
    for match in CALENDAR_DATE_RE.finditer(html):
        parsed = date(int(match.group(4)), MONTHS[match.group(2)], int(match.group(3)))
        if parsed not in seen:
            seen.add(parsed)
            found.append(parsed)
    return found


def parse_bls_release_dates(html: str) -> list[date]:
    found: list[date] = []
    seen: set[date] = set()
    for match in BLS_DATE_RE.finditer(html):
        parsed = date(int(match.group(3)), BLS_MONTHS[match.group(1)], int(match.group(2)))
        if parsed not in seen:
            seen.add(parsed)
            found.append(parsed)
    return found


def fetch_release_dates(release_id: int, years: list[int]) -> list[date]:
    dates: list[date] = []
    seen: set[date] = set()
    for year in years:
        url = f"https://fred.stlouisfed.org/releases/calendar?rid={release_id}&y={year}"
        html = fetch_text(url)
        for item in parse_release_dates(html):
            if item not in seen:
                seen.add(item)
                dates.append(item)
    dates.sort()
    return dates


def fetch_bls_release_dates(url: str) -> list[date]:
    return parse_bls_release_dates(fetch_text(url))


def fetch_bea_release_dates(report_name: str) -> list[date]:
    payload = json.loads(fetch_text("https://apps.bea.gov/API/signup/release_dates.json"))
    report = payload.get(report_name) or {}
    dates: list[date] = []
    seen: set[date] = set()
    for item in report.get("release_dates") or []:
        moment = datetime.fromisoformat(str(item).replace("Z", "+00:00")).astimezone(CT)
        if moment.date() not in seen:
            seen.add(moment.date())
            dates.append(moment.date())
    dates.sort()
    return dates


def next_weekday(start: date) -> date:
    candidate = start
    while candidate.weekday() >= 5:
        candidate += timedelta(days=1)
    return candidate


def next_thursday(start: date) -> date:
    return next_weekday_on(start, 3)


def next_weekday_on(start: date, weekday: int) -> date:
    candidate = start
    while candidate.weekday() != weekday:
        candidate += timedelta(days=1)
    return candidate


def fallback_next_update(config: SeriesConfig, now: datetime) -> datetime:
    today = now.astimezone(CT).date()
    release_today = datetime.combine(today, config.release_time, tzinfo=CT)
    frequency = config.update_frequency or config.frequency
    if frequency == "weekly":
        weekday = 3 if config.weekly_weekday is None else config.weekly_weekday
        candidate = (
            today
            if now < release_today and today.weekday() == weekday
            else today + timedelta(days=1)
        )
        next_date = next_weekday_on(candidate, weekday)
    elif frequency == "monthly":
        month = today.month + 1
        year = today.year + (1 if month == 13 else 0)
        month = 1 if month == 13 else month
        next_date = next_weekday(date(year, month, 1))
    elif frequency == "quarterly":
        if config.release_id == 470:
            quarter_dates = [
                date(today.year, 1, 15),
                date(today.year, 4, 15),
                date(today.year, 7, 31),
                date(today.year, 10, 15),
                date(today.year + 1, 1, 15),
            ]
            next_date = next(
                (item for item in quarter_dates if datetime.combine(item, config.release_time, tzinfo=CT) > now),
                date(today.year + 1, 1, 15),
            )
        else:
            next_date = next_weekday(today + timedelta(days=90))
    elif frequency == "annual":
        next_date = date(today.year + 1, 6, 15)
    else:
        candidate = today if now < release_today else today + timedelta(days=1)
        next_date = next_weekday(candidate)
    return datetime.combine(next_date, config.release_time, tzinfo=CT)


def first_future_release(
    dates: list[date], release_time, now: datetime
) -> datetime | None:
    for item in dates:
        moment = datetime.combine(item, release_time, tzinfo=CT)
        if moment > now:
            return moment
    return None


def resolve_next_update(config: SeriesConfig, now: datetime) -> datetime:
    if config.source == "gpr":
        today = now.astimezone(CT).date()
        release_today = datetime.combine(today, config.release_time, tzinfo=CT)
        candidate = today if now < release_today and today.weekday() == 0 else today + timedelta(days=1)
        return datetime.combine(next_monday(candidate), config.release_time, tzinfo=CT)
    if config.source == "who":
        today = now.astimezone(CT).date()
        release_today = datetime.combine(today, config.release_time, tzinfo=CT)
        candidate = today if now < release_today and today.weekday() == 3 else today + timedelta(days=1)
        return datetime.combine(next_thursday(candidate), config.release_time, tzinfo=CT)
    if config.source in {"unhcr", "move"}:
        return fallback_next_update(config, now)
    if config.source == "spread":
        if not config.spread_long:
            return fallback_next_update(config, now)
        return resolve_next_update(series_by_id(config.spread_long), now)
    if config.source != "fred" or config.release_id <= 0:
        return fallback_next_update(config, now)

    years = [now.year, now.year + 1]
    dates: list[date] = []
    try:
        dates.extend(fetch_release_dates(config.release_id, years))
    except FetchError:
        dates = []

    upcoming = first_future_release(dates, config.release_time, now)
    if upcoming is not None:
        return upcoming

    if config.bls_schedule_url:
        try:
            bls_dates = fetch_bls_release_dates(config.bls_schedule_url)
        except FetchError:
            bls_dates = []
        upcoming = first_future_release(bls_dates, config.release_time, now)
        if upcoming is not None:
            return upcoming

    if config.bea_report_name:
        try:
            bea_dates = fetch_bea_release_dates(config.bea_report_name)
        except FetchError:
            bea_dates = []
        upcoming = first_future_release(bea_dates, config.release_time, now)
        if upcoming is not None:
            return upcoming

    return fallback_next_update(config, now)


def scrape_source_updated(series_url: str) -> str | None:
    try:
        html = fetch_text(series_url)
    except FetchError:
        return None
    match = UPDATED_RE.search(html)
    return match.group(1) if match else None


def snapshot_from_csv(
    config: SeriesConfig,
    csv_text: str,
    *,
    fetched_at: datetime,
    source_updated: str | None,
    next_update: datetime,
    from_cache: bool,
    stale: bool = False,
    warning: str | None = None,
) -> SeriesSnapshot:
    observations = parse_observations(csv_text)
    latest = observations[-1]
    meta = SeriesMeta(
        series_id=config.series_id,
        title=config.title,
        source_url=config.series_url,
        fetched_at=fetched_at.isoformat(timespec="seconds"),
        last_observation_date=latest.date.isoformat(),
        last_value=latest.value,
        source_updated=source_updated,
        next_update_date=next_update.astimezone(CT).date().isoformat(),
        next_update_time=format_ct(next_update).split(" ", 1)[1],
        next_update_at=next_update.isoformat(timespec="seconds"),
        observation_count=len(observations),
        from_cache=from_cache,
        stale=stale,
        warning=warning,
    )
    return SeriesSnapshot(meta=meta, observations=observations)


def refresh_spread_series(config: SeriesConfig, force_refresh: bool = True) -> SeriesSnapshot:
    from fred_desk.rates import observations_csv, spread_observations

    if not config.spread_long or not config.spread_short:
        raise FetchError(f"{config.series_id} is missing spread components")
    long_snap = load_series(config.spread_long, force_refresh=force_refresh)
    short_snap = load_series(config.spread_short, force_refresh=force_refresh)
    observations = spread_observations(long_snap.observations, short_snap.observations)
    if not observations:
        raise FetchError(f"Could not align {config.spread_long} and {config.spread_short}")
    csv_text = observations_csv(config.series_id, observations)
    fetched_at = now_ct()
    source_updated = long_snap.meta.source_updated or short_snap.meta.source_updated
    next_update = min(
        datetime.fromisoformat(long_snap.meta.next_update_at),
        datetime.fromisoformat(short_snap.meta.next_update_at),
    )
    snapshot = snapshot_from_csv(
        config,
        csv_text,
        fetched_at=fetched_at,
        source_updated=source_updated,
        next_update=next_update,
        from_cache=long_snap.meta.from_cache and short_snap.meta.from_cache and not force_refresh,
        stale=long_snap.meta.stale or short_snap.meta.stale,
        warning=long_snap.meta.warning or short_snap.meta.warning,
    )
    write_cache(config.series_id, csv_text, snapshot.meta)
    return snapshot


def refresh_series(config: SeriesConfig) -> SeriesSnapshot:
    fetched_at = now_ct()
    if config.source == "spread":
        return refresh_spread_series(config, force_refresh=True)
    if config.source == "fred":
        csv_text = fetch_text(config.csv_url)
        source_updated = scrape_source_updated(config.series_url)
    else:
        csv_text, source_updated = fetch_external_csv(config)
    next_update = resolve_next_update(config, fetched_at)
    snapshot = snapshot_from_csv(
        config,
        csv_text,
        fetched_at=fetched_at,
        source_updated=source_updated,
        next_update=next_update,
        from_cache=False,
    )
    write_cache(config.series_id, csv_text, snapshot.meta)
    return snapshot


def load_series(series_id: str, force_refresh: bool = False) -> SeriesSnapshot:
    config = series_by_id(series_id)
    if config.source == "spread":
        try:
            return refresh_spread_series(config, force_refresh=force_refresh)
        except FetchError as exc:
            cached_csv = read_cached_csv(config.series_id)
            cached_meta = read_cached_meta(config.series_id)
            if cached_csv and cached_meta:
                return snapshot_from_csv(
                    config,
                    cached_csv,
                    fetched_at=datetime.fromisoformat(cached_meta.fetched_at),
                    source_updated=cached_meta.source_updated,
                    next_update=datetime.fromisoformat(cached_meta.next_update_at),
                    from_cache=True,
                    stale=True,
                    warning=f"Using cached {config.title} data because refresh failed: {exc}",
                )
            raise
    cached_csv = read_cached_csv(config.series_id)
    cached_meta = read_cached_meta(config.series_id)
    current = now_ct()

    if (
        not force_refresh
        and cached_csv
        and cached_meta
        and cache_is_fresh(cached_meta, current)
    ):
        snapshot = snapshot_from_csv(
            config,
            cached_csv,
            fetched_at=datetime.fromisoformat(cached_meta.fetched_at),
            source_updated=cached_meta.source_updated,
            next_update=datetime.fromisoformat(cached_meta.next_update_at),
            from_cache=True,
        )
        snapshot.meta.from_cache = True
        return snapshot

    try:
        return refresh_series(config)
    except FetchError as exc:
        if cached_csv and cached_meta:
            return snapshot_from_csv(
                config,
                cached_csv,
                fetched_at=datetime.fromisoformat(cached_meta.fetched_at),
                source_updated=cached_meta.source_updated,
                next_update=datetime.fromisoformat(cached_meta.next_update_at),
                from_cache=True,
                stale=True,
                warning=f"Using cached {config.title} data because refresh failed: {exc}",
            )
        raise


def load_sofr(force_refresh: bool = False) -> SeriesSnapshot:
    return load_series(SOFR.series_id, force_refresh=force_refresh)
