from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta

from fred_desk.fred import Observation, SeriesSnapshot, load_series
from fred_desk.inflation import yoy_observations
from fred_desk.labor import format_value, value_on_or_before
from fred_desk.series import series_by_id

SUMMARY_SERIES = (
    "UNRATE",
    "ICSA",
    "CPIAUCSL",
    "PCEPILFE",
    "A191RL1Q225SBEA",
    "SOFR30DAYAVG",
    "GFDEGDQ188S",
    "DCOILWTICO",
    "GASREGW",
    "USEPUINDXD",
    "GPRD",
    "WUIGLOBALWEIGHTAVG",
    "WALCL",
    "WRESBAL",
    "RRPONTSYD",
    "M2SL",
)

SECTOR_ETFS = (
    ("XLB", "Materials"),
    ("XLC", "Communication Services"),
    ("XLE", "Energy"),
    ("XLF", "Financials"),
    ("XLI", "Industrials"),
    ("XLK", "Technology"),
    ("XLP", "Consumer Staples"),
    ("XLRE", "Real Estate"),
    ("XLU", "Utilities"),
    ("XLV", "Health Care"),
    ("XLY", "Consumer Discretionary"),
)


@dataclass(frozen=True)
class FactorScore:
    name: str
    score: int
    reading: str
    reason: str


@dataclass(frozen=True)
class SectorOutlook:
    symbol: str
    sector: str
    score: int
    outlook: str
    reason: str


@dataclass
class MarketSummary:
    factors: list[FactorScore]
    sectors: list[SectorOutlook]
    overall: int
    notes: list[str]


def _clamp(score: float) -> int:
    return max(1, min(10, int(round(score))))


def _latest(snapshot: SeriesSnapshot) -> Observation:
    return snapshot.observations[-1]


def _year_ago(snapshot: SeriesSnapshot) -> Observation:
    latest = _latest(snapshot)
    return (
        value_on_or_before(snapshot.observations, latest.date - timedelta(days=365))
        or snapshot.observations[0]
    )


def _yoy_latest(snapshot: SeriesSnapshot) -> Observation | None:
    transformed = yoy_observations(snapshot.observations)
    return transformed[-1] if transformed else None


def load_summary_snapshots() -> dict[str, SeriesSnapshot]:
    snapshots: dict[str, SeriesSnapshot] = {}
    errors: list[str] = []
    for series_id in SUMMARY_SERIES:
        try:
            snapshots[series_id] = load_series(series_id)
        except Exception as exc:  # noqa: BLE001
            errors.append(f"{series_id}: {exc}")
    if not snapshots:
        raise RuntimeError("Could not load any summary series: " + "; ".join(errors))
    return snapshots


def _unemployment_score(snapshots: dict[str, SeriesSnapshot]) -> FactorScore:
    snap = snapshots.get("UNRATE")
    if snap is None:
        return FactorScore("Unemployment", 5, "n/a", "Unemployment data is unavailable.")
    latest = _latest(snap)
    year_ago = _year_ago(snap)
    score = 9.0
    if latest.value >= 6.0:
        score = 3.0
    elif latest.value >= 5.0:
        score = 5.0
    elif latest.value >= 4.5:
        score = 6.5
    elif latest.value >= 4.0:
        score = 8.0
    elif latest.value >= 3.5:
        score = 8.5
    change = latest.value - year_ago.value
    if change >= 0.4:
        score -= 1.5
    elif change <= -0.3:
        score += 0.5
    claims = snapshots.get("ICSA")
    claims_text = ""
    if claims is not None:
        claims_latest = _latest(claims).value
        claims_text = f" Initial claims are {claims_latest:,.0f}."
        if claims_latest >= 300_000:
            score -= 1.5
        elif claims_latest >= 230_000:
            score -= 0.5
    reason = (
        f"Unemployment is {latest.value:.1f}%, {change:+.1f} pp versus a year ago."
        f"{claims_text} A still-low jobless rate supports consumer spending."
        if latest.value < 5.0
        else f"Unemployment is {latest.value:.1f}%, which is less supportive for equities."
    )
    return FactorScore(
        "Unemployment",
        _clamp(score),
        f"{latest.value:.1f}%",
        reason,
    )


