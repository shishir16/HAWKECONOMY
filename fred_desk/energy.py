from __future__ import annotations

from datetime import timedelta

from fred_desk.fred import Observation, SeriesSnapshot
from fred_desk.labor import cache_note, format_change, format_value, value_on_or_before
from fred_desk.series import series_by_id

ENERGY_SERIES = {
    "DCOILWTICO",
    "DCOILBRENTEU",
    "GASREGW",
    "GASDESW",
    "DHHNGSP",
    "DJFUELUSGULF",
}


def _prior(observations: list[Observation], days: int) -> Observation:
    latest = observations[-1]
    previous = observations[-2] if len(observations) > 1 else latest
    return value_on_or_before(observations, latest.date - timedelta(days=days)) or previous


def _price_read(latest: float, year_ago: float, low: float, high: float, noun: str) -> str:
    if latest >= high:
        level = "high"
    elif latest <= low:
        level = "low"
    else:
        level = "moderate"
    if latest > year_ago * 1.1:
        path = f"{noun} is higher than a year ago."
    elif latest < year_ago * 0.9:
        path = f"{noun} is lower than a year ago."
    else:
        path = f"{noun} is little changed from a year ago."
    return f"The latest price is {level}. {path}"


def build_energy_briefing(snapshot: SeriesSnapshot) -> str:
    config = series_by_id(snapshot.meta.series_id)
    observations = snapshot.observations
    latest = observations[-1]
    previous = observations[-2] if len(observations) > 1 else latest
    month_ago = _prior(observations, 30)
    year_ago = _prior(observations, 365)
    next_update = f"{snapshot.meta.next_update_date} {snapshot.meta.next_update_time}"
    source_updated = snapshot.meta.source_updated or "not listed on the FRED page"

    descriptions = {
        "DCOILWTICO": (
            "WTI is the main U.S. crude-oil benchmark, priced at Cushing, Oklahoma. "
            "It drives U.S. fuel costs, inflation, and energy-company cash flow."
        ),
        "DCOILBRENTEU": (
            "Brent is the main global crude-oil benchmark. It prices most internationally "
            "traded crude and is a key input for world fuel and shipping costs."
        ),
        "GASREGW": (
            "This is the U.S. average retail price of regular gasoline, including taxes. "
            "It is the pump price households actually pay."
        ),
        "GASDESW": (
            "This is the U.S. average retail diesel price. Diesel costs feed freight, "
            "farming, and goods prices across the economy."
        ),
        "DHHNGSP": (
            "Henry Hub is the U.S. natural-gas benchmark. It affects electricity costs, "
            "heating bills, and industrial fuel expense."
        ),
        "DJFUELUSGULF": (
            "This is the Gulf Coast spot price of kerosene-type jet fuel. It is a key "
            "cost for airlines and air freight."
        ),
    }
    readings = {
        "DCOILWTICO": _price_read(latest.value, year_ago.value, 60, 90, "WTI")
        + " Higher crude prices usually lift gasoline, diesel, and headline inflation.",
        "DCOILBRENTEU": _price_read(latest.value, year_ago.value, 65, 95, "Brent")
        + " A wide Brent-WTI gap can signal tight global supply or U.S. export bottlenecks.",
        "GASREGW": _price_read(latest.value, year_ago.value, 3.0, 4.0, "Gasoline")
        + " Pump prices hit household budgets quickly and show up in consumer inflation.",
        "GASDESW": _price_read(latest.value, year_ago.value, 3.5, 4.5, "Diesel")
        + " Higher diesel costs raise shipping and food-distribution expenses.",
        "DHHNGSP": _price_read(latest.value, year_ago.value, 2.5, 4.0, "Natural gas")
        + " Winter demand and storage levels can move this price sharply.",
        "DJFUELUSGULF": _price_read(latest.value, year_ago.value, 2.0, 3.0, "Jet fuel")
        + " Higher jet-fuel prices usually show up later in airfares.",
    }

    if config.frequency == "weekly":
        stand_line = (
            f"[b]Where it stands today[/b]  week of {latest.date.isoformat()}: "
            f"[b]{format_value(config, latest.value)}[/b]  |  "
            f"{format_change(config, latest.value - previous.value)} week  |  "
            f"{format_change(config, latest.value - month_ago.value)} month  |  "
            f"{format_change(config, latest.value - year_ago.value)} year"
        )
    else:
        stand_line = (
            f"[b]Where it stands today[/b]  {latest.date.isoformat()}: "
            f"[b]{format_value(config, latest.value)}[/b]  |  "
            f"{format_change(config, latest.value - previous.value)} day  |  "
            f"{format_change(config, latest.value - month_ago.value)} month  |  "
            f"{format_change(config, latest.value - year_ago.value)} year"
        )

    return "\n".join(
        [
            f"[b]What this report is[/b]  {descriptions[config.series_id]}",
            stand_line,
            f"[b]Energy prices and the economy[/b]  {readings[config.series_id]}",
            (
                f"[b]Next update[/b]  {next_update}  |  FRED updated {source_updated}  |  "
                f"{cache_note(snapshot)}"
            ),
        ]
    )
