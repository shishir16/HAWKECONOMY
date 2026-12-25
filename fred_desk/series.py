from __future__ import annotations

from dataclasses import dataclass
from datetime import time


@dataclass(frozen=True)
class SeriesConfig:
    series_id: str
    title: str
    release_id: int
    release_time: time
    frequency: str
    units: str
    chart_ylabel: str
    default_years: int
    bls_schedule_url: str | None = None
    bea_report_name: str | None = None
    transform: str | None = None
    source: str = "fred"
    source_name: str = "FRED"
    data_url: str | None = None
    page_url: str | None = None
    update_frequency: str | None = None
    weekly_weekday: int | None = None
    spread_long: str | None = None
    spread_short: str | None = None

    @property
    def csv_url(self) -> str:
        if self.data_url:
            return self.data_url
        return f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={self.series_id}"

    @property
    def series_url(self) -> str:
        if self.page_url:
            return self.page_url
        return f"https://fred.stlouisfed.org/series/{self.series_id}"


SOFR = SeriesConfig(
    series_id="SOFR30DAYAVG",
    title="30-Day Average SOFR",
    release_id=483,
    release_time=time(7, 0),
    frequency="daily",
    units="percent",
    chart_ylabel="Percent",
    default_years=2,
)

UNRATE = SeriesConfig(
    series_id="UNRATE",
    title="Unemployment Rate",
    release_id=50,
    release_time=time(7, 30),
    frequency="monthly",
    units="percent",
    chart_ylabel="Percent",
    default_years=10,
    bls_schedule_url="https://www.bls.gov/schedule/news_release/empsit.htm",
)

U6RATE = SeriesConfig(
    series_id="U6RATE",
    title="U-6 Unemployment Rate",
    release_id=50,
    release_time=time(7, 30),
    frequency="monthly",
    units="percent",
    chart_ylabel="Percent",
    default_years=10,
    bls_schedule_url="https://www.bls.gov/schedule/news_release/empsit.htm",
)

ICSA = SeriesConfig(
    series_id="ICSA",
    title="Initial Claims",
    release_id=180,
    release_time=time(7, 30),
    frequency="weekly",
    units="number",
    chart_ylabel="Claims",
    default_years=2,
)

CCSA = SeriesConfig(
    series_id="CCSA",
    title="Continued Claims",
    release_id=180,
    release_time=time(7, 30),
    frequency="weekly",
    units="number",
    chart_ylabel="Claims",
    default_years=2,
)

CPI = SeriesConfig(
    series_id="CPIAUCSL",
    title="CPI Inflation",
    release_id=10,
    release_time=time(7, 30),
    frequency="monthly",
    units="percent",
    chart_ylabel="Percent",
    default_years=10,
    bls_schedule_url="https://www.bls.gov/schedule/news_release/cpi.htm",
    transform="yoy",
)

CORE_CPI = SeriesConfig(
    series_id="CPILFESL",
    title="Core CPI Inflation",
    release_id=10,
    release_time=time(7, 30),
    frequency="monthly",
    units="percent",
    chart_ylabel="Percent",
    default_years=10,
    bls_schedule_url="https://www.bls.gov/schedule/news_release/cpi.htm",
    transform="yoy",
)

PCE = SeriesConfig(
    series_id="PCEPI",
    title="PCE Inflation",
    release_id=54,
    release_time=time(7, 30),
    frequency="monthly",
    units="percent",
    chart_ylabel="Percent",
    default_years=10,
    bea_report_name="Personal Income and Outlays",
    transform="yoy",
)

CORE_PCE = SeriesConfig(
    series_id="PCEPILFE",
    title="Core PCE Inflation",
    release_id=54,
    release_time=time(7, 30),
    frequency="monthly",
    units="percent",
    chart_ylabel="Percent",
    default_years=10,
    bea_report_name="Personal Income and Outlays",
    transform="yoy",
)

GDP_GROWTH = SeriesConfig(
    series_id="A191RL1Q225SBEA",
    title="Real GDP Growth",
    release_id=53,
    release_time=time(7, 30),
    frequency="quarterly",
    units="percent",
    chart_ylabel="Percent",
    default_years=10,
    bea_report_name="Gross Domestic Product",
)

REAL_GDP = SeriesConfig(
    series_id="GDPC1",
    title="Real GDP",
    release_id=53,
    release_time=time(7, 30),
    frequency="quarterly",
    units="billions",
    chart_ylabel="Trillions",
    default_years=20,
    bea_report_name="Gross Domestic Product",
)

US_DEBT = SeriesConfig(
    series_id="GFDEBTN",
    title="US Federal Debt",
    release_id=80,
    release_time=time(15, 0),
    frequency="quarterly",
    units="millions",
    chart_ylabel="Trillions",
    default_years=20,
)

DEBT_GDP = SeriesConfig(
    series_id="GFDEGDQ188S",
    title="Federal Debt to GDP",
    release_id=263,
    release_time=time(7, 30),
    frequency="quarterly",
    units="percent",
    chart_ylabel="Percent of GDP",
    default_years=20,
)