def _inflation_score(snapshots: dict[str, SeriesSnapshot]) -> FactorScore:
    cpi = snapshots.get("CPIAUCSL")
    core = snapshots.get("PCEPILFE")
    cpi_yoy = _yoy_latest(cpi) if cpi else None
    core_yoy = _yoy_latest(core) if core else None
    if cpi_yoy is None and core_yoy is None:
        return FactorScore("Inflation", 5, "n/a", "Inflation data is unavailable.")
    headline = cpi_yoy.value if cpi_yoy else core_yoy.value
    core_value = core_yoy.value if core_yoy else headline
    gap = max(headline, core_value) - 2.0
    if gap <= 0.3:
        score = 9.0
    elif gap <= 0.8:
        score = 7.5
    elif gap <= 1.5:
        score = 5.5
    elif gap <= 2.5:
        score = 4.0
    else:
        score = 2.5
    reading = []
    if cpi_yoy:
        reading.append(f"CPI {cpi_yoy.value:.1f}%")
    if core_yoy:
        reading.append(f"core PCE {core_yoy.value:.1f}%")
    reason = (
        f"{' and '.join(reading)} versus the Fed's 2% goal. "
        "Inflation still above target keeps policy tighter than a 2% world."
        if max(headline, core_value) > 2.4
        else f"{' and '.join(reading)} is close to the Fed's 2% goal."
    )
    return FactorScore("Inflation", _clamp(score), ", ".join(reading), reason)


def _growth_score(snapshots: dict[str, SeriesSnapshot]) -> FactorScore:
    snap = snapshots.get("A191RL1Q225SBEA")
    if snap is None:
        return FactorScore("Growth", 5, "n/a", "GDP growth data is unavailable.")
    latest = _latest(snap)
    if latest.value >= 3.0:
        score = 9.0
    elif latest.value >= 2.0:
        score = 7.5
    elif latest.value >= 1.0:
        score = 6.0
    elif latest.value >= 0.0:
        score = 4.5
    else:
        score = 2.5
    return FactorScore(
        "Growth",
        _clamp(score),
        f"{latest.value:.1f}% SAAR",
        f"Real GDP is growing at {latest.value:.1f}% annualized, which is supportive for earnings."
        if latest.value >= 2.0
        else f"Real GDP growth is {latest.value:.1f}%, a softer backdrop for equities.",
    )


def _rates_score(snapshots: dict[str, SeriesSnapshot]) -> FactorScore:
    snap = snapshots.get("SOFR30DAYAVG")
    if snap is None:
        return FactorScore("Rates", 5, "n/a", "SOFR data is unavailable.")
    latest = _latest(snap)
    if latest.value <= 2.5:
        score = 8.5
    elif latest.value <= 3.5:
        score = 7.0
    elif latest.value <= 4.5:
        score = 6.0
    elif latest.value <= 5.5:
        score = 4.5
    else:
        score = 3.0
    return FactorScore(
        "Rates",
        _clamp(score),
        f"{latest.value:.3f}%",
        f"The 30-day average SOFR is {latest.value:.3f}%. "
        "Funding costs are moderate, neither crisis-easy nor highly restrictive.",
    )


def _energy_score(snapshots: dict[str, SeriesSnapshot]) -> FactorScore:
    oil = snapshots.get("DCOILWTICO")
    gas = snapshots.get("GASREGW")
    if oil is None and gas is None:
        return FactorScore("Energy", 5, "n/a", "Energy price data is unavailable.")
    oil_value = _latest(oil).value if oil else 75.0
    gas_value = _latest(gas).value if gas else 3.3
    score = 7.0
    if oil_value >= 100 or gas_value >= 4.5:
        score = 3.5
    elif oil_value >= 90 or gas_value >= 4.0:
        score = 5.0
    elif oil_value <= 60 and gas_value <= 3.0:
        score = 8.0
    reading = []
    if oil:
        reading.append(format_value(series_by_id("DCOILWTICO"), oil_value))
    if gas:
        reading.append(format_value(series_by_id("GASREGW"), gas_value))
    return FactorScore(
        "Energy",
        _clamp(score),
        ", ".join(reading),
        "Energy prices are moderate for the broad market, though still a household cost."
        if score >= 6
        else "Elevated energy prices squeeze consumers and transport-heavy sectors.",
    )


def _uncertainty_score(snapshots: dict[str, SeriesSnapshot]) -> FactorScore:
    epu = snapshots.get("USEPUINDXD")
    gpr = snapshots.get("GPRD")
    wui = snapshots.get("WUIGLOBALWEIGHTAVG")
    score = 7.0
    bits = []
    if epu:
        value = _latest(epu).value
        bits.append(f"US policy uncertainty {value:.0f}")
        if value >= 250:
            score -= 2.5
        elif value >= 150:
            score -= 1.0
    if gpr:
        value = _latest(gpr).value
        bits.append(f"geopolitical risk {value:.0f}")
        if value >= 150:
            score -= 2.0
        elif value >= 100:
            score -= 1.0
    if wui:
        value = _latest(wui).value
        bits.append(f"world uncertainty {value:,.0f}")
        if value >= 40000:
            score -= 1.0
    if not bits:
        return FactorScore("Uncertainty", 5, "n/a", "Uncertainty data is unavailable.")
    return FactorScore(
        "Uncertainty",
        _clamp(score),
        "; ".join(bits),
        "Policy and geopolitical uncertainty are elevated, which can cap equity multiples."
        if score <= 5
        else "Uncertainty is contained enough for a constructive equity backdrop.",
    )


