import io
import urllib.error
from email.message import Message

import pytest

from energy_tracker.errors import SourceError
from energy_tracker.http import HttpClient, redact


def test_redact_strips_api_key():
    url = "https://api.eia.gov/v2/petroleum/pri/spt/?api_key=SECRET&frequency=daily"
    cleaned = redact(url)
    assert "SECRET" not in cleaned
    assert "api_key=REDACTED" in cleaned
    assert redact("https://example.com/plain") == "https://example.com/plain"


def test_retries_transient_failures_then_succeeds():
    calls = {"n": 0}

    def flaky(url: str, timeout: float) -> bytes:
        calls["n"] += 1
        if calls["n"] < 3:
            raise TimeoutError("slow")
        return b"ok"

    client = HttpClient(opener=flaky, sleep=lambda _delay: None, attempts=3)
    assert client.get_text("https://example.com/data") == "ok"
    assert calls["n"] == 3


def test_does_not_retry_not_found():
    calls = {"n": 0}

    def missing(url: str, timeout: float) -> bytes:
        calls["n"] += 1
        raise urllib.error.HTTPError(url, 404, "missing", Message(), io.BytesIO(b""))

    client = HttpClient(opener=missing, sleep=lambda _delay: None, attempts=3)
    with pytest.raises(SourceError, match="HTTP 404"):
        client.get_text("https://example.com/missing")
    assert calls["n"] == 1


def test_invalid_json_raises_source_error():
    client = HttpClient(opener=lambda url, timeout: b"not-json", sleep=lambda _delay: None)
    with pytest.raises(SourceError, match="not JSON"):
        client.get_json("https://example.com/chart")