US_EPU = SeriesConfig(
    series_id="USEPUINDXD",
    title="US Policy Uncertainty",
    release_id=279,
    release_time=time(8, 0),
    frequency="daily",
    units="index",
    chart_ylabel="Index",
    default_years=2,
)

GLOBAL_EPU = SeriesConfig(
    series_id="GEPUCURRENT",
    title="Global Policy Uncertainty",
    release_id=279,
    release_time=time(8, 0),
    frequency="monthly",
    units="index",
    chart_ylabel="Index",
    default_years=10,
)

WORLD_UNCERTAINTY = SeriesConfig(
    series_id="WUIGLOBALWEIGHTAVG",
    title="World Uncertainty Index",
    release_id=470,
    release_time=time(14, 0),
    frequency="quarterly",
    units="index",
    chart_ylabel="Index",
    default_years=20,
)

PANDEMIC_UNCERTAINTY = SeriesConfig(
    series_id="WUPI",
    title="World Pandemic Uncertainty",
    release_id=470,
    release_time=time(14, 0),
    frequency="quarterly",
    units="index",
    chart_ylabel="Index",
    default_years=20,
)

DISEASE_EMV = SeriesConfig(
    series_id="INFECTDISEMVTRACKD",
    title="Infectious Disease Uncertainty",
    release_id=279,
    release_time=time(8, 0),
    frequency="daily",
    units="index",
    chart_ylabel="Index",
    default_years=2,
)

GPR = SeriesConfig(
    series_id="GPRD",
    title="Geopolitical Risk",
    release_id=0,
    release_time=time(9, 0),
    frequency="daily",
    units="index",
    chart_ylabel="Index",
    default_years=2,
    source="gpr",
    source_name="Caldara-Iacoviello GPR",
    data_url="https://www.matteoiacoviello.com/gpr_files/data_gpr_daily_recent.dta",
    page_url="https://www.matteoiacoviello.com/gpr.htm",
)

WHO_COVID = SeriesConfig(
    series_id="WHOCOVID",
    title="WHO COVID-19 Cases",
    release_id=0,
    release_time=time(12, 0),
    frequency="weekly",
    units="cases",
    chart_ylabel="Cases",
    default_years=3,
    source="who",
    source_name="WHO",
    data_url="https://srhdpeuwpubsa.blob.core.windows.net/whdh/COVID/WHO-COVID-19-global-data.csv",
    page_url="https://data.who.int/dashboards/covid19/data",
)

WTI = SeriesConfig(
    series_id="DCOILWTICO",
    title="WTI Crude Oil",
    release_id=212,
    release_time=time(14, 30),
    frequency="daily",
    units="usd_bbl",
    chart_ylabel="Dollars per Barrel",
    default_years=2,
    update_frequency="weekly",
    weekly_weekday=2,
)

BRENT = SeriesConfig(
    series_id="DCOILBRENTEU",
    title="Brent Crude Oil",
    release_id=212,
    release_time=time(14, 30),
    frequency="daily",
    units="usd_bbl",
    chart_ylabel="Dollars per Barrel",
    default_years=2,
    update_frequency="weekly",
    weekly_weekday=2,
)

GASOLINE = SeriesConfig(
    series_id="GASREGW",
    title="US Regular Gasoline",
    release_id=183,
    release_time=time(9, 0),
    frequency="weekly",
    units="usd_gal",
    chart_ylabel="Dollars per Gallon",
    default_years=2,
    weekly_weekday=1,
)

DIESEL = SeriesConfig(
    series_id="GASDESW",
    title="US Diesel",
    release_id=183,
    release_time=time(9, 0),
    frequency="weekly",
    units="usd_gal",
    chart_ylabel="Dollars per Gallon",
    default_years=2,
    weekly_weekday=1,
)

NATGAS = SeriesConfig(
    series_id="DHHNGSP",
    title="Henry Hub Natural Gas",
    release_id=342,
    release_time=time(12, 30),
    frequency="daily",
    units="usd_mmbtu",
    chart_ylabel="Dollars per MMBtu",
    default_years=2,
    update_frequency="weekly",
    weekly_weekday=2,
)

JET_FUEL = SeriesConfig(
    series_id="DJFUELUSGULF",
    title="Gulf Coast Jet Fuel",
    release_id=212,
    release_time=time(14, 30),
    frequency="daily",
    units="usd_gal",
    chart_ylabel="Dollars per Gallon",
    default_years=2,
    update_frequency="weekly",
    weekly_weekday=2,
)

SOFR_OVERNIGHT = SeriesConfig(
    series_id="SOFR",
    title="Overnight SOFR",
    release_id=445,
    release_time=time(7, 0),
    frequency="daily",
    units="percent",
    chart_ylabel="Percent",
    default_years=2,
)

FED_FUNDS = SeriesConfig(
    series_id="DFF",
    title="Effective Federal Funds Rate",
    release_id=18,
    release_time=time(15, 15),
    frequency="daily",
    units="percent",
    chart_ylabel="Percent",
    default_years=2,
)

