"""Small HTTP client with retries. Standard library only."""

import json
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from typing import Any

from energy_tracker.errors import SourceError

USER_AGENT = (
    "energy-market-tracker/1.0 (+https://github.com/manishbisht52001/energy-market-tracker)"
)
HEADERS = {
    "User-Agent": USER_AGENT,
    "Accept": "application/json,text/csv,*/*;q=0.8",
}
RETRY_STATUS = {429, 500, 502, 503, 504}

Opener = Callable[[str, float], bytes]
Sleeper = Callable[[float], None]


def redact(url: str) -> str:
    """Remove an EIA-style api_key query value before it can land in a log."""
    key = "api_key="
    start = url.find(key)
    if start < 0:
        return url
    value_start = start + len(key)
    value_end = url.find("&", value_start)
    if value_end < 0:
        value_end = len(url)
    return url[:value_start] + "REDACTED" + url[value_end:]


def _default_opener(url: str, timeout: float) -> bytes:
    request = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read()


class HttpClient:
    """GET helper. Retries timeouts and transient HTTP statuses."""

    def __init__(
        self,
        *,
        opener: Opener | None = None,
        sleep: Sleeper = time.sleep,
        attempts: int = 3,
        timeout: float = 40,
    ) -> None:
        self.opener = opener or _default_opener
        self.sleep = sleep
        self.attempts = attempts
        self.timeout = timeout

    def get_bytes(self, url: str) -> bytes:
        last_error: Exception | None = None
        for attempt in range(self.attempts):
            try:
                return self.opener(url, self.timeout)
            except urllib.error.HTTPError as exc:
                last_error = exc
                if exc.code not in RETRY_STATUS or attempt + 1 == self.attempts:
                    raise SourceError(f"HTTP {exc.code} from {redact(url)}") from exc
            except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
                last_error = exc
                if attempt + 1 == self.attempts:
                    reason = getattr(exc, "reason", exc)
                    raise SourceError(f"request failed for {redact(url)}: {reason}") from exc
            self.sleep(1.2 * (attempt + 1))
        raise SourceError(f"request failed for {redact(url)}") from last_error

    def get_text(self, url: str) -> str:
        return self.get_bytes(url).decode("utf-8-sig")

    def get_json(self, url: str) -> Any:
        try:
            return json.loads(self.get_text(url))
        except json.JSONDecodeError as exc:
            raise SourceError(f"response was not JSON from {redact(url)}") from exc
