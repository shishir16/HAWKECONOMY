from __future__ import annotations

from datetime import timedelta

from fred_desk.fiscal import quarter_label
from fred_desk.fred import Observation, SeriesSnapshot
from fred_desk.labor import cache_note, format_change, format_value, value_on_or_before
from fred_desk.series import series_by_id

UNCERTAINTY_SERIES = {
    "USEPUINDXD",
    "GEPUCURRENT",
    "WUIGLOBALWEIGHTAVG",
    "GPRD",
    "WUPI",
    "INFECTDISEMVTRACKD",
    "WHOCOVID",
    "UNHCRREF",
}


def _prior(observations: list[Observation], days: int) -> Observation:
    latest = observations[-1]
    previous = observations[-2] if len(observations) > 1 else latest
    return value_on_or_before(observations, latest.date - timedelta(days=days)) or previous


def _period_label(config_frequency: str, item: Observation) -> str:
    if config_frequency == "monthly":
        return item.date.strftime("%b %Y")
    if config_frequency == "quarterly":
        return quarter_label(item.date)
    if config_frequency == "annual":
        return str(item.date.year)
    return item.date.isoformat()


def _index_read(latest: float, year_ago: float, high: float, mid: float, noun: str) -> str:
    if latest >= high:
        level = "high"
    elif latest >= mid:
        level = "elevated"
    else:
        level = "contained"
    if latest > year_ago * 1.15:
        path = f"{noun} is higher than a year ago."
    elif latest < year_ago * 0.85:
        path = f"{noun} is lower than a year ago."
    else:
        path = f"{noun} is little changed from a year ago."
    return f"The latest reading is {level}. {path}"


