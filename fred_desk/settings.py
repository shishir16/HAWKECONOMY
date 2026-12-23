from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path

from fred_desk.paths import CACHE_DIR

SETTINGS_PATH = CACHE_DIR / "settings.json"
DEFAULT_GROK_MODEL = "grok-4.7"


@dataclass
class Settings:
    grok_api_key: str = ""
    grok_model: str = DEFAULT_GROK_MODEL

    def resolved_api_key(self) -> str:
        return (self.grok_api_key or os.getenv("XAI_API_KEY") or "").strip()

    def key_source(self) -> str:
        if self.grok_api_key.strip():
            return "settings"
        if (os.getenv("XAI_API_KEY") or "").strip():
            return "XAI_API_KEY"
        return "none"


def load_settings(path: Path | None = None) -> Settings:
    settings_path = path or SETTINGS_PATH
    if not settings_path.exists():
        return Settings()
    try:
        payload = json.loads(settings_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return Settings()
    model = str(payload.get("grok_model") or DEFAULT_GROK_MODEL).strip() or DEFAULT_GROK_MODEL
    return Settings(
        grok_api_key=str(payload.get("grok_api_key") or "").strip(),
        grok_model=model,
    )


def save_settings(settings: Settings, path: Path | None = None) -> None:
    settings_path = path or SETTINGS_PATH
    settings_path.parent.mkdir(parents=True, exist_ok=True)
    settings_path.write_text(
        json.dumps(asdict(settings), indent=2) + "\n",
        encoding="utf-8",
    )
