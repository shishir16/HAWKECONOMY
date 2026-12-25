from __future__ import annotations

from datetime import datetime

from fred_desk.calendar import CT, CalendarResult, format_event_when
from fred_desk.calendar_links import matching_report_label
from fred_desk.fred import SeriesSnapshot, load_series
from fred_desk.inflation import yoy_observations
from fred_desk.labor import format_value
from fred_desk.series import series_by_id
from fred_desk.summary import MarketSummary

BRIEFING_SERIES = (
    "SOFR30DAYAVG",
    "SOFR",
    "DFF",
    "DGS10",
    "WALCL",
    "WRESBAL",
    "M2SL",
    "UNRATE",
    "ICSA",
    "CPIAUCSL",
    "PCEPILFE",
    "A191RL1Q225SBEA",
    "DCOILWTICO",
    "GASREGW",
    "USEPUINDXD",
    "GPRD",
)


def load_briefing_snapshots() -> dict[str, SeriesSnapshot]:
    snapshots: dict[str, SeriesSnapshot] = {}
    for series_id in BRIEFING_SERIES:
        try:
            snapshots[series_id] = load_series(series_id)
        except Exception:
            continue
    return snapshots


def _latest_line(series_id: str, snapshot: SeriesSnapshot) -> str:
    config = series_by_id(series_id)
    observations = snapshot.observations
    if config.transform == "yoy":
        observations = yoy_observations(observations)
    if not observations:
        return f"{config.title}: not enough history"
    latest = observations[-1]
    if config.frequency == "monthly":
        stamp = latest.date.strftime("%b %Y")
    elif config.frequency == "quarterly":
        quarter = (latest.date.month - 1) // 3 + 1
        stamp = f"Q{quarter} {latest.date.year}"
    else:
        stamp = latest.date.isoformat()
    value = format_value(config, latest.value)
    if config.transform == "yoy":
        value = f"{value} YoY"
    return f"{config.title}: {value} on {stamp}"


def build_daily_briefing(
    summary: MarketSummary,
    calendar: CalendarResult,
    snapshots: dict[str, SeriesSnapshot],
) -> str:
    now = datetime.now(CT)
    today = now.date()
    today_events = [event for event in calendar.events if event.when.date() == today]
    upcoming = [event for event in calendar.events if event.when >= now]
    high = [event for event in upcoming if event.impact == "High"][:4]

    lines = [
        f"[b]Daily briefing[/b]  {today.isoformat()}",
        (
            f"[b]Market assessment[/b]  Overall {summary.overall}/10. "
            + "  ".join(f"{factor.name} {factor.score}/10" for factor in summary.factors)
        ),
        (
            "[b]Sector read[/b]  "
            + ", ".join(
                f"{sector.symbol} {sector.outlook.lower()}"
                for sector in sorted(summary.sectors, key=lambda item: item.score, reverse=True)[:4]
            )
            + ". Weakest: "
            + ", ".join(
                f"{sector.symbol} {sector.outlook.lower()}"
                for sector in sorted(summary.sectors, key=lambda item: item.score)[:3]
            )
            + "."
        ),
    ]

    if today_events:
        event_bits = []
        for event in today_events:
            link = matching_report_label(event.title)
            suffix = f" → {link}" if link != "—" else ""
            expected = event.forecast or "n/a"
            event_bits.append(
                f"{format_event_when(event.when)} {event.title} "
                f"(expected {expected}){suffix}"
            )
        lines.append("[b]Today's calendar[/b]  " + "  |  ".join(event_bits))
    else:
        lines.append("[b]Today's calendar[/b]  No high/medium US events left today.")

    if high:
        next_bits = []
        for event in high:
            link = matching_report_label(event.title)
            suffix = f" → {link}" if link != "—" else ""
            expected = event.forecast or "n/a"
            next_bits.append(
                f"{event.title} {format_event_when(event.when)} "
                f"(expected {expected}){suffix}"
            )
        lines.append("[b]Next high-impact events[/b]  " + "  |  ".join(next_bits))
    else:
        lines.append("[b]Next high-impact events[/b]  None in the current calendar window.")

    latest_bits = [
        _latest_line(series_id, snapshots[series_id])
        for series_id in BRIEFING_SERIES
        if series_id in snapshots
    ]
    lines.append("[b]Latest releases[/b]  " + "  |  ".join(latest_bits))
    lines.append(
        "[b]How to use it[/b]  Open Calendar and select a linked row to jump to the matching FRED chart. "
        "Scores run from 1 to 10, with 10 most favorable for US equities."
    )
    return "\n".join(lines)