def _liquidity_score(snapshots: dict[str, SeriesSnapshot]) -> FactorScore:
    assets = snapshots.get("WALCL")
    reserves = snapshots.get("WRESBAL")
    rrp = snapshots.get("RRPONTSYD")
    m2 = snapshots.get("M2SL")
    if assets is None and reserves is None and rrp is None and m2 is None:
        return FactorScore("Liquidity", 5, "n/a", "Liquidity and QE data is unavailable.")

    score = 6.0
    bits: list[str] = []
    if assets is not None:
        latest = _latest(assets)
        year_ago = _year_ago(assets)
        yoy = (latest.value / year_ago.value - 1.0) * 100.0 if year_ago.value else 0.0
        bits.append(f"Fed assets {format_value(series_by_id('WALCL'), latest.value)} ({yoy:+.1f}% year)")
        if yoy >= 2.0:
            score += 1.5
        elif yoy >= 0.5:
            score += 0.5
        elif yoy <= -3.0:
            score -= 2.0
        elif yoy <= -1.0:
            score -= 1.0
    if reserves is not None:
        latest = _latest(reserves)
        reserves_tn = latest.value / 1_000_000
        bits.append(f"reserves {format_value(series_by_id('WRESBAL'), latest.value)}")
        if reserves_tn >= 2.95:
            score += 1.0
        elif reserves_tn >= 2.5:
            score += 0.5
        elif reserves_tn < 2.0:
            score -= 1.5
    if rrp is not None:
        latest = _latest(rrp)
        bits.append(f"ON RRP {format_value(series_by_id('RRPONTSYD'), latest.value)}")
        if latest.value >= 500:
            score += 0.5
        elif latest.value < 50:
            score -= 0.5
    if m2 is not None:
        latest = _latest(m2)
        year_ago = _year_ago(m2)
        yoy = (latest.value / year_ago.value - 1.0) * 100.0 if year_ago.value else 0.0
        bits.append(f"M2 {yoy:+.1f}% year")
        if yoy >= 6.0:
            score += 1.0
        elif yoy >= 3.0:
            score += 0.5
        elif yoy < 0.0:
            score -= 1.5

    if score >= 7:
        reason = (
            "Fed liquidity is supportive: the balance sheet, reserves, or money supply "
            "are adding cash that can lift equity valuations."
        )
    elif score <= 5:
        reason = (
            "Liquidity is tighter: QT, thinner reserves, or slower money growth "
            "are a headwind for risk assets."
        )
    else:
        reason = (
            "Liquidity is mixed. QE/QT, bank reserves, reverse repo, and M2 are "
            "neither a clear tailwind nor a crisis squeeze."
        )
    return FactorScore("Liquidity", _clamp(score), "; ".join(bits), reason)


def _fiscal_score(snapshots: dict[str, SeriesSnapshot]) -> FactorScore:
    snap = snapshots.get("GFDEGDQ188S")
    if snap is None:
        return FactorScore("Debt", 5, "n/a", "Debt/GDP data is unavailable.")
    latest = _latest(snap)
    if latest.value >= 120:
        score = 4.5
    elif latest.value >= 100:
        score = 5.5
    elif latest.value >= 80:
        score = 7.0
    else:
        score = 8.0
    return FactorScore(
        "Debt",
        _clamp(score),
        f"{latest.value:.1f}% of GDP",
        f"Federal debt is {latest.value:.1f}% of GDP. A high debt load is a longer-term valuation headwind.",
    )


def _outlook_label(score: int) -> str:
    if score >= 7:
        return "Favorable"
    if score >= 5:
        return "Mixed"
    return "Unfavorable"


