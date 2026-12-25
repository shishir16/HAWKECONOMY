from __future__ import annotations

from datetime import timedelta

from fred_desk.fred import Observation, SeriesSnapshot
from fred_desk.labor import cache_note, format_change, format_value, value_on_or_before
from fred_desk.series import series_by_id

LIQUIDITY_SERIES = {
    "WALCL",
    "WSHOSHO",
    "WRESBAL",
    "RRPONTSYD",
    "WTREGEN",
    "M2SL",
}


def _prior(observations: list[Observation], days: int) -> Observation:
    latest = observations[-1]
    previous = observations[-2] if len(observations) > 1 else latest
    return value_on_or_before(observations, latest.date - timedelta(days=days)) or previous


def _yoy_pct(latest: float, year_ago: float) -> float | None:
    if year_ago == 0:
        return None
    return (latest / year_ago - 1.0) * 100.0


def _qe_read(subject: str, verb: str, yoy: float | None) -> str:
    if yoy is None:
        path = "A year-ago comparison is unavailable."
    elif yoy >= 2.0:
        path = (
            f"{subject} {verb} up {yoy:.1f}% from a year ago, a quantitative-easing "
            "style expansion that adds liquidity."
        )
    elif yoy <= -2.0:
        path = (
            f"{subject} {verb} down {abs(yoy):.1f}% from a year ago, a quantitative-tightening "
            "style runoff that drains liquidity."
        )
    else:
        path = f"{subject} {verb} little changed from a year ago ({yoy:+.1f}%)."
    return path


def _reserves_read(latest_tn: float, yoy: float | None) -> str:
    if latest_tn >= 2.95:
        level = "ample"
    elif latest_tn >= 2.5:
        level = "adequate"
    elif latest_tn >= 2.0:
        level = "tighter"
    else:
        level = "scarce"
    if yoy is None:
        path = "A year-ago comparison is unavailable."
    elif yoy >= 5.0:
        path = "Reserves are higher than a year ago, so banking-system cash is easier."
    elif yoy <= -5.0:
        path = "Reserves are lower than a year ago, so funding conditions have tightened."
    else:
        path = "Reserves are little changed from a year ago."
    return f"Bank reserves look {level} at ${latest_tn:.2f} tn. {path}"


def _rrp_read(latest: float, year_ago: float) -> str:
    if latest >= 500:
        level = "a large cash buffer parked at the Fed"
    elif latest >= 50:
        level = "a modest overnight cash buffer"
    else:
        level = "largely drained, so that spare cash cushion is mostly gone"
    if latest > year_ago + 50:
        path = "Usage is higher than a year ago."
    elif latest < year_ago - 50:
        path = "Usage is lower than a year ago, which can leave more cash in banks or money funds."
    else:
        path = "Usage is little changed from a year ago."
    return f"Overnight reverse repo is {level}. {path}"


def _tga_read(latest_bn: float, change_1y_bn: float | None) -> str:
    if latest_bn >= 800:
        level = "high, which keeps more cash out of the banking system"
    elif latest_bn >= 400:
        level = "moderate"
    else:
        level = "low, which leaves more cash in private markets"
    if change_1y_bn is None:
        path = "A year-ago comparison is unavailable."
    elif change_1y_bn >= 100:
        path = "The account is higher than a year ago, a liquidity drain."
    elif change_1y_bn <= -100:
        path = "The account is lower than a year ago, which can add liquidity as Treasury spends."
    else:
        path = "The account is little changed from a year ago."
    return f"Treasury cash at the Fed is {level} at ${latest_bn:.0f} bn. {path}"


def _m2_read(yoy: float | None) -> str:
    if yoy is None:
        return "A year-ago comparison is unavailable."
    if yoy >= 6.0:
        pace = "expanding quickly"
    elif yoy >= 2.0:
        pace = "growing at a moderate pace"
    elif yoy >= 0.0:
        pace = "barely growing"
    else:
        pace = "contracting"
    return (
        f"M2 is {pace}, {yoy:+.1f}% versus a year ago. "
        "Faster money growth usually supports credit and risk assets; contraction is a headwind."
    )


def build_liquidity_briefing(snapshot: SeriesSnapshot) -> str:
    config = series_by_id(snapshot.meta.series_id)
    observations = snapshot.observations
    latest = observations[-1]
    previous = observations[-2] if len(observations) > 1 else latest
    month_ago = _prior(observations, 30)
    year_ago = _prior(observations, 365)
    next_update = f"{snapshot.meta.next_update_date} {snapshot.meta.next_update_time}"
    source_updated = snapshot.meta.source_updated or "not listed on the FRED page"
    yoy = _yoy_pct(latest.value, year_ago.value)

    descriptions = {
        "WALCL": (
            "This is the Federal Reserve's total assets. A rising balance sheet is "
            "quantitative easing; a falling balance sheet is quantitative tightening."
        ),
        "WSHOSHO": (
            "This is the Fed's outright holdings of Treasury and mortgage-backed securities, "
            "the core portfolio built during QE and reduced during QT."
        ),
        "WRESBAL": (
            "These are reserve balances that banks hold at the Federal Reserve. "
            "They are the system's most immediate cash cushion."
        ),
        "RRPONTSYD": (
            "Overnight reverse repo is cash that money funds and other counterparties "
            "park at the Fed. Heavy use marks surplus liquidity; a drained facility "
            "means that buffer is gone."
        ),
        "WTREGEN": (
            "The Treasury General Account is the federal government's checking account "
            "at the Fed. When the TGA rises, cash leaves banks; when it falls, cash returns."
        ),
        "M2SL": (
            "M2 is the broad U.S. money supply: cash, checking, savings, small time deposits, "
            "and retail money-market funds."
        ),
    }

    if config.series_id == "WALCL":
        reading = _qe_read("The Fed balance sheet", "is", yoy)
        implication = "Quantitative easing and tightening"
    elif config.series_id == "WSHOSHO":
        reading = _qe_read("Fed securities holdings", "are", yoy)
        implication = "The QE portfolio"
    elif config.series_id == "WRESBAL":
        reading = _reserves_read(latest.value / 1_000_000, yoy)
        implication = "Banking-system liquidity"
    elif config.series_id == "RRPONTSYD":
        reading = _rrp_read(latest.value, year_ago.value)
        implication = "Parked cash and money-market liquidity"
    elif config.series_id == "WTREGEN":
        change_1y_bn = (latest.value - year_ago.value) / 1000.0
        reading = _tga_read(latest.value / 1000.0, change_1y_bn)
        implication = "Treasury cash and reserve drain"
    else:
        reading = _m2_read(yoy)
        implication = "Broad money and credit"

    if config.frequency == "weekly":
        stand_line = (
            f"[b]Where it stands today[/b]  week of {latest.date.isoformat()}: "
            f"[b]{format_value(config, latest.value)}[/b]  |  "
            f"{format_change(config, latest.value - previous.value)} week  |  "
            f"{format_change(config, latest.value - month_ago.value)} month  |  "
            f"{format_change(config, latest.value - year_ago.value)} year"
        )
    elif config.frequency == "monthly":
        stand_line = (
            f"[b]Where it stands today[/b]  {latest.date.strftime('%b %Y')}: "
            f"[b]{format_value(config, latest.value)}[/b]  |  "
            f"{format_change(config, latest.value - previous.value)} month  |  "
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
            f"[b]{implication}[/b]  {reading}",
            (
                f"[b]Next update[/b]  {next_update}  |  FRED updated {source_updated}  |  "
                f"{cache_note(snapshot)}"
            ),
        ]
    )
