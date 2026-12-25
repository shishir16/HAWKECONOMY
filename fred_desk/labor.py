from __future__ import annotations

from datetime import date, timedelta

from fred_desk.fred import Observation, SeriesSnapshot
from fred_desk.series import SeriesConfig, series_by_id


def value_on_or_before(observations: list[Observation], target: date) -> Observation | None:
    chosen: Observation | None = None
    for item in observations:
        if item.date <= target:
            chosen = item
        else:
            break
    return chosen


def window_observations(
    observations: list[Observation], years: int | None
) -> list[Observation]:
    if years is None or not observations:
        return observations
    cutoff = observations[-1].date - timedelta(days=365 * years)
    windowed = [item for item in observations if item.date >= cutoff]
    return windowed or observations


def format_value(config: SeriesConfig, value: float) -> str:
    if config.units == "percent" or config.transform == "yoy":
        digits = 3 if config.series_id in {"SOFR30DAYAVG", "SOFR", "DFF", "DGS10", "DGS3", "T10Y3Y"} else 1
        return f"{value:.{digits}f}%"
    if config.units == "billions":
        return f"${value / 1000:.2f} tn" if abs(value) >= 1000 else f"${value:,.1f} bn"
    if config.units == "millions":
        if abs(value) >= 1_000_000:
            return f"${value / 1_000_000:.2f} tn"
        if abs(value) >= 1000:
            return f"${value / 1000:.1f} bn"
        return f"${value:,.0f} mn"
    if config.units == "index":
        if abs(value) < 10:
            return f"{value:.2f}"
        if abs(value) < 1000:
            return f"{value:.1f}"
        return f"{value:,.0f}"
    if config.units == "people":
        return f"{value / 1_000_000:.2f} million"
    if config.units == "usd_bbl":
        return f"${value:.2f}/bbl"
    if config.units == "usd_gal":
        return f"${value:.3f}/gal"
    if config.units == "usd_mmbtu":
        return f"${value:.2f}/MMBtu"
    return f"{value:,.0f}"


def format_change(config: SeriesConfig, delta: float) -> str:
    if config.units == "percent":
        sign = "+" if delta > 0 else ""
        return f"{sign}{delta:.1f} pp"
    if config.units == "billions":
        sign = "+" if delta > 0 else "-"
        amount = abs(delta)
        return f"{sign}${amount / 1000:.2f} tn" if amount >= 1000 else f"{sign}${amount:,.1f} bn"
    if config.units == "millions":
        sign = "+" if delta > 0 else "-"
        amount = abs(delta)
        if amount >= 1_000_000:
            return f"{sign}${amount / 1_000_000:.2f} tn"
        if amount >= 1000:
            return f"{sign}${amount / 1000:.1f} bn"
        return f"{sign}${amount:,.0f} mn"
    if config.units == "index":
        sign = "+" if delta > 0 else ""
        if abs(delta) < 10:
            return f"{sign}{delta:.2f}"
        if abs(delta) < 1000:
            return f"{sign}{delta:.1f}"
        return f"{sign}{delta:,.0f}"
    if config.units == "people":
        sign = "+" if delta > 0 else "-"
        return f"{sign}{abs(delta) / 1_000_000:.2f} million"
    if config.units == "usd_bbl":
        sign = "+" if delta > 0 else "-"
        return f"{sign}${abs(delta):.2f}/bbl"
    if config.units == "usd_gal":
        sign = "+" if delta > 0 else "-"
        return f"{sign}${abs(delta):.3f}/gal"
    if config.units == "usd_mmbtu":
        sign = "+" if delta > 0 else "-"
        return f"{sign}${abs(delta):.2f}/MMBtu"
    sign = "+" if delta > 0 else ""
    return f"{sign}{delta:,.0f}"


def cache_note(snapshot: SeriesSnapshot) -> str:
    source_name = series_by_id(snapshot.meta.series_id).source_name
    if snapshot.meta.stale:
        return "stale disk cache"
    if snapshot.meta.from_cache:
        return "disk cache"
    return f"fresh {source_name} download"


def _prior(observations: list[Observation], days: int) -> Observation:
    latest = observations[-1]
    previous = observations[-2] if len(observations) > 1 else latest
    return value_on_or_before(observations, latest.date - timedelta(days=days)) or previous


def unemployment_read(latest: float, change_1y: float) -> str:
    if latest >= 6.0:
        level = "high, with substantial labor-market slack"
    elif latest >= 5.0:
        level = "elevated, pointing to a cooling job market"
    elif latest >= 4.0:
        level = "near a typical full-employment range"
    else:
        level = "low, consistent with a tight labor market"

    if change_1y >= 0.3:
        path = "The rate is higher than a year ago, so hiring conditions have loosened."
    elif change_1y <= -0.3:
        path = "The rate is lower than a year ago, so the labor market has tightened."
    else:
        path = "The year-over-year change is modest, so labor-market slack is little changed."
    return f"At {latest:.1f}%, unemployment is {level}. {path}"


