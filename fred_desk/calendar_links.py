from __future__ import annotations

from fred_desk.reports import report_by_id

# Longer phrases first so "core pce" wins over "pce".
EVENT_REPORT_RULES: tuple[tuple[tuple[str, ...], str], ...] = (
    (("core pce", "core pce price"), "core-pce"),
    (("pce price", "pce prices", "pce price index"), "pce"),
    (("core cpi",), "core-cpi"),
    (("cpi", "consumer price"), "cpi"),
    (("unemployment rate",), "unrate"),
    (("continuing jobless", "continued claims", "continuing claims"), "ccsa"),
    (("initial jobless", "initial claims"), "icsa"),
    (("nonfarm", "non-farm", "payroll"), "unrate"),
    (("jolts",), "unrate"),
    (("gdp price",), "gdp-growth"),
    (("gdp", "gdpnow"), "gdp-growth"),
    (("crude oil inventor", "cushing crude", "api weekly crude"), "wti"),
    (("gasoline",), "gasoline"),
    (("natural gas",), "natgas"),
    (("federal funds", "fomc", "fed interest rate"), "fed-funds"),
    (("10-year", "10 year", "treasury yield"), "treasury-10y"),
    (("3-year", "3 year"), "treasury-10y3y"),
    (("bond auction", "tips auction"), "treasury-10y"),
    (("sofr",), "sofr-overnight"),
    (("vix",), "stock-vix"),
    (("move index", "bond volatility"), "bond-move"),
    (("h.4.1", "fed balance", "balance sheet"), "fed-assets"),
    (("reverse repo", "overnight rrp", "rrp"), "reverse-repo"),
    (("money supply", "m2"), "m2"),
)


def matching_report_id(event_title: str) -> str | None:
    title = event_title.lower()
    for phrases, report_id in EVENT_REPORT_RULES:
        if any(phrase in title for phrase in phrases):
            return report_id
    return None


def matching_report_label(event_title: str) -> str:
    report_id = matching_report_id(event_title)
    if report_id is None:
        return "—"
    return report_by_id(report_id).nav_label
