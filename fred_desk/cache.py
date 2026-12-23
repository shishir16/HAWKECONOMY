from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from fred_desk.paths import CACHE_DIR


@dataclass
class SeriesMeta:
    series_id: str
    title: str
    source_url: str
    fetched_at: str
    last_observation_date: str
    last_value: float
    source_updated: str | None
    next_update_date: str
    next_update_time: str
    next_update_at: str
    observation_count: int
    from_cache: bool = False
    stale: bool = False
    warning: str | None = None

    def to_json(self) -> dict[str, Any]:
        payload = asdict(self)
        payload.pop("from_cache", None)
        payload.pop("stale", None)
        payload.pop("warning", None)
        return payload

    @classmethod
    def from_json(cls, payload: dict[str, Any]) -> SeriesMeta:
        return cls(
            series_id=payload["series_id"],
            title=payload["title"],
            source_url=payload["source_url"],
            fetched_at=payload["fetched_at"],
            last_observation_date=payload["last_observation_date"],
            last_value=float(payload["last_value"]),
            source_updated=payload.get("source_updated"),
            next_update_date=payload["next_update_date"],
            next_update_time=payload["next_update_time"],
            next_update_at=payload["next_update_at"],
            observation_count=int(payload["observation_count"]),
        )


def series_dir(series_id: str) -> Path:
    path = CACHE_DIR / series_id
    path.mkdir(parents=True, exist_ok=True)
    return path


def observations_path(series_id: str) -> Path:
    return series_dir(series_id) / "observations.csv"


def meta_path(series_id: str) -> Path:
    return series_dir(series_id) / "meta.json"


def read_cached_csv(series_id: str) -> str | None:
    path = observations_path(series_id)
    if not path.exists():
        return None
    return path.read_text(encoding="utf-8")


def read_cached_meta(series_id: str) -> SeriesMeta | None:
    path = meta_path(series_id)
    if not path.exists():
        return None
    payload = json.loads(path.read_text(encoding="utf-8"))
    return SeriesMeta.from_json(payload)


def write_cache(series_id: str, csv_text: str, meta: SeriesMeta) -> None:
    observations_path(series_id).write_text(csv_text, encoding="utf-8")
    meta_path(series_id).write_text(
        json.dumps(meta.to_json(), indent=2) + "\n",
        encoding="utf-8",
    )


def cache_is_fresh(meta: SeriesMeta, now: datetime) -> bool:
    next_update = datetime.fromisoformat(meta.next_update_at)
    if next_update.tzinfo is None:
        next_update = next_update.replace(tzinfo=now.tzinfo)
    return now < next_update
