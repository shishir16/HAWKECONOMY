from __future__ import annotations

import httpx

from fred_desk.calendar import ssl_verify
from fred_desk.settings import Settings

GROK_URL = "https://api.x.ai/v1/chat/completions"


class GrokError(RuntimeError):
    """Raised when the Grok API cannot answer a question."""


def ask_grok(settings: Settings, question: str, context: str) -> str:
    api_key = settings.resolved_api_key()
    if not api_key:
        raise GrokError(
            "No Grok API key found. Set XAI_API_KEY or add a key in Settings."
        )
    prompt = question.strip()
    if not prompt:
        raise GrokError("Enter a question for Grok.")

    payload = {
        "model": settings.grok_model,
        "temperature": 0.2,
        "messages": [
            {
                "role": "system",
                "content": (
                    "You are a concise US equity-market analyst. Use the supplied "
                    "HawkEconomy readings. Score 10 as most favorable for US equities "
                    "and 1 as least favorable. Be direct. Do not invent official data."
                ),
            },
            {
                "role": "user",
                "content": f"{context}\n\nQuestion:\n{prompt}",
            },
        ],
    }
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    try:
        with httpx.Client(timeout=60.0, verify=ssl_verify()) as client:
            response = client.post(GROK_URL, headers=headers, json=payload)
            response.raise_for_status()
            data = response.json()
    except httpx.HTTPStatusError as exc:
        raise GrokError(f"Grok API HTTP {exc.response.status_code}") from exc
    except httpx.HTTPError as exc:
        raise GrokError(f"Grok API request failed: {exc}") from exc

    try:
        content = data["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as exc:
        raise GrokError("Grok API returned an unexpected response") from exc
    text = str(content or "").strip()
    if not text:
        raise GrokError("Grok returned an empty answer")
    return text
