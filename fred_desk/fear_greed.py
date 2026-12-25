from __future__ import annotations

import json
import sys
from dataclasses import asdict, dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from fred_desk.http import FetchError, fetch_text
from fred_desk.paths import CACHE_DIR

CT = ZoneInfo("America/Chicago")
NY = ZoneInfo("America/New_York")
FEAR_GREED_DIR = CACHE_DIR / "fear_greed"
LATEST_PATH = FEAR_GREED_DIR / "latest.json"
START_DATE = "2021-02-01"
GRAPH_URL = f"https://production.dataviz.cnn.io/index/fearandgreed/graphdata/{START_DATE}"
CNN_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json, text/plain, */*",
    "Origin": "https://www.cnn.com",
    "Referer": "https://www.cnn.com/markets/fear-and-greed",
}

COMPONENT_KEYS = (
    ("market_momentum_sp500", "Market momentum"),
    ("stock_price_strength", "Price strength"),
    ("stock_price_breadth", "Price breadth"),
    ("put_call_options", "Put/call options"),
    ("market_volatility_vix", "Market volatility"),
    ("junk_bond_demand", "Junk bond demand"),
    ("safe_haven_demand", "Safe haven demand"),
)


@dataclass(frozen=True)
class FearGreedPoint:
    date: str
    score: float
    rating: str


@dataclass(frozen=True)
class FearGreedComponent:
    key: str
    name: str
    score: float
    rating: str


@dataclass(frozen=True)
class FearGreedSnapshot:
    date: str
    captured_at: str
    score: float
    rating: str
    previous_close: float
    previous_1_week: float
    previous_1_month: float
    previous_1_year: float
    source_timestamp: str
    history: tuple[FearGreedPoint, ...]
    components: tuple[FearGreedComponent, ...]

    def to_json(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_json(cls, payload: dict[str, Any]) -> FearGreedSnapshot:
        return cls(
            date=payload["date"],
            captured_at=payload["captured_at"],
            score=float(payload["score"]),
            rating=str(payload["rating"]),
            previous_close=float(payload["previous_close"]),
            previous_1_week=float(payload["previous_1_week"]),
            previous_1_month=float(payload["previous_1_month"]),
            previous_1_year=float(payload["previous_1_year"]),
            source_timestamp=str(payload.get("source_timestamp") or ""),
            history=tuple(FearGreedPoint(**item) for item in payload.get("history", [])),
            components=tuple(
                FearGreedComponent(**item) for item in payload.get("components", [])
            ),
        )


def now_ct() -> datetime:
    return datetime.now(CT)


def snapshot_path(day: str) -> Path:
    return FEAR_GREED_DIR / f"{day}.json"


def rating_label(rating: str) -> str:
    return rating.replace("_", " ").strip().title() or "Unknown"


def _point_date(stamp_ms: float) -> str:
    return datetime.fromtimestamp(stamp_ms / 1000.0, tz=NY).date().isoformat()


def fetch_fear_greed_payload() -> dict[str, Any]:
    try:
        payload = json.loads(fetch_text(GRAPH_URL, timeout=45.0, headers=CNN_HEADERS))
    except json.JSONDecodeError as exc:
        raise FetchError("CNN Fear and Greed API returned invalid JSON") from exc
    if not isinstance(payload, dict) or "fear_and_greed" not in payload:
        raise FetchError("CNN Fear and Greed API returned an unexpected payload")
    return payload


def parse_fear_greed(
    payload: dict[str, Any], captured: datetime | None = None
) -> FearGreedSnapshot:
    captured = captured or now_ct()
    current = payload["fear_and_greed"]
    history_rows = ((payload.get("fear_and_greed_historical") or {}).get("data")) or []
    history: list[FearGreedPoint] = []
    for item in history_rows:
        try:
            history.append(
                FearGreedPoint(
                    date=_point_date(float(item["x"])),
                    score=float(item["y"]),
                    rating=str(item.get("rating") or ""),
                )
            )
        except (KeyError, TypeError, ValueError):
            continue
    history.sort(key=lambda item: item.date)
    if not history:
        raise FetchError("CNN Fear and Greed API contained no historical observations")

    components: list[FearGreedComponent] = []
    for key, name in COMPONENT_KEYS:
        item = payload.get(key) or {}
        if "score" not in item:
            continue
        components.append(
            FearGreedComponent(
                key=key,
                name=name,
                score=float(item["score"]),
                rating=str(item.get("rating") or ""),
            )
        )

    source_timestamp = str(current.get("timestamp") or "")
    score_date = history[-1].date
    if source_timestamp:
        try:
            score_date = datetime.fromisoformat(source_timestamp).astimezone(NY).date().isoformat()
        except ValueError:
            score_date = history[-1].date

    return FearGreedSnapshot(
        date=captured.date().isoformat(),
        captured_at=captured.isoformat(timespec="seconds"),
        score=float(current["score"]),
        rating=str(current.get("rating") or history[-1].rating),
        previous_close=float(current.get("previous_close") or history[-1].score),
        previous_1_week=float(current.get("previous_1_week") or current["score"]),
        previous_1_month=float(current.get("previous_1_month") or current["score"]),
        previous_1_year=float(current.get("previous_1_year") or current["score"]),
        source_timestamp=source_timestamp or score_date,
        history=tuple(history),
        components=tuple(components),
    )


def save_fear_greed(snapshot: FearGreedSnapshot) -> Path:
    FEAR_GREED_DIR.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(snapshot.to_json(), indent=2) + "\n"
    LATEST_PATH.write_text(payload, encoding="utf-8")
    path = snapshot_path(snapshot.date)
    path.write_text(payload, encoding="utf-8")
    return path


def load_fear_greed_latest() -> FearGreedSnapshot | None:
    if not LATEST_PATH.exists():
        return None
    try:
        return FearGreedSnapshot.from_json(json.loads(LATEST_PATH.read_text(encoding="utf-8")))
    except (OSError, KeyError, TypeError, ValueError, json.JSONDecodeError):
        return None


def load_fear_greed_snapshots() -> list[FearGreedSnapshot]:
    if not FEAR_GREED_DIR.exists():
        return []
    snapshots: list[FearGreedSnapshot] = []
    for path in sorted(FEAR_GREED_DIR.glob("????-??-??.json")):
        try:
            snapshots.append(
                FearGreedSnapshot.from_json(json.loads(path.read_text(encoding="utf-8")))
            )
        except (OSError, KeyError, TypeError, ValueError, json.JSONDecodeError):
            continue
    snapshots.sort(key=lambda item: item.date)
    return snapshots


def capture_fear_greed() -> FearGreedSnapshot:
    snapshot = parse_fear_greed(fetch_fear_greed_payload())
    save_fear_greed(snapshot)
    return snapshot


def load_or_capture_fear_greed(force: bool = False) -> FearGreedSnapshot:
    if not force:
        cached = load_fear_greed_latest()
        if cached is not None:
            return cached
    return capture_fear_greed()


def window_fear_greed_history(
    history: tuple[FearGreedPoint, ...], years: int | None
) -> tuple[FearGreedPoint, ...]:
    if years is None or not history:
        return history
    cutoff = (date.fromisoformat(history[-1].date) - timedelta(days=365 * years)).isoformat()
    windowed = tuple(item for item in history if item.date >= cutoff)
    return windowed or history


def fear_greed_briefing(snapshot: FearGreedSnapshot | None) -> str:
    if snapshot is None:
        return (
            "[b]CNN Fear & Greed[/b]  No cached reading yet. "
            "Press r to capture the index, or run ./snapshot.sh from cron at 5:00 PM CT."
        )
    week_change = snapshot.score - snapshot.previous_1_week
    month_change = snapshot.score - snapshot.previous_1_month
    if snapshot.score >= 75:
        mood = "Extreme greed can mean the market is stretched and vulnerable to a pullback."
    elif snapshot.score >= 55:
        mood = "Greed is elevated, so risk appetite is firm."
    elif snapshot.score > 45:
        mood = "The index is near neutral."
    elif snapshot.score > 25:
        mood = "Fear is elevated, which can mark a more cautious tape."
    else:
        mood = "Extreme fear can appear near washed-out markets, but it is not a timing signal by itself."
    return "\n".join(
        [
            (
                "[b]What this is[/b]  CNN's Fear & Greed Index, a 0-100 gauge of "
                "stock-market sentiment. 0 is extreme fear and 100 is extreme greed."
            ),
            (
                f"[b]Latest[/b]  {snapshot.score:.1f} ({rating_label(snapshot.rating)})  |  "
                f"prior close {snapshot.previous_close:.1f}  |  "
                f"week {week_change:+.1f}  |  month {month_change:+.1f}"
            ),
            f"[b]Read[/b]  {mood}",
            (
                "[b]How to use it[/b]  Evening snapshots store the day's CNN reading under "
                ".cache/fear_greed. Cron captures it with the economy snapshot at 5:00 PM CT."
            ),
        ]
    )


def run_fear_greed() -> int:
    try:
        snapshot = capture_fear_greed()
    except Exception as exc:  # noqa: BLE001
        print(f"CNN Fear and Greed capture failed: {exc}", file=sys.stderr)
        return 1
    print(
        f"Saved CNN Fear & Greed  {snapshot.score:.1f} {rating_label(snapshot.rating)}  "
        f"{snapshot.date}  -> {snapshot_path(snapshot.date)}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(run_fear_greed())
