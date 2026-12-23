from __future__ import annotations

from datetime import date

from fred_desk.fred import Observation, SeriesSnapshot
from fred_desk.labor import cache_note, format_change, format_value
from fred_desk.series import series_by_id


def quarter_label(day: date) -> str:
    quarter = (day.month - 1) // 3 + 1
    return f"Q{quarter} {day.year}"


def year_ago_observation(observations: list[Observation], latest: Observation) -> Observation | None:
    for item in reversed(observations):
        if item.date.year == latest.date.year - 1 and item.date.month == latest.date.month:
            return item
    return None


def growth_read(latest: float, previous: float) -> str:
    if latest >= 3.0:
        pace = "a strong pace"
    elif latest >= 2.0:
        pace = "a moderate pace, near the economy's typical trend"
    elif latest >= 0.0:
        pace = "a slow pace"
    else:
        pace = "a contraction"

    if latest > previous + 0.5:
        path = "Growth accelerated from the prior quarter."
    elif latest < previous - 0.5:
        path = "Growth slowed from the prior quarter."
    else:
        path = "Growth is little changed from the prior quarter."
    return f"Real GDP is expanding at {pace}. {path}"


def debt_read(latest_tn: float, change_1y_tn: float | None) -> str:
    if change_1y_tn is None:
        path = "A year-ago comparison is unavailable."
    elif change_1y_tn >= 1.0:
        path = f"Debt is up ${change_1y_tn:.2f} tn from a year ago, so the federal borrowing need remains large."
    elif change_1y_tn > 0:
        path = f"Debt is up ${change_1y_tn:.2f} tn from a year ago."
    else:
        path = "Debt is lower than a year ago."
    return (
        f"Total public debt is ${latest_tn:.2f} tn. {path} "
        "A larger debt stock raises future interest costs and the Treasury's refinancing needs."
    )


def debt_gdp_read(latest: float, change_1y: float | None) -> str:
    if latest >= 120:
        level = "very high relative to the size of the economy"
    elif latest >= 100:
        level = "above annual GDP"
    elif latest >= 60:
        level = "elevated"
    else:
        level = "moderate"

    if change_1y is None:
        path = "A year-ago comparison is unavailable."
    elif change_1y >= 1.0:
        path = "The ratio is higher than a year ago, so debt is growing faster than output."
    elif change_1y <= -1.0:
        path = "The ratio is lower than a year ago, so the economy is growing into the debt load."
    else:
        path = "The ratio is little changed from a year ago."
    return f"Debt is {level} at {latest:.1f}% of GDP. {path}"


def build_fiscal_briefing(snapshot: SeriesSnapshot) -> str:
    config = series_by_id(snapshot.meta.series_id)
    observations = snapshot.observations
    latest = observations[-1]
    previous = observations[-2] if len(observations) > 1 else latest
    year_ago = year_ago_observation(observations, latest)
    next_update = f"{snapshot.meta.next_update_date} {snapshot.meta.next_update_time}"
    source_updated = snapshot.meta.source_updated or "not listed on the FRED page"
    label = quarter_label(latest.date)

    descriptions = {
        "A191RL1Q225SBEA": (
            "This is the annualized quarterly growth rate of real GDP, the inflation-adjusted "
            "value of goods and services produced in the United States."
        ),
        "GDPC1": (
            "Real GDP is the inflation-adjusted value of U.S. output, measured in chained 2017 dollars "
            "at a seasonally adjusted annual rate."
        ),
        "GFDEBTN": (
            "This is total U.S. federal public debt outstanding, including debt held by the public "
            "and debt held by government accounts."
        ),
        "GFDEGDQ188S": (
            "This is total federal public debt as a percent of GDP. It shows the debt burden "
            "relative to the size of the economy."
        ),
    }

    if config.series_id == "A191RL1Q225SBEA":
        reading = growth_read(latest.value, previous.value)
        stand = (
            f"{label}: [b]{format_value(config, latest.value)}[/b] SAAR  |  "
            f"{format_change(config, latest.value - previous.value)} vs prior quarter"
        )
    elif config.series_id == "GDPC1":
        yoy = None if year_ago is None else (latest.value / year_ago.value - 1.0) * 100.0
        yoy_text = "n/a" if yoy is None else f"{yoy:+.1f}% year"
        reading = (
            f"Real output is {format_value(config, latest.value)}. "
            f"That is {format_change(config, latest.value - previous.value)} from the prior quarter"
            + (f" and {yoy_text} versus a year ago." if yoy is not None else ".")
        )
        stand = (
            f"{label}: [b]{format_value(config, latest.value)}[/b]  |  "
            f"{format_change(config, latest.value - previous.value)} quarter  |  {yoy_text}"
        )
    elif config.series_id == "GFDEBTN":
        change_1y = None if year_ago is None else (latest.value - year_ago.value) / 1_000_000
        reading = debt_read(latest.value / 1_000_000, change_1y)
        stand = (
            f"{label}: [b]{format_value(config, latest.value)}[/b]  |  "
            f"{format_change(config, latest.value - previous.value)} quarter"
        )
    else:
        change_1y = None if year_ago is None else latest.value - year_ago.value
        reading = debt_gdp_read(latest.value, change_1y)
        stand = (
            f"{label}: [b]{format_value(config, latest.value)}[/b]  |  "
            f"{format_change(config, latest.value - previous.value)} vs prior quarter"
        )

    return "\n".join(
        [
            f"[b]What this report is[/b]  {descriptions[config.series_id]}",
            f"[b]Where it stands today[/b]  {stand}",
            f"[b]Economy and public finances[/b]  {reading}",
            (
                f"[b]Next update[/b]  {next_update}  |  FRED updated {source_updated}  |  "
                f"{cache_note(snapshot)}"
            ),
        ]
    )
