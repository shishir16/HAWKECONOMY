from __future__ import annotations

from datetime import timedelta

from fred_desk.fred import Observation, SeriesSnapshot
from fred_desk.labor import cache_note, value_on_or_before
from fred_desk.series import series_by_id

RATE_SERIES = {"SOFR", "DFF", "DGS10"}


def _bp(delta: float) -> str:
    basis_points = delta * 100
    sign = "+" if basis_points > 0 else ""
    return f"{sign}{basis_points:.1f} bp"


def _pct(value: float) -> str:
    return f"{value:.3f}%"


def _prior(observations: list[Observation], days: int) -> Observation:
    latest = observations[-1]
    previous = observations[-2] if len(observations) > 1 else latest
    return value_on_or_before(observations, latest.date - timedelta(days=days)) or previous


def _level_read(latest: float) -> str:
    if latest >= 4.5:
        return "restrictive"
    if latest >= 3.0:
        return "still firm"
    if latest >= 1.5:
        return "moderate"
    return "very easy"


def build_rates_briefing(snapshot: SeriesSnapshot) -> str:
    config = series_by_id(snapshot.meta.series_id)
    observations = snapshot.observations
    latest = observations[-1]
    previous = observations[-2] if len(observations) > 1 else latest
    month_ago = _prior(observations, 30)
    year_ago = _prior(observations, 365)
    next_update = f"{snapshot.meta.next_update_date} {snapshot.meta.next_update_time}"
    source_updated = snapshot.meta.source_updated or "not listed on the FRED page"
    year_bp = (latest.value - year_ago.value) * 100

    descriptions = {
        "SOFR": (
            "Overnight SOFR is the daily cost of borrowing cash overnight against "
            "U.S. Treasuries. It is the live secured funding rate behind the 30-day average."
        ),
        "DFF": (
            "The effective federal funds rate is the overnight unsecured rate banks charge "
            "each other. It is the Fed's main policy-rate gauge."
        ),
        "DGS10": (
            "The 10-year Treasury yield is the benchmark long-term U.S. interest rate. "
            "It reflects growth, inflation, and term-premium expectations."
        ),
    }
    if config.series_id == "SOFR":
        reading = (
            f"At {_pct(latest.value)}, overnight secured funding is {_level_read(latest.value)}. "
            "A jump here usually shows up later in the 30-day SOFR average."
        )
        implication = "Repo liquidity and dollar funding"
    elif config.series_id == "DFF":
        reading = (
            f"At {_pct(latest.value)}, fed funds is {_level_read(latest.value)}. "
            "This rate anchors short-term borrowing costs across the economy."
        )
        implication = "Fed policy and money markets"
    else:
        reading = (
            f"At {_pct(latest.value)}, the 10-year yield is {_level_read(latest.value)}. "
            "Higher long-term yields tighten mortgages, corporate borrowing, and equity valuations."
        )
        implication = "Growth, inflation, and valuations"

    if year_bp >= 25:
        path = "The yield is higher than a year ago, so financial conditions have tightened."
    elif year_bp <= -25:
        path = "The yield is lower than a year ago, so financial conditions have eased."
    else:
        path = "The year-over-year change is modest."

    return "\n".join(
        [
            f"[b]What this report is[/b]  {descriptions[config.series_id]}",
            (
                f"[b]Where it stands today[/b]  {latest.date.isoformat()}: "
                f"[b]{_pct(latest.value)}[/b]  |  "
                f"{_bp(latest.value - previous.value)} day  |  "
                f"{_bp(latest.value - month_ago.value)} month  |  "
                f"{_bp(latest.value - year_ago.value)} year"
            ),
            f"[b]{implication}[/b]  {reading} {path}",
            (
                f"[b]Next update[/b]  {next_update}  |  FRED updated {source_updated}  |  "
                f"{cache_note(snapshot)}"
            ),
        ]
    )
