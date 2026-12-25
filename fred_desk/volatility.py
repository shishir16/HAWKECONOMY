from __future__ import annotations

from datetime import timedelta

from fred_desk.fred import Observation, SeriesSnapshot
from fred_desk.labor import cache_note, format_change, format_value, value_on_or_before
from fred_desk.series import series_by_id

VOLATILITY_SERIES = {"VIXCLS", "MOVE"}


def _prior(observations: list[Observation], days: int) -> Observation:
    latest = observations[-1]
    previous = observations[-2] if len(observations) > 1 else latest
    return value_on_or_before(observations, latest.date - timedelta(days=days)) or previous


def _vix_read(latest: float, year_ago: float) -> str:
    if latest >= 30:
        level = "high, consistent with equity-market stress"
    elif latest >= 20:
        level = "elevated"
    elif latest >= 15:
        level = "moderate"
    else:
        level = "low, consistent with a calm equity tape"
    if latest > year_ago * 1.2:
        path = "VIX is higher than a year ago."
    elif latest < year_ago * 0.8:
        path = "VIX is lower than a year ago."
    else:
        path = "VIX is little changed from a year ago."
    return f"Stock-market implied volatility is {level}. {path}"


def _move_read(latest: float, year_ago: float) -> str:
    if latest >= 120:
        level = "high, consistent with bond-market stress"
    elif latest >= 100:
        level = "elevated"
    elif latest >= 80:
        level = "moderate"
    else:
        level = "low, consistent with a calm rates market"
    if latest > year_ago * 1.2:
        path = "MOVE is higher than a year ago."
    elif latest < year_ago * 0.8:
        path = "MOVE is lower than a year ago."
    else:
        path = "MOVE is little changed from a year ago."
    return f"Bond-market implied volatility is {level}. {path}"


def build_volatility_briefing(snapshot: SeriesSnapshot) -> str:
    config = series_by_id(snapshot.meta.series_id)
    observations = snapshot.observations
    latest = observations[-1]
    previous = observations[-2] if len(observations) > 1 else latest
    month_ago = _prior(observations, 30)
    year_ago = _prior(observations, 365)
    next_update = f"{snapshot.meta.next_update_date} {snapshot.meta.next_update_time}"
    source_updated = snapshot.meta.source_updated or f"not listed by {config.source_name}"

    descriptions = {
        "VIXCLS": (
            "The Cboe VIX is the stock market's fear gauge. It measures expected "
            "30-day S&P 500 volatility from option prices."
        ),
        "MOVE": (
            "The ICE BofA MOVE index is the bond market's VIX. It measures expected "
            "Treasury volatility from interest-rate option prices."
        ),
    }
    if config.series_id == "VIXCLS":
        reading = _vix_read(latest.value, year_ago.value)
        implication = "Equity volatility and risk appetite"
    else:
        reading = _move_read(latest.value, year_ago.value)
        implication = "Rates volatility and bond-market stress"

    return "\n".join(
        [
            f"[b]What this report is[/b]  {descriptions[config.series_id]}",
            (
                f"[b]Where it stands today[/b]  {latest.date.isoformat()}: "
                f"[b]{format_value(config, latest.value)}[/b]  |  "
                f"{format_change(config, latest.value - previous.value)} day  |  "
                f"{format_change(config, latest.value - month_ago.value)} month  |  "
                f"{format_change(config, latest.value - year_ago.value)} year"
            ),
            f"[b]{implication}[/b]  {reading}",
            (
                f"[b]Next update[/b]  {next_update}  |  {config.source_name} updated {source_updated}  |  "
                f"{cache_note(snapshot)}"
            ),
        ]
    )
