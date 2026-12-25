from __future__ import annotations

from datetime import timedelta

from fred_desk.fred import Observation, SeriesSnapshot
from fred_desk.labor import cache_note, value_on_or_before
from fred_desk.series import series_by_id

RATE_SERIES = {"SOFR", "DFF", "DGS10", "T10Y3Y"}
EMA_SERIES = {"DGS10", "T10Y3Y"}
EMA_PERIOD = 50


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


def spread_observations(
    long_obs: list[Observation], short_obs: list[Observation]
) -> list[Observation]:
    short_by_date = {item.date: item.value for item in short_obs}
    spread: list[Observation] = []
    for item in long_obs:
        short_value = short_by_date.get(item.date)
        if short_value is None:
            continue
        spread.append(Observation(date=item.date, value=item.value - short_value))
    return spread


def observations_csv(series_id: str, observations: list[Observation]) -> str:
    lines = [f"observation_date,{series_id}"]
    lines.extend(f"{item.date.isoformat()},{item.value:.6f}" for item in observations)
    return "\n".join(lines) + "\n"


def ema_observations(
    observations: list[Observation], period: int = EMA_PERIOD
) -> list[Observation]:
    if period <= 0 or len(observations) < period:
        return []
    multiplier = 2.0 / (period + 1)
    seed = sum(item.value for item in observations[:period]) / period
    ema = seed
    smoothed = [Observation(date=observations[period - 1].date, value=ema)]
    for item in observations[period:]:
        ema = item.value * multiplier + ema * (1.0 - multiplier)
        smoothed.append(Observation(date=item.date, value=ema))
    return smoothed


def _level_read(latest: float) -> str:
    if latest >= 4.5:
        return "restrictive"
    if latest >= 3.0:
        return "still firm"
    if latest >= 1.5:
        return "moderate"
    return "very easy"


def _spread_briefing(snapshot: SeriesSnapshot, config, description: str) -> str:
    observations = snapshot.observations
    latest = observations[-1]
    previous = observations[-2] if len(observations) > 1 else latest
    month_ago = _prior(observations, 30)
    year_ago = _prior(observations, 365)
    next_update = f"{snapshot.meta.next_update_date} {snapshot.meta.next_update_time}"
    source_updated = snapshot.meta.source_updated or "not listed on the FRED page"
    month_bp = (latest.value - month_ago.value) * 100
    if latest.value < 0:
        curve = "inverted, with the 3-year yield above the 10-year yield"
    elif latest.value < 0.25:
        curve = "flat, with only a small gap between 10-year and 3-year yields"
    else:
        curve = "upward sloping, with the 10-year yield above the 3-year yield"
    if month_bp >= 10:
        path = "The spread has steepened over the past month."
    elif month_bp <= -10:
        path = "The spread has flattened over the past month."
    else:
        path = "The spread is little changed over the past month."
    stand = (
        f"[b]Where it stands today[/b]  {latest.date.isoformat()}: "
        f"[b]{_pct(latest.value)}[/b]  |  "
        f"{_bp(latest.value - previous.value)} day  |  "
        f"{_bp(latest.value - month_ago.value)} month  |  "
        f"{_bp(latest.value - year_ago.value)} year"
    )
    ema = ema_observations(observations)
    if ema:
        ema_latest = ema[-1].value
        stand += f"  |  50 EMA {_pct(ema_latest)}"
        if latest.value > ema_latest:
            path += " The spread is above its 50-day EMA, so the curve is steepening versus its recent trend."
        elif latest.value < ema_latest:
            path += " The spread is below its 50-day EMA, so the curve is flattening versus its recent trend."
        else:
            path += " The spread is sitting on its 50-day EMA."
    return "\n".join(
        [
            f"[b]What this report is[/b]  {description}",
            stand,
            (
                f"[b]Yield curve[/b]  At {_pct(latest.value)}, the 10Y-3Y curve is {curve}. "
                f"{path}"
            ),
            (
                f"[b]Next update[/b]  {next_update}  |  FRED updated {source_updated}  |  "
                f"{cache_note(snapshot)}"
            ),
        ]
    )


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
        "T10Y3Y": (
            "This is the 10-year Treasury yield minus the 3-year Treasury yield. "
            "A positive spread is an upward-sloping curve; a negative spread is an inversion."
        ),
    }
    if config.series_id == "T10Y3Y":
        return _spread_briefing(snapshot, config, descriptions["T10Y3Y"])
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

    stand = (
        f"[b]Where it stands today[/b]  {latest.date.isoformat()}: "
        f"[b]{_pct(latest.value)}[/b]  |  "
        f"{_bp(latest.value - previous.value)} day  |  "
        f"{_bp(latest.value - month_ago.value)} month  |  "
        f"{_bp(latest.value - year_ago.value)} year"
    )
    if config.series_id == "DGS10":
        ema = ema_observations(observations)
        if ema:
            ema_latest = ema[-1].value
            stand += f"  |  50 EMA {_pct(ema_latest)}"
            if latest.value > ema_latest:
                path += " The yield is above its 50-day EMA, so the recent trend is higher."
            elif latest.value < ema_latest:
                path += " The yield is below its 50-day EMA, so the recent trend is lower."
            else:
                path += " The yield is sitting on its 50-day EMA."

    return "\n".join(
        [
            f"[b]What this report is[/b]  {descriptions[config.series_id]}",
            stand,
            f"[b]{implication}[/b]  {reading} {path}",
            (
                f"[b]Next update[/b]  {next_update}  |  FRED updated {source_updated}  |  "
                f"{cache_note(snapshot)}"
            ),
        ]
    )
