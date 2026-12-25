"""About content for HawkEconomy."""

from __future__ import annotations

from pathlib import Path

from fred_desk import __version__

APP_NAME = "HawkEconomy"
APP_TAGLINE = "US economic reports, calendar, summary, briefing, and history"

_PACKAGE_DIR = Path(__file__).resolve().parent
_HAWK_PATH = _PACKAGE_DIR / "hawk.txt"

FEATURES = [
    ("Summary", "1-10 scores for unemployment, inflation, growth, rates, liquidity, energy, uncertainty, and debt"),
    ("Daily Briefing", "One note that combines the summary, today's calendar, and the latest releases"),
    ("History", "Evening economy snapshots, plus CNN Fear & Greed sentiment history"),
    ("Reports", "FRED and related charts for rates, volatility, liquidity and QE, labor, inflation, GDP, debt, energy, and uncertainty"),
    ("Calendar", "Next 15 days of important US releases, with Expected, Previous, and linked charts"),
    ("Grok", "Ask follow-up questions when XAI_API_KEY or a Settings key is available"),
    ("Local cache", "Series, calendar, dated economy snapshots, and CNN Fear & Greed saved under .cache"),
]


def load_hawk_ascii() -> str:
    if _HAWK_PATH.is_file():
        return _HAWK_PATH.read_text(encoding="utf-8").rstrip("\n") + "\n"
    return "(hawk art missing — add hawk.txt next to the app)\n"


def about_markup() -> str:
    lines = [
        f"[b]{APP_NAME}[/b]  v{__version__}",
        APP_TAGLINE,
        "",
        (
            "HawkEconomy is a terminal desk for watching the US economy. "
            "It charts FRED and related public series, tracks the next major releases, "
            "and scores whether current conditions look favorable for US equities."
        ),
        "",
        "[b]What you can do[/b]",
        "",
    ]
    for title, detail in FEATURES:
        lines.append(f"[b]{title}[/b]  {detail}")
        lines.append("")
    lines.extend(
        [
            "Keys: r refresh  ·  a history  ·  s settings  ·  q quit",
            "MIT License  ·  Built with Textual",
        ]
    )
    return "\n".join(lines)
