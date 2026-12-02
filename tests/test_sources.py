from datetime import date

import pytest

from energy_tracker.errors import SourceError
from energy_tracker.sources import parse_eia, parse_fred, parse_yahoo

FRED = """observation_date,DCOILWTICO
2026-11-20,.
2026-11-21,78.50
2026-11-24,82.24
2026-11-24,82.25
"""

YAHOO = {
    "chart": {
        "result": [
            {
                "meta": {
                    "symbol": "CL=F",
                    "exchangeTimezoneName": "America/New_York",
                },
                "timestamp": [1796101200, 1796014800, 1795928400],
                "indicators": {
                    "quote": [
                        {
                            "close": [86.33000183105469, None, "not-a-price"],
                        }
                    ]
                },
            }
        ],
        "error": None,
    }
}

EIA = {
    "response": {
        "data": [
            {"period": "2026-11-24", "value": "82.24"},
            {"period": "2026-11-21", "value": None},
            {"period": "2026-11-20", "value": "78.5"},
        ]
    }
}


def test_parse_fred_skips_missing_and_keeps_last_duplicate():
    points = parse_fred(FRED)
    assert points == [
        (date(2026, 11, 21), 78.5),
        (date(2026, 11, 24), 82.25),
    ]


def test_parse_fred_rejects_empty_file():
    with pytest.raises(SourceError):
        parse_fred("observation_date,DCOILWTICO\n2026-11-20,.\n")


def test_parse_yahoo_uses_new_york_session_date_and_skips_nulls():
    points = parse_yahoo(YAHOO)
    assert points == [(date(2026, 12, 1), 86.33)]


def test_parse_yahoo_reports_chart_error():
    payload = {"chart": {"result": None, "error": {"description": "symbol missing"}}}
    with pytest.raises(SourceError, match="symbol missing"):
        parse_yahoo(payload)


def test_parse_eia_sorts_and_skips_nulls():
    points = parse_eia(EIA)
    assert points == [
        (date(2026, 11, 20), 78.5),
        (date(2026, 11, 24), 82.24),
    ]


def test_parse_eia_error_payload():
    with pytest.raises(SourceError):
        parse_eia({"error": "API_KEY_MISSING"})
