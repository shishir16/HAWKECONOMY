from __future__ import annotations

from datetime import date, timedelta

from fred_desk.fred import Observation, SeriesSnapshot
from fred_desk.labor import value_on_or_before, window_observations


def _value_on_or_before(observations: list[Observation], target: date) -> Observation | None:
    return value_on_or_before(observations, target)


def _bp(delta: float) -> str:
    basis_points = delta * 100
    sign = "+" if basis_points > 0 else ""
    return f"{sign}{basis_points:.1f} bp"


def _pct(value: float) -> str:
    return f"{value:.3f}%"


def liquidity_read(change_1m_bp: float, change_3m_bp: float) -> str:
    if change_1m_bp >= 8 or change_3m_bp >= 20:
        return (
            "Secured dollar funding is getting more expensive. That is a tighter "
            "liquidity signal: cash lent against Treasuries costs more, and floating-rate "
            "loans tied to SOFR reprice higher."
        )
    if change_1m_bp <= -8 or change_3m_bp <= -20:
        return (
            "Secured dollar funding is getting cheaper. That is an easier liquidity "
            "signal: repo cash is more readily available, and SOFR-linked borrowing costs ease."
        )
    return (
        "Secured funding costs are broadly steady. Repo liquidity looks orderly, and "
        "SOFR is tracking the current policy-rate setting without a sharp squeeze."
    )


def economy_read(latest: float, change_1y_bp: float) -> str:
    if latest >= 4.5:
        level = "restrictive"
    elif latest >= 3.0:
        level = "still firm"
    elif latest >= 1.5:
        level = "moderate"
    else:
        level = "very easy"

    if change_1y_bp >= 25:
        path = "Funding costs are higher than a year ago, so financial conditions have tightened."
    elif change_1y_bp <= -25:
        path = "Funding costs are lower than a year ago, so financial conditions have eased."
    else:
        path = "The year-over-year change is modest, so the broader rate backdrop is little changed."
    return f"At {_pct(latest)}, the 30-day average is {level} for the economy. {path}"


def build_sofr_briefing(snapshot: SeriesSnapshot) -> str:
    observations = snapshot.observations
    latest = observations[-1]
    previous = observations[-2] if len(observations) > 1 else latest
    month_ago = _value_on_or_before(observations, latest.date - timedelta(days=30)) or previous
    quarter_ago = _value_on_or_before(observations, latest.date - timedelta(days=90)) or previous
    year_ago = _value_on_or_before(observations, latest.date - timedelta(days=365)) or previous

    month_bp = (latest.value - month_ago.value) * 100
    quarter_bp = (latest.value - quarter_ago.value) * 100
    year_bp = (latest.value - year_ago.value) * 100

    cache_note = "disk cache" if snapshot.meta.from_cache else "fresh FRED download"
    if snapshot.meta.stale:
        cache_note = "stale disk cache"

    next_update = f"{snapshot.meta.next_update_date} {snapshot.meta.next_update_time}"
    source_updated = snapshot.meta.source_updated or "not listed on the FRED page"

    return "\n".join(
        [
            "[b]What SOFR is[/b]  "
            "SOFR is the overnight cost of borrowing cash against U.S. Treasuries. "
            "This series is the 30-day compounded average, so it lags overnight SOFR.",
            "[b]Where it stands today[/b]  "
            f"{latest.date.isoformat()}: [b]{_pct(latest.value)}[/b]  |  "
            f"{_bp(latest.value - previous.value)} day  |  "
            f"{_bp(latest.value - month_ago.value)} month  |  "
            f"{_bp(latest.value - year_ago.value)} year",
            "[b]Economy and liquidity[/b]  "
            f"{economy_read(latest.value, year_bp)} {liquidity_read(month_bp, quarter_bp)} "
            "A jump in overnight SOFR shows up here gradually as older days roll out of the window.",
            f"[b]Next update[/b]  {next_update}  |  FRED updated {source_updated}  |  {cache_note}",
        ]
    )
