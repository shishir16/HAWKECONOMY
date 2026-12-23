from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ReportSpec:
    id: str
    nav_label: str
    title: str
    available: bool
    summary: str
    series_id: str | None = None


REPORTS: tuple[ReportSpec, ...] = (
    ReportSpec(
        id="sofr",
        nav_label="SOFR 30-Day",
        title="30-Day Average SOFR",
        available=True,
        summary="Compounded average of the Secured Overnight Financing Rate.",
        series_id="SOFR30DAYAVG",
    ),
    ReportSpec(
        id="unrate",
        nav_label="Unemployment",
        title="Unemployment Rate",
        available=True,
        summary="U-3 unemployment rate from the BLS household survey.",
        series_id="UNRATE",
    ),
    ReportSpec(
        id="u6rate",
        nav_label="U-6 Rate",
        title="U-6 Unemployment Rate",
        available=True,
        summary="Broader underemployment rate, including discouraged and part-time workers.",
        series_id="U6RATE",
    ),
    ReportSpec(
        id="icsa",
        nav_label="Initial Claims",
        title="Initial Claims",
        available=True,
        summary="Weekly new filings for unemployment insurance.",
        series_id="ICSA",
    ),
    ReportSpec(
        id="ccsa",
        nav_label="Continued Claims",
        title="Continued Claims",
        available=True,
        summary="Weekly insured unemployment, a read on people still receiving benefits.",
        series_id="CCSA",
    ),
    ReportSpec(
        id="cpi",
        nav_label="CPI",
        title="CPI Inflation",
        available=True,
        summary="Headline consumer inflation, 12-month change in CPI.",
        series_id="CPIAUCSL",
    ),
    ReportSpec(
        id="core-cpi",
        nav_label="Core CPI",
        title="Core CPI Inflation",
        available=True,
        summary="CPI inflation excluding food and energy.",
        series_id="CPILFESL",
    ),
    ReportSpec(
        id="pce",
        nav_label="PCE",
        title="PCE Inflation",
        available=True,
        summary="Headline PCE inflation, the Fed's preferred price gauge.",
        series_id="PCEPI",
    ),
    ReportSpec(
        id="core-pce",
        nav_label="Core PCE",
        title="Core PCE Inflation",
        available=True,
        summary="Core PCE inflation, the Fed's 2% target measure.",
        series_id="PCEPILFE",
    ),
    ReportSpec(
        id="gdp-growth",
        nav_label="GDP Growth",
        title="Real GDP Growth",
        available=True,
        summary="Annualized quarterly growth in real U.S. GDP.",
        series_id="A191RL1Q225SBEA",
    ),
    ReportSpec(
        id="real-gdp",
        nav_label="Real GDP",
        title="Real GDP",
        available=True,
        summary="Inflation-adjusted U.S. GDP level.",
        series_id="GDPC1",
    ),
    ReportSpec(
        id="us-debt",
        nav_label="US Debt",
        title="US Federal Debt",
        available=True,
        summary="Total U.S. federal public debt outstanding.",
        series_id="GFDEBTN",
    ),
    ReportSpec(
        id="debt-gdp",
        nav_label="Debt/GDP",
        title="Federal Debt to GDP",
        available=True,
        summary="Federal public debt as a percent of GDP.",
        series_id="GFDEGDQ188S",
    ),
    ReportSpec(
        id="wti",
        nav_label="WTI Crude",
        title="WTI Crude Oil",
        available=True,
        summary="U.S. benchmark crude oil price at Cushing, Oklahoma.",
        series_id="DCOILWTICO",
    ),
    ReportSpec(
        id="brent",
        nav_label="Brent Crude",
        title="Brent Crude Oil",
        available=True,
        summary="Global benchmark crude oil price.",
        series_id="DCOILBRENTEU",
    ),
    ReportSpec(
        id="gasoline",
        nav_label="Gasoline",
        title="US Regular Gasoline",
        available=True,
        summary="U.S. average retail price of regular gasoline.",
        series_id="GASREGW",
    ),
    ReportSpec(
        id="diesel",
        nav_label="Diesel",
        title="US Diesel",
        available=True,
        summary="U.S. average retail diesel price.",
        series_id="GASDESW",
    ),
    ReportSpec(
        id="natgas",
        nav_label="Nat Gas",
        title="Henry Hub Natural Gas",
        available=True,
        summary="U.S. Henry Hub natural gas spot price.",
        series_id="DHHNGSP",
    ),
    ReportSpec(
        id="jet-fuel",
        nav_label="Jet Fuel",
        title="Gulf Coast Jet Fuel",
        available=True,
        summary="U.S. Gulf Coast kerosene-type jet fuel spot price.",
        series_id="DJFUELUSGULF",
    ),
    ReportSpec(
        id="us-epu",
        nav_label="US Policy Unc.",
        title="US Policy Uncertainty",
        available=True,
        summary="News-based US economic policy uncertainty, including national disputes.",
        series_id="USEPUINDXD",
    ),
    ReportSpec(
        id="global-epu",
        nav_label="Global Policy",
        title="Global Policy Uncertainty",
        available=True,
        summary="GDP-weighted global economic policy uncertainty.",
        series_id="GEPUCURRENT",
    ),
    ReportSpec(
        id="world-wui",
        nav_label="World Uncert.",
        title="World Uncertainty Index",
        available=True,
        summary="World uncertainty from EIU country reports.",
        series_id="WUIGLOBALWEIGHTAVG",
    ),
    ReportSpec(
        id="gpr",
        nav_label="Geopolitical",
        title="Geopolitical Risk",
        available=True,
        summary="Daily geopolitical risk from war and international-dispute news.",
        series_id="GPRD",
    ),
    ReportSpec(
        id="pandemic-wui",
        nav_label="Pandemic Unc.",
        title="World Pandemic Uncertainty",
        available=True,
        summary="World pandemic uncertainty from EIU country reports.",
        series_id="WUPI",
    ),
    ReportSpec(
        id="disease-emv",
        nav_label="Disease News",
        title="Infectious Disease Uncertainty",
        available=True,
        summary="Equity-market volatility tied to infectious-disease news.",
        series_id="INFECTDISEMVTRACKD",
    ),
    ReportSpec(
        id="who-covid",
        nav_label="WHO COVID",
        title="WHO COVID-19 Cases",
        available=True,
        summary="Weekly new COVID-19 cases reported to WHO.",
        series_id="WHOCOVID",
    ),
    ReportSpec(
        id="unhcr-refugees",
        nav_label="UN Refugees",
        title="UNHCR Refugees",
        available=True,
        summary="Global refugee stock from the UN Refugee Agency.",
        series_id="UNHCRREF",
    ),
    ReportSpec(
        id="sofr-overnight",
        nav_label="SOFR Overnight",
        title="Overnight SOFR",
        available=True,
        summary="Daily overnight SOFR from the New York Fed.",
        series_id="SOFR",
    ),
    ReportSpec(
        id="fed-funds",
        nav_label="Fed Funds",
        title="Effective Federal Funds Rate",
        available=True,
        summary="Overnight unsecured lending rate between banks.",
        series_id="DFF",
    ),
    ReportSpec(
        id="treasury-10y",
        nav_label="10Y Treasury",
        title="10-Year Treasury Yield",
        available=True,
        summary="Benchmark long-term Treasury yield.",
        series_id="DGS10",
    ),
)


REPORT_GROUPS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("Rates", ("sofr", "sofr-overnight", "fed-funds", "treasury-10y")),
    ("Labor", ("unrate", "u6rate", "icsa", "ccsa")),
    ("Inflation", ("cpi", "core-cpi", "pce", "core-pce")),
    ("Growth & Debt", ("gdp-growth", "real-gdp", "us-debt", "debt-gdp")),
    ("Energy", ("wti", "brent", "gasoline", "diesel", "natgas", "jet-fuel")),
    (
        "Uncertainty",
        (
            "us-epu",
            "global-epu",
            "world-wui",
            "gpr",
            "pandemic-wui",
            "disease-emv",
            "who-covid",
            "unhcr-refugees",
        ),
    ),
)


def report_by_id(report_id: str) -> ReportSpec:
    for report in REPORTS:
        if report.id == report_id:
            return report
    raise KeyError(report_id)
