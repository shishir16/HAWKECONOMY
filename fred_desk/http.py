from __future__ import annotations

from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

USER_AGENT = (
    "Mozilla/5.0 (compatible; HawkEconomy/0.1; +https://fred.stlouisfed.org/)"
)


class FetchError(RuntimeError):
    """Raised when a FRED page or CSV cannot be downloaded."""


def fetch_bytes(
    url: str, timeout: float = 30.0, headers: dict[str, str] | None = None
) -> bytes:
    request_headers = {"User-Agent": USER_AGENT, "Accept": "*/*"}
    if headers:
        request_headers.update(headers)
    request = Request(url, headers=request_headers)
    try:
        with urlopen(request, timeout=timeout) as response:
            return response.read()
    except HTTPError as exc:
        raise FetchError(f"HTTP {exc.code} for {url}") from exc
    except URLError as exc:
        raise FetchError(f"Network error for {url}: {exc.reason}") from exc
    except TimeoutError as exc:
        raise FetchError(f"Timed out fetching {url}") from exc


def fetch_text(
    url: str, timeout: float = 30.0, headers: dict[str, str] | None = None
) -> str:
    return fetch_bytes(url, timeout=timeout, headers=headers).decode(
        "utf-8", errors="replace"
    )