def build_uncertainty_briefing(snapshot: SeriesSnapshot) -> str:
    config = series_by_id(snapshot.meta.series_id)
    observations = snapshot.observations
    latest = observations[-1]
    previous = observations[-2] if len(observations) > 1 else latest
    month_ago = _prior(observations, 30)
    year_ago = _prior(observations, 365)
    latest_label = _period_label(config.frequency, latest)
    next_update = f"{snapshot.meta.next_update_date} {snapshot.meta.next_update_time}"
    source_updated = snapshot.meta.source_updated or f"not listed by {config.source_name}"

    descriptions = {
        "USEPUINDXD": (
            "The US Economic Policy Uncertainty Index counts newspaper mentions of "
            "economy, policy, and uncertainty. It rises with national disputes, fiscal fights, "
            "and other policy shocks. It is a news index, not a probability of crisis."
        ),
        "GEPUCURRENT": (
            "The Global Economic Policy Uncertainty Index is a GDP-weighted average of "
            "national policy-uncertainty indexes. It tracks international policy disputes "
            "and cross-border uncertainty. It is a news index, not a probability of crisis."
        ),
        "WUIGLOBALWEIGHTAVG": (
            "The World Uncertainty Index counts the word uncertain and its variants in "
            "Economist Intelligence Unit country reports. It rises with national and "
            "international disputes, wars, and other shocks."
        ),
        "GPRD": (
            "The daily Geopolitical Risk Index counts newspaper mentions of wars, "
            "terror threats, and international disputes. Higher readings mean more "
            "geopolitical stress in the news. It is not a war forecast."
        ),
        "WUPI": (
            "The World Pandemic Uncertainty Index counts uncertainty language near "
            "pandemic terms in EIU country reports. Higher readings mean more "
            "pandemic-related uncertainty."
        ),
        "INFECTDISEMVTRACKD": (
            "The Infectious Disease Equity Market Volatility tracker measures how much "
            "US stock-market volatility is tied to infectious-disease news. It rises "
            "when pandemic or outbreak headlines hit markets."
        ),
        "WHOCOVID": (
            "This report sums weekly new COVID-19 cases reported to WHO by countries. "
            "Counts depend on testing and reporting, so they understate the true toll "
            "and are not fully comparable across countries."
        ),
        "UNHCRREF": (
            "UNHCR refugee totals count people forced across borders by war, violence, "
            "or persecution. This is a displacement stock from the UN Refugee Agency, "
            "not a news-based uncertainty index."
        ),
    }
    readings = {
        "USEPUINDXD": _index_read(
            latest.value, year_ago.value, 250, 150, "US policy uncertainty"
        )
        + " High policy uncertainty can delay hiring, investment, and spending.",
        "GEPUCURRENT": _index_read(
            latest.value, year_ago.value, 250, 150, "Global policy uncertainty"
        )
        + " Elevated global uncertainty can weigh on trade, capital flows, and risk appetite.",
        "WUIGLOBALWEIGHTAVG": _index_read(
            latest.value, year_ago.value, 40000, 20000, "World uncertainty"
        )
        + " Higher world uncertainty often lines up with weaker investment and slower growth.",
        "GPRD": _index_read(
            latest.value, year_ago.value, 150, 100, "Geopolitical risk"
        )
        + " Spikes often follow wars, military threats, or major international disputes.",
        "WUPI": _index_read(
            latest.value, year_ago.value, 5.0, 1.0, "Pandemic uncertainty"
        )
        + " Readings near zero mean pandemic concerns are quiet in country reports.",
        "INFECTDISEMVTRACKD": _index_read(
            latest.value, year_ago.value, 10.0, 3.0, "Infectious-disease market uncertainty"
        )
        + " Higher readings mean outbreak news is contributing more to equity volatility.",
        "WHOCOVID": (
            f"WHO reported {format_value(config, latest.value)} new cases in the latest week. "
            + (
                "Cases are higher than a year ago."
                if latest.value > year_ago.value * 1.15
                else "Cases are lower than a year ago."
                if latest.value < year_ago.value * 0.85
                else "Cases are little changed from a year ago."
            )
            + " Watch the recent weekly path, because reporting lags can revise the latest print."
        ),
        "UNHCRREF": (
            f"UNHCR counts {format_value(config, latest.value)} refugees worldwide. "
            + (
                "The stock is higher than a year ago, consistent with ongoing displacement from conflict."
                if latest.value > year_ago.value
                else "The stock is lower than a year ago."
                if latest.value < year_ago.value
                else "The stock is unchanged from a year ago."
            )
        ),
    }

    if config.frequency == "daily":
        stand_line = (
            f"[b]Where it stands today[/b]  {latest_label}: "
            f"[b]{format_value(config, latest.value)}[/b]  |  "
            f"{format_change(config, latest.value - previous.value)} day  |  "
            f"{format_change(config, latest.value - month_ago.value)} month  |  "
            f"{format_change(config, latest.value - year_ago.value)} year"
        )
    elif config.frequency == "weekly":
        stand_line = (
            f"[b]Where it stands today[/b]  week of {latest_label}: "
            f"[b]{format_value(config, latest.value)}[/b]  |  "
            f"{format_change(config, latest.value - previous.value)} week  |  "
            f"{format_change(config, latest.value - year_ago.value)} year"
        )
    else:
        stand_line = (
            f"[b]Where it stands today[/b]  {latest_label}: "
            f"[b]{format_value(config, latest.value)}[/b]  |  "
            f"{format_change(config, latest.value - previous.value)} vs prior  |  "
            f"{format_change(config, latest.value - year_ago.value)} year"
        )

    implication_label = (
        "War and displacement"
        if config.series_id == "UNHCRREF"
        else "Pandemic situation"
        if config.series_id == "WHOCOVID"
        else "Pandemic and markets"
        if config.series_id in {"WUPI", "INFECTDISEMVTRACKD"}
        else "Disputes, war, and uncertainty"
    )
    return "\n".join(
        [
            f"[b]What this report is[/b]  {descriptions[config.series_id]}",
            stand_line,
            f"[b]{implication_label}[/b]  {readings[config.series_id]}",
            (
                f"[b]Next update[/b]  {next_update}  |  {config.source_name} updated "
                f"{source_updated}  |  {cache_note(snapshot)}"
            ),
        ]
    )
