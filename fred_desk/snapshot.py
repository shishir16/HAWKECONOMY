from __future__ import annotations

import json
import sys
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from fred_desk.fear_greed import capture_fear_greed, load_fear_greed_latest, rating_label
from fred_desk.fred import SeriesSnapshot, load_series
from fred_desk.inflation import yoy_observations
from fred_desk.labor import format_value
from fred_desk.paths import CACHE_DIR
from fred_desk.reports import REPORTS
from fred_desk.series import series_by_id
from fred_desk.summary import SUMMARY_SERIES, build_market_summary

CT = ZoneInfo("America/Chicago")
SNAPSHOT_DIR = CACHE_DIR / "snapshots"
INDEX_PATH = SNAPSHOT_DIR / "index.json"


@dataclass(frozen=True)
class SeriesPrint:
    series_id: str
    title: str
    date: str
    value: float
    display: str


@dataclass(frozen=True)
class FactorPrint:
    name: str
    score: int
    reading: str
    reason: str


@dataclass(frozen=True)
class SectorPrint:
    symbol: str
    sector: str
    score: int
    outlook: str
    reason: str


@dataclass(frozen=True)
class EconomySnapshot:
    date: str
    captured_at: str
    timezone: str
    overall: int
    factors: tuple[FactorPrint, ...]
    sectors: tuple[SectorPrint, ...]
    series: tuple[SeriesPrint, ...]
    missing: tuple[str, ...]
    notes: tuple[str, ...]

    def factor_map(self) -> dict[str, FactorPrint]:
        return {factor.name: factor for factor in self.factors}

    def to_json(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_json(cls, payload: dict[str, Any]) -> EconomySnapshot:
        return cls(
            date=payload["date"],
            captured_at=payload["captured_at"],
            timezone=payload.get("timezone", "America/Chicago"),
            overall=int(payload["overall"]),
            factors=tuple(FactorPrint(**item) for item in payload.get("factors", [])),
            sectors=tuple(SectorPrint(**item) for item in payload.get("sectors", [])),
            series=tuple(SeriesPrint(**item) for item in payload.get("series", [])),
            missing=tuple(payload.get("missing", [])),
            notes=tuple(payload.get("notes", [])),
        )


def now_ct() -> datetime:
    return datetime.now(CT)


def snapshot_path(day: str) -> Path:
    return SNAPSHOT_DIR / f"{day}.json"


def report_series_ids() -> tuple[str, ...]:
    ids: list[str] = []
    seen: set[str] = set()
    for report in REPORTS:
        if report.available and report.series_id and report.series_id not in seen:
            seen.add(report.series_id)
            ids.append(report.series_id)
    for series_id in SUMMARY_SERIES:
        if series_id not in seen:
            seen.add(series_id)
            ids.append(series_id)
    return tuple(ids)


def _series_print(series_id: str, snapshot: SeriesSnapshot) -> SeriesPrint:
    config = series_by_id(series_id)
    observations = snapshot.observations
    display_obs = yoy_observations(observations) if config.transform == "yoy" else observations
    latest = display_obs[-1] if display_obs else observations[-1]
    display = format_value(config, latest.value)
    if config.transform == "yoy":
        display = f"{display} YoY"
    return SeriesPrint(
        series_id=series_id,
        title=config.title,
        date=latest.date.isoformat(),
        value=latest.value,
        display=display,
    )


def _write_index(snapshots: list[EconomySnapshot]) -> None:
    payload = [
        {
            "date": item.date,
            "captured_at": item.captured_at,
            "overall": item.overall,
            "path": snapshot_path(item.date).name,
        }
        for item in snapshots
    ]
    INDEX_PATH.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def save_snapshot(snapshot: EconomySnapshot) -> Path:
    SNAPSHOT_DIR.mkdir(parents=True, exist_ok=True)
    path = snapshot_path(snapshot.date)
    path.write_text(json.dumps(snapshot.to_json(), indent=2) + "\n", encoding="utf-8")
    _write_index(load_snapshots())
    return path


def load_snapshot(day: str) -> EconomySnapshot | None:
    path = snapshot_path(day)
    if not path.exists():
        return None
    return EconomySnapshot.from_json(json.loads(path.read_text(encoding="utf-8")))


def load_snapshots() -> list[EconomySnapshot]:
    if not SNAPSHOT_DIR.exists():
        return []
    snapshots: list[EconomySnapshot] = []
    for path in sorted(SNAPSHOT_DIR.glob("????-??-??.json")):
        try:
            snapshots.append(
                EconomySnapshot.from_json(json.loads(path.read_text(encoding="utf-8")))
            )
        except (OSError, KeyError, TypeError, ValueError, json.JSONDecodeError):
            continue
    snapshots.sort(key=lambda item: item.date)
    return snapshots


def capture_snapshot(force_refresh: bool = True) -> EconomySnapshot:
    captured = now_ct()
    loaded: dict[str, SeriesSnapshot] = {}
    missing: list[str] = []
    for series_id in report_series_ids():
        try:
            loaded[series_id] = load_series(series_id, force_refresh=force_refresh)
        except Exception as exc:  # noqa: BLE001
            missing.append(f"{series_id}: {exc}")

    summary_data = {
        series_id: loaded[series_id]
        for series_id in SUMMARY_SERIES
        if series_id in loaded
    }
    if not summary_data:
        raise RuntimeError(
            "Could not capture an economy snapshot: no summary series loaded. "
            + "; ".join(missing)
        )

    summary = build_market_summary(summary_data)
    series_prints = tuple(
        _series_print(series_id, loaded[series_id])
        for series_id in report_series_ids()
        if series_id in loaded
    )
    snapshot = EconomySnapshot(
        date=captured.date().isoformat(),
        captured_at=captured.isoformat(timespec="seconds"),
        timezone="America/Chicago",
        overall=summary.overall,
        factors=tuple(
            FactorPrint(item.name, item.score, item.reading, item.reason)
            for item in summary.factors
        ),
        sectors=tuple(
            SectorPrint(item.symbol, item.sector, item.score, item.outlook, item.reason)
            for item in summary.sectors
        ),
        series=series_prints,
        missing=tuple(missing),
        notes=tuple(summary.notes),
    )
    save_snapshot(snapshot)
    try:
        capture_fear_greed()
    except Exception as exc:  # noqa: BLE001
        snapshot = EconomySnapshot(
            date=snapshot.date,
            captured_at=snapshot.captured_at,
            timezone=snapshot.timezone,
            overall=snapshot.overall,
            factors=snapshot.factors,
            sectors=snapshot.sectors,
            series=snapshot.series,
            missing=snapshot.missing + (f"FEAR_GREED: {exc}",),
            notes=snapshot.notes,
        )
        save_snapshot(snapshot)
    return snapshot


def overall_change(history: list[EconomySnapshot]) -> int | None:
    if len(history) < 2:
        return None
    return history[-1].overall - history[-2].overall


def factor_changes(history: list[EconomySnapshot]) -> list[tuple[str, int, int, int]]:
    if len(history) < 2:
        latest = history[-1] if history else None
        if latest is None:
            return []
        return [(factor.name, factor.score, factor.score, 0) for factor in latest.factors]
    previous = history[-2].factor_map()
    rows: list[tuple[str, int, int, int]] = []
    for factor in history[-1].factors:
        prior = previous.get(factor.name)
        prior_score = prior.score if prior is not None else factor.score
        rows.append((factor.name, prior_score, factor.score, factor.score - prior_score))
    return rows


def trend_label(change: int | None) -> str:
    if change is None:
        return "Need another snapshot"
    if change >= 1:
        return "Improving"
    if change <= -1:
        return "Getting worse"
    return "Little changed"


def dashboard_briefing(history: list[EconomySnapshot]) -> str:
    if not history:
        return (
            "[b]Historical Economic Dashboard[/b]  No evening snapshots are cached yet. "
            "Press r to capture today, or run ./snapshot.sh from cron at 5:00 PM CT."
        )
    latest = history[-1]
    change = overall_change(history)
    trend = trend_label(change)
    if change is None:
        path = (
            f"This is the first cached snapshot, taken {latest.date}. "
            "The next evening snapshot will show whether conditions improved or worsened."
        )
    elif change > 0:
        path = (
            f"The overall score rose from {history[-2].overall}/10 on {history[-2].date} "
            f"to {latest.overall}/10 on {latest.date}."
        )
    elif change < 0:
        path = (
            f"The overall score fell from {history[-2].overall}/10 on {history[-2].date} "
            f"to {latest.overall}/10 on {latest.date}."
        )
    else:
        path = (
            f"The overall score is unchanged at {latest.overall}/10 versus {history[-2].date}."
        )
    movers = []
    if change is not None:
        ranked = sorted(factor_changes(history), key=lambda item: item[3], reverse=True)
        improved = [f"{name} {delta:+d}" for name, _, _, delta in ranked if delta > 0][:3]
        worsened = [f"{name} {delta:+d}" for name, _, _, delta in ranked if delta < 0][:3]
        if improved:
            movers.append("Improved: " + ", ".join(improved) + ".")
        if worsened:
            movers.append("Weaker: " + ", ".join(worsened) + ".")
    return "\n".join(
        [
            (
                "[b]What this dashboard is[/b]  Evening snapshots of the HawkEconomy "
                "scorecard, stored under .cache/snapshots."
            ),
            f"[b]Latest[/b]  {latest.date}: overall {latest.overall}/10. Trend: {trend}.",
            f"[b]Path[/b]  {path}",
            f"[b]Factors[/b]  {' '.join(movers) if movers else 'Factor changes appear after a second snapshot.'}",
            (
                "[b]How to use it[/b]  Higher bars mean a more favorable equity backdrop. "
                "Cron can refresh this cache every evening at 5:00 PM CT with ./snapshot.sh."
            ),
        ]
    )


def run_snapshot() -> int:
    snapshot = None
    economy_failed = False
    try:
        snapshot = capture_snapshot(force_refresh=True)
    except Exception as exc:  # noqa: BLE001
        economy_failed = True
        print(f"Economy snapshot failed: {exc}", file=sys.stderr)

    if snapshot is not None:
        path = snapshot_path(snapshot.date)
        print(
            f"Saved {snapshot.date} snapshot  overall {snapshot.overall}/10  "
            f"{len(snapshot.series)} series  -> {path}"
        )
        if snapshot.missing:
            print("Missing series: " + "; ".join(snapshot.missing), file=sys.stderr)

    fear_greed = None
    try:
        fear_greed = load_fear_greed_latest()
        today = snapshot.date if snapshot is not None else None
        if fear_greed is None or today is None or fear_greed.date != today:
            fear_greed = capture_fear_greed()
    except Exception as exc:  # noqa: BLE001
        print(f"CNN Fear and Greed capture failed: {exc}", file=sys.stderr)
        return 1

    print(
        f"Saved CNN Fear & Greed  {fear_greed.score:.1f} "
        f"{rating_label(fear_greed.rating)}  -> {fear_greed.date}"
    )
    return 1 if economy_failed else 0


if __name__ == "__main__":
    raise SystemExit(run_snapshot())