TREASURY_10Y = SeriesConfig(
    series_id="DGS10",
    title="10-Year Treasury Yield",
    release_id=18,
    release_time=time(15, 15),
    frequency="daily",
    units="percent",
    chart_ylabel="Percent",
    default_years=2,
)

TREASURY_3Y = SeriesConfig(
    series_id="DGS3",
    title="3-Year Treasury Yield",
    release_id=18,
    release_time=time(15, 15),
    frequency="daily",
    units="percent",
    chart_ylabel="Percent",
    default_years=2,
)

TREASURY_10Y3Y = SeriesConfig(
    series_id="T10Y3Y",
    title="10Y-3Y Treasury Spread",
    release_id=18,
    release_time=time(15, 15),
    frequency="daily",
    units="percent",
    chart_ylabel="Percent",
    default_years=2,
    source="spread",
    source_name="FRED",
    page_url="https://fred.stlouisfed.org/graph/?g=u15t",
    spread_long="DGS10",
    spread_short="DGS3",
)

STOCK_VIX = SeriesConfig(
    series_id="VIXCLS",
    title="Stock Market VIX",
    release_id=200,
    release_time=time(8, 30),
    frequency="daily",
    units="index",
    chart_ylabel="Index",
    default_years=2,
)

BOND_MOVE = SeriesConfig(
    series_id="MOVE",
    title="Bond Market MOVE",
    release_id=0,
    release_time=time(16, 30),
    frequency="daily",
    units="index",
    chart_ylabel="Index",
    default_years=2,
    source="move",
    source_name="ICE BofA / Yahoo Finance",
    page_url="https://finance.yahoo.com/quote/%5EMOVE",
)

UNHCR_REFUGEES = SeriesConfig(
    series_id="UNHCRREF",
    title="UNHCR Refugees",
    release_id=0,
    release_time=time(12, 0),
    frequency="annual",
    units="people",
    chart_ylabel="Refugees",
    default_years=20,
    source="unhcr",
    source_name="UNHCR",
    data_url="https://api.unhcr.org/population/v1/population/",
    page_url="https://www.unhcr.org/refugee-statistics",
)

FED_ASSETS = SeriesConfig(
    series_id="WALCL",
    title="Fed Total Assets",
    release_id=20,
    release_time=time(15, 30),
    frequency="weekly",
    units="millions",
    chart_ylabel="Trillions",
    default_years=10,
    weekly_weekday=3,
)

FED_HOLDINGS = SeriesConfig(
    series_id="WSHOSHO",
    title="Fed Securities Held Outright",
    release_id=20,
    release_time=time(15, 30),
    frequency="weekly",
    units="millions",
    chart_ylabel="Trillions",
    default_years=10,
    weekly_weekday=3,
)

BANK_RESERVES = SeriesConfig(
    series_id="WRESBAL",
    title="Bank Reserve Balances",
    release_id=20,
    release_time=time(15, 30),
    frequency="weekly",
    units="millions",
    chart_ylabel="Trillions",
    default_years=10,
    weekly_weekday=3,
)

REVERSE_REPO = SeriesConfig(
    series_id="RRPONTSYD",
    title="Overnight Reverse Repo",
    release_id=379,
    release_time=time(13, 0),
    frequency="daily",
    units="billions",
    chart_ylabel="Billions",
    default_years=5,
)

TGA_CASH = SeriesConfig(
    series_id="WTREGEN",
    title="Treasury General Account",
    release_id=20,
    release_time=time(15, 30),
    frequency="weekly",
    units="millions",
    chart_ylabel="Billions",
    default_years=5,
    weekly_weekday=3,
)

M2_MONEY = SeriesConfig(
    series_id="M2SL",
    title="M2 Money Supply",
    release_id=21,
    release_time=time(12, 0),
    frequency="monthly",
    units="billions",
    chart_ylabel="Trillions",
    default_years=10,
)

SERIES: dict[str, SeriesConfig] = {
    config.series_id: config
    for config in (
        SOFR,
        SOFR_OVERNIGHT,
        FED_FUNDS,
        TREASURY_10Y,
        TREASURY_3Y,
        TREASURY_10Y3Y,
        STOCK_VIX,
        BOND_MOVE,
        UNRATE,
        U6RATE,
        ICSA,
        CCSA,
        CPI,
        CORE_CPI,
        PCE,
        CORE_PCE,
        GDP_GROWTH,
        REAL_GDP,
        US_DEBT,
        DEBT_GDP,
        WTI,
        BRENT,
        GASOLINE,
        DIESEL,
        NATGAS,
        JET_FUEL,
        US_EPU,
        GLOBAL_EPU,
        WORLD_UNCERTAINTY,
        GPR,
        PANDEMIC_UNCERTAINTY,
        DISEASE_EMV,
        WHO_COVID,
        UNHCR_REFUGEES,
        FED_ASSETS,
        FED_HOLDINGS,
        BANK_RESERVES,
        REVERSE_REPO,
        TGA_CASH,
        M2_MONEY,
    )
}


def series_by_id(series_id: str) -> SeriesConfig:
    try:
        return SERIES[series_id]
    except KeyError as exc:
        raise KeyError(f"Unknown series: {series_id}") from exc