def u6_read(latest: float, change_1y: float) -> str:
    if latest >= 10.0:
        level = "wide underemployment"
    elif latest >= 8.0:
        level = "noticeable underemployment"
    else:
        level = "contained underemployment"

    if change_1y >= 0.4:
        path = "Broader slack has increased over the past year."
    elif change_1y <= -0.4:
        path = "Broader slack has declined over the past year."
    else:
        path = "Broader slack is little changed from a year ago."
    return f"At {latest:.1f}%, U-6 shows {level}. {path}"


def claims_read(latest: float, change_4w: float, continued: bool) -> str:
    if continued:
        if latest >= 2_200_000:
            level = "elevated, suggesting people are staying unemployed longer"
        elif latest >= 1_800_000:
            level = "moderate"
        else:
            level = "low, suggesting insured unemployment is limited"
        noun = "Continued claims"
    else:
        if latest >= 300_000:
            level = "elevated, a sign of heavier layoffs"
        elif latest >= 230_000:
            level = "moderate"
        else:
            level = "low, a sign that layoffs remain limited"
        noun = "Initial claims"

    if change_4w >= (50_000 if continued else 15_000):
        path = "Over the past month the series has risen, which is a softer labor-market signal."
    elif change_4w <= (-50_000 if continued else -15_000):
        path = "Over the past month the series has fallen, which is a firmer labor-market signal."
    else:
        path = "Over the past month the series has been broadly steady."
    return f"{noun} are {level}. {path}"


def build_labor_briefing(snapshot: SeriesSnapshot) -> str:
    config = series_by_id(snapshot.meta.series_id)
    observations = snapshot.observations
    latest = observations[-1]
    previous = observations[-2] if len(observations) > 1 else latest
    month_ago = _prior(observations, 30)
    year_ago = _prior(observations, 365)
    four_weeks_ago = _prior(observations, 28)

    next_update = f"{snapshot.meta.next_update_date} {snapshot.meta.next_update_time}"
    source_updated = snapshot.meta.source_updated or "not listed on the FRED page"
    latest_label = (
        latest.date.strftime("%b %Y")
        if config.frequency == "monthly"
        else latest.date.isoformat()
    )

    if config.series_id == "UNRATE":
        what = (
            "The unemployment rate, or U-3, is the share of the labor force that is "
            "jobless and actively looking for work. It is the headline BLS measure of labor-market slack."
        )
        reading = unemployment_read(latest.value, latest.value - year_ago.value)
        period_change = format_change(config, latest.value - previous.value)
        period_label = "vs prior print"
    elif config.series_id == "U6RATE":
        what = (
            "U-6 is a broader underemployment rate. It counts the unemployed, people "
            "marginally attached to the labor force, and those working part time for economic reasons."
        )
        reading = u6_read(latest.value, latest.value - year_ago.value)
        period_change = format_change(config, latest.value - previous.value)
        period_label = "vs prior print"
    elif config.series_id == "ICSA":
        what = (
            "Initial claims are new filings for unemployment insurance after a job loss. "
            "They are a weekly read on layoffs and near-term labor-market stress."
        )
        reading = claims_read(latest.value, latest.value - four_weeks_ago.value, continued=False)
        period_change = format_change(config, latest.value - previous.value)
        period_label = "week"
    else:
        what = (
            "Continued claims, or insured unemployment, count people who already filed "
            "and are still receiving benefits. They show how long unemployment is lasting."
        )
        reading = claims_read(latest.value, latest.value - four_weeks_ago.value, continued=True)
        period_change = format_change(config, latest.value - previous.value)
        period_label = "week"

    year_change = format_change(config, latest.value - year_ago.value)
    month_change = format_change(config, latest.value - month_ago.value)
    stand_line = (
        f"[b]Where it stands today[/b]  {latest_label}: "
        f"[b]{format_value(config, latest.value)}[/b]  |  "
        f"{period_change} {period_label}  |  {year_change} year"
    )
    if config.frequency == "weekly":
        stand_line = (
            f"[b]Where it stands today[/b]  {latest_label}: "
            f"[b]{format_value(config, latest.value)}[/b]  |  "
            f"{period_change} week  |  {month_change} month  |  {year_change} year"
        )

    return "\n".join(
        [
            f"[b]What this report is[/b]  {what}",
            stand_line,
            f"[b]Economy and labor market[/b]  {reading}",
            (
                f"[b]Next update[/b]  {next_update}  |  FRED updated {source_updated}  |  "
                f"{cache_note(snapshot)}"
            ),
        ]
    )
