from __future__ import annotations

from fred_desk.fred import Observation, SeriesSnapshot
from fred_desk.labor import cache_note, format_change, format_value
from fred_desk.series import SeriesConfig, series_by_id

FED_TARGET = 2.0


def yoy_observations(observations: list[Observation]) -> list[Observation]:
    by_month = {(item.date.year, item.date.month): item for item in observations}
    transformed: list[Observation] = []
    for item in observations:
        previous = by_month.get((item.date.year - 1, item.date.month))
        if previous is None or previous.value == 0:
            continue
        transformed.append(
            Observation(
                date=item.date,
                value=(item.value / previous.value - 1.0) * 100.0,
            )
        )
    return transformed


def mom_change(observations: list[Observation]) -> float | None:
    if len(observations) < 2:
        return None
    latest = observations[-1]
    previous = observations[-2]
    if previous.value == 0:
        return None
    if (latest.date.year, latest.date.month) == (
        previous.date.year + (1 if previous.date.month == 12 else 0),
        1 if previous.date.month == 12 else previous.date.month + 1,
    ):
        return (latest.value / previous.value - 1.0) * 100.0
    return None


def inflation_read(latest: float, change_1y: float | None, core: bool) -> str:
    gap = latest - FED_TARGET
    if latest >= 4.0:
        level = "well above the Fed's 2% goal"
    elif latest >= 2.5:
        level = "above the Fed's 2% goal"
    elif latest >= 1.5:
        level = "near the Fed's 2% goal"
    else:
        level = "below the Fed's 2% goal"

    if gap > 0:
        stance = (
            "That keeps pressure on the Fed to stay restrictive and means household "
            "purchasing power is still being eroded faster than the target pace."
        )
    elif gap < -0.5:
        stance = (
            "That is a cooler inflation backdrop and gives the Fed more room to ease, "
            "though very low inflation can also signal weak demand."
        )
    else:
        stance = "That is close to the Fed's target and consistent with more balanced policy."

    if change_1y is None:
        path = "A year-ago comparison is unavailable because of a missing prior reading."
    elif change_1y >= 0.3:
        path = "Inflation is higher than a year ago, so price pressure has picked up."
    elif change_1y <= -0.3:
        path = "Inflation is lower than a year ago, so price pressure has eased."
    else:
        path = "The year-over-year inflation rate is little changed from a year ago."

    measure = "Core inflation" if core else "Headline inflation"
    return f"{measure} is {level}. {stance} {path}"


def build_inflation_briefing(snapshot: SeriesSnapshot) -> str:
    config = series_by_id(snapshot.meta.series_id)
    raw = snapshot.observations
    yoy = yoy_observations(raw)
    if not yoy:
        return "[b]Inflation[/b]  Not enough history to compute a year-over-year rate."

    latest = yoy[-1]
    previous = yoy[-2] if len(yoy) > 1 else latest
    year_ago = next((item for item in reversed(yoy) if item.date.year == latest.date.year - 1 and item.date.month == latest.date.month), None)
    mom = mom_change(raw)
    core = config.series_id in {"CPILFESL", "PCEPILFE"}

    descriptions = {
        "CPIAUCSL": (
            "CPI is the Consumer Price Index. This report shows the 12-month percent "
            "change in the seasonally adjusted all-items index, the usual headline inflation rate."
        ),
        "CPILFESL": (
            "Core CPI strips out food and energy, which swing more from month to month. "
            "It is a cleaner read on underlying consumer inflation."
        ),
        "PCEPI": (
            "PCE inflation is the 12-month change in the Personal Consumption Expenditures "
            "price index. It is the Federal Reserve's preferred headline inflation gauge."
        ),
        "PCEPILFE": (
            "Core PCE excludes food and energy and is the inflation measure the Fed watches "
            "most closely against its 2% target."
        ),
    }

    mom_text = "n/a" if mom is None else f"{mom:+.1f}% month"
    year_change = None if year_ago is None else latest.value - year_ago.value
    next_update = f"{snapshot.meta.next_update_date} {snapshot.meta.next_update_time}"
    source_updated = snapshot.meta.source_updated or "not listed on the FRED page"

    return "\n".join(
        [
            f"[b]What this report is[/b]  {descriptions[config.series_id]}",
            (
                f"[b]Where it stands today[/b]  {latest.date.strftime('%b %Y')}: "
                f"[b]{format_value(config, latest.value)}[/b] YoY  |  "
                f"{format_change(config, latest.value - previous.value)} vs "
                f"{previous.date.strftime('%b %Y')}  |  "
                f"{mom_text}"
            ),
            f"[b]Economy and the Fed[/b]  {inflation_read(latest.value, year_change, core)}",
            (
                f"[b]Next update[/b]  {next_update}  |  FRED updated {source_updated}  |  "
                f"{cache_note(snapshot)}"
            ),
        ]
    )


def display_observations(config: SeriesConfig, observations: list[Observation]) -> list[Observation]:
    if config.transform == "yoy":
        return yoy_observations(observations)
    return observations
