from __future__ import annotations

import csv
import io
import json
from collections import defaultdict
from datetime import date, datetime, timedelta
from io import BytesIO

from fred_desk.http import FetchError, fetch_bytes, fetch_text
from fred_desk.series import SeriesConfig

WHO_TIMEOUT = 60.0
GPR_TIMEOUT = 60.0
UNHCR_TIMEOUT = 45.0


def observations_to_csv(rows: list[tuple[date, float]]) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(["DATE", "VALUE"])
    for day, value in rows:
        writer.writerow([day.isoformat(), f"{value:.10g}"])
    return buffer.getvalue()


def _as_float(value: object) -> float:
    if value in (None, "", "-", "."):
        return 0.0
    return float(value)


def fetch_gpr_csv() -> tuple[str, str | None]:
    try:
        import pandas as pd
    except ImportError as exc:
        raise FetchError("pandas is required to read the geopolitical risk file") from exc

    raw = fetch_bytes(
        "https://www.matteoiacoviello.com/gpr_files/data_gpr_daily_recent.dta",
        timeout=GPR_TIMEOUT,
    )
    try:
        frame = pd.read_stata(BytesIO(raw))
    except Exception as exc:
        raise FetchError(f"Could not parse the geopolitical risk file: {exc}") from exc

    if "GPRD" not in frame.columns:
        raise FetchError("Geopolitical risk file did not contain the GPRD column")

    rows: list[tuple[date, float]] = []
    for _, item in frame.iterrows():
        raw_date = item.get("date")
        raw_value = item.get("GPRD")
        if pd.isna(raw_date) or pd.isna(raw_value):
            continue
        if isinstance(raw_date, datetime):
            day = raw_date.date()
        elif isinstance(raw_date, date):
            day = raw_date
        else:
            day = date.fromisoformat(str(raw_date)[:10])
        rows.append((day, float(raw_value)))
    if not rows:
        raise FetchError("Geopolitical risk file contained no usable observations")
    rows.sort(key=lambda item: item[0])
    latest = rows[-1][0].isoformat()
    return observations_to_csv(rows), f"GPR daily file through {latest}"


def fetch_who_covid_csv() -> tuple[str, str | None]:
    text = fetch_text(
        "https://srhdpeuwpubsa.blob.core.windows.net/whdh/COVID/WHO-COVID-19-global-data.csv",
        timeout=WHO_TIMEOUT,
    )
    totals: dict[str, float] = defaultdict(float)
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames or "Date_reported" not in reader.fieldnames:
        raise FetchError("WHO COVID CSV did not contain the expected columns")
    for row in reader:
        day = (row.get("Date_reported") or "").strip()
        cases = (row.get("New_cases") or "").strip()
        if not day or not cases:
            continue
        totals[day] += float(cases)
    if not totals:
        raise FetchError("WHO COVID CSV contained no usable case counts")
    rows = [(date.fromisoformat(day), totals[day]) for day in sorted(totals)]
    latest = rows[-1][0].isoformat()
    return observations_to_csv(rows), f"WHO weekly file through {latest}"


def fetch_unhcr_refugees_csv() -> tuple[str, str | None]:
    totals: dict[int, float] = defaultdict(float)
    page = 1
    max_pages = 1
    while page <= max_pages:
        url = (
            "https://api.unhcr.org/population/v1/population/"
            f"?limit=1000&yearFrom=1990&yearTo=2100&coa_all=true&page={page}"
        )
        try:
            payload = json.loads(fetch_text(url, timeout=UNHCR_TIMEOUT))
        except json.JSONDecodeError as exc:
            raise FetchError("UNHCR population API returned invalid JSON") from exc
        max_pages = int(payload.get("maxPages") or 1)
        for item in payload.get("items") or []:
            year = int(item["year"])
            totals[year] += _as_float(item.get("refugees"))
        page += 1
    if not totals:
        raise FetchError("UNHCR population API contained no refugee totals")
    rows = [(date(year, 1, 1), totals[year]) for year in sorted(totals)]
    latest = rows[-1][0].year
    return observations_to_csv(rows), f"UNHCR population API through {latest}"


def fetch_move_csv() -> tuple[str, str | None]:
    from zoneinfo import ZoneInfo

    end = int(datetime.now(tz=ZoneInfo("America/New_York")).timestamp()) + 86400
    url = (
        "https://query1.finance.yahoo.com/v8/finance/chart/%5EMOVE"
        f"?interval=1d&period1=1037111400&period2={end}"
    )
    try:
        payload = json.loads(fetch_text(url, timeout=45.0))
    except json.JSONDecodeError as exc:
        raise FetchError("Yahoo MOVE chart API returned invalid JSON") from exc

    result = ((payload.get("chart") or {}).get("result") or [None])[0]
    if not result:
        raise FetchError("Yahoo MOVE chart API returned no result")
    timestamps = result.get("timestamp") or []
    closes = (((result.get("indicators") or {}).get("quote") or [{}])[0]).get("close") or []
    ny = ZoneInfo("America/New_York")
    rows: list[tuple[date, float]] = []
    for stamp, close in zip(timestamps, closes):
        if close is None:
            continue
        rows.append((datetime.fromtimestamp(stamp, ny).date(), float(close)))
    if not rows:
        raise FetchError("Yahoo MOVE chart API contained no usable observations")
    rows.sort(key=lambda item: item[0])
    latest = rows[-1][0].isoformat()
    return observations_to_csv(rows), f"Yahoo Finance MOVE through {latest}"


def fetch_external_csv(config: SeriesConfig) -> tuple[str, str | None]:
    if config.source == "gpr":
        return fetch_gpr_csv()
    if config.source == "who":
        return fetch_who_covid_csv()
    if config.source == "unhcr":
        return fetch_unhcr_refugees_csv()
    if config.source == "move":
        return fetch_move_csv()
    raise FetchError(f"Unsupported source {config.source} for {config.series_id}")


def next_monday(start: date) -> date:
    candidate = start
    while candidate.weekday() != 0:
        candidate += timedelta(days=1)
    return candidate