def _sector_outlooks(factors: dict[str, FactorScore]) -> list[SectorOutlook]:
    unemployment = factors["Unemployment"].score
    inflation = factors["Inflation"].score
    growth = factors["Growth"].score
    rates = factors["Rates"].score
    energy = factors["Energy"].score
    uncertainty = factors["Uncertainty"].score
    liquidity = factors["Liquidity"].score
    broad = _clamp(
        (unemployment + inflation + growth + rates + energy + uncertainty + liquidity) / 7
    )

    specs = {
        "XLB": (
            _clamp((growth + energy + broad) / 3),
            "Materials benefit from solid growth, but high energy and uncertainty can weigh on demand.",
        ),
        "XLC": (
            _clamp((growth + uncertainty + rates) / 3),
            "Communication services prefer steady growth and calmer uncertainty.",
        ),
        "XLE": (
            _clamp(11 - energy),
            "Energy stocks usually do better when oil and fuel prices are firm.",
        ),
        "XLF": (
            _clamp((rates + unemployment + growth + liquidity) / 4),
            "Financials can handle moderate rates if jobs, growth, and liquidity stay intact.",
        ),
        "XLI": (
            _clamp((growth + energy + unemployment) / 3),
            "Industrials need growth and manageable diesel and input costs.",
        ),
        "XLK": (
            _clamp((growth + rates + uncertainty + liquidity) / 4),
            "Technology is sensitive to growth, funding costs, liquidity, and risk appetite.",
        ),
        "XLP": (
            _clamp((11 - uncertainty + inflation + 6) / 3),
            "Staples are defensive when uncertainty is high, but they are not a high-beta growth play.",
        ),
        "XLRE": (
            _clamp((rates + inflation + unemployment + liquidity) / 4),
            "Real estate is helped by easier rates and liquidity, and hurt by sticky inflation.",
        ),
        "XLU": (
            _clamp((rates + 11 - uncertainty + 6) / 3),
            "Utilities are defensive and rate-sensitive; high uncertainty can support them.",
        ),
        "XLV": (
            _clamp((unemployment + 11 - uncertainty + 6) / 3),
            "Health care is relatively defensive when uncertainty is elevated.",
        ),
        "XLY": (
            _clamp((unemployment + inflation + energy + growth + liquidity) / 5),
            "Discretionary spending needs jobs, tolerable inflation, manageable pump prices, and easy enough liquidity.",
        ),
    }
    outlooks: list[SectorOutlook] = []
    for symbol, sector in SECTOR_ETFS:
        score, reason = specs[symbol]
        outlooks.append(
            SectorOutlook(
                symbol=symbol,
                sector=sector,
                score=score,
                outlook=_outlook_label(score),
                reason=reason,
            )
        )
    return outlooks


def build_market_summary(
    snapshots: dict[str, SeriesSnapshot] | None = None,
) -> MarketSummary:
    data = snapshots or load_summary_snapshots()
    factors = [
        _unemployment_score(data),
        _inflation_score(data),
        _growth_score(data),
        _rates_score(data),
        _liquidity_score(data),
        _energy_score(data),
        _uncertainty_score(data),
        _fiscal_score(data),
    ]
    by_name = {factor.name: factor for factor in factors}
    sectors = _sector_outlooks(by_name)
    overall = _clamp(sum(factor.score for factor in factors) / len(factors))
    notes = [
        "Scores run from 1 to 10. 10 is most favorable for US equities.",
        "This is a rules-based desk view from the latest cached reports, not a trade recommendation.",
    ]
    missing = [series_id for series_id in SUMMARY_SERIES if series_id not in data]
    if missing:
        notes.append("Missing series: " + ", ".join(missing))
    return MarketSummary(factors=factors, sectors=sectors, overall=overall, notes=notes)


def summary_context(summary: MarketSummary) -> str:
    lines = [
        f"Overall equity-condition score: {summary.overall}/10",
        "Factor scores:",
    ]
    for factor in summary.factors:
        lines.append(
            f"- {factor.name}: {factor.score}/10 | {factor.reading} | {factor.reason}"
        )
    lines.append("Sector SPDR outlooks:")
    for sector in summary.sectors:
        lines.append(
            f"- {sector.symbol} {sector.sector}: {sector.score}/10 {sector.outlook} | {sector.reason}"
        )
    return "\n".join(lines)


def summary_briefing(summary: MarketSummary) -> str:
    best = max(summary.sectors, key=lambda item: item.score)
    worst = min(summary.sectors, key=lambda item: item.score)
    return "\n".join(
        [
            (
                "[b]What this summary is[/b]  A 1-10 scorecard of current US conditions "
                "for equities, plus a sector SPDR outlook."
            ),
            (
                f"[b]Overall[/b]  {summary.overall}/10. "
                f"Strongest sector read: {best.symbol} {best.outlook.lower()}. "
                f"Weakest sector read: {worst.symbol} {worst.outlook.lower()}."
            ),
            (
                "[b]How to use it[/b]  10 is most favorable for US stocks, 1 is least favorable. "
                "Ask Grok from this screen if a key is set in Settings or XAI_API_KEY."
            ),
            f"[b]Note[/b]  {summary.notes[1]}",
        ]
    )
