import json
from datetime import UTC, date, datetime, timedelta

from energy_tracker.catalog import by_id
from energy_tracker.errors import SourceError
from energy_tracker.service import run_fetch, run_update

TODAY = date(2026, 12, 1)


def _stamp(day: date) -> int:
    moment = datetime(day.year, day.month, day.day, 17, 0, tzinfo=UTC)
    return int(moment.timestamp())


def _yahoo(symbol: str, rows: list[tuple[date, float]]) -> dict:
    return {
        "chart": {
            "result": [
                {
                    "meta": {"symbol": symbol, "exchangeTimezoneName": "America/New_York"},
                    "timestamp": [_stamp(day) for day, _value in rows],
                    "indicators": {"quote": [{"close": [value for _day, value in rows]}]},
                }
            ],
            "error": None,
        }
    }


def _fred(series_id: str, rows: list[tuple[date, float | None]]) -> str:
    lines = [f"observation_date,{series_id}"]
    for day, value in rows:
        rendered = "." if value is None else value
        lines.append(f"{day.isoformat()},{rendered}")
    return "\n".join(lines) + "\n"


def _rows() -> list[tuple[date, float]]:
    start = date(2026, 11, 20)
    return [(start + timedelta(days=offset), 80 + offset) for offset in range(8)]


class ScriptedHTTP:
    def __init__(self, *, fail_wti: bool = False, fail_all: bool = False) -> None:
        self.fail_wti = fail_wti
        self.fail_all = fail_all
        self.calls: list[str] = []

    def get_json(self, url: str) -> dict:
        self.calls.append(url)
        if self.fail_all:
            raise SourceError("down")
        if "api.eia.gov" in url:
            raise SourceError("HTTP 403 from EIA")
        if "BZ%3DF" in url and "query1." in url:
            raise SourceError("query1 down")
        if "BZ%3DF" in url and "query2." in url:
            return _yahoo("BZ=F", _rows() + [(date(2020, 1, 1), 20)])
        if "CL%3DF" in url:
            if self.fail_wti:
                raise SourceError("wti down")
            return _yahoo("CL=F", _rows())
        raise SourceError(f"unexpected json {url}")

    def get_text(self, url: str) -> str:
        self.calls.append(url)
        if self.fail_all:
            raise SourceError("down")
        if "DCOILWTICO" in url:
            rows: list[tuple[date, float | None]] = [(date(2026, 11, 20), None)]
            rows.extend(_rows())
            return _fred("DCOILWTICO", rows)
        raise SourceError(f"unexpected text {url}")


def test_fetch_falls_back_and_trims_the_window(tmp_path):
    http = ScriptedHTTP()
    code = run_fetch(
        data_dir=tmp_path,
        series=[by_id()["brent"], by_id()["wti_spot"]],
        http=http,
        years=2,
        today=TODAY,
        eia_api_key="secret",
        pause=0,
    )
    assert code == 0
    assert any("query2.finance.yahoo.com" in url for url in http.calls)
    assert any("RWTC" in url for url in http.calls)
    assert any("DCOILWTICO" in url for url in http.calls)
    brent = (tmp_path / "series" / "brent.csv").read_text(encoding="utf-8")
    assert "2020-01-01" not in brent
    assert "2026-11-27" in brent
    sources = json.loads((tmp_path / "sources.json").read_text(encoding="utf-8"))
    assert sources["brent"] == {"kind": "yahoo", "symbol": "BZ=F"}
    assert sources["wti_spot"] == {"kind": "fred", "symbol": "DCOILWTICO"}


def test_total_failure_does_not_publish(tmp_path):
    code = run_update(
        data_dir=tmp_path / "data",
        docs_dir=tmp_path / "docs",
        series=[by_id()["brent"]],
        http=ScriptedHTTP(fail_all=True),
        today=TODAY,
        pause=0,
    )
    assert code == 1
    assert not (tmp_path / "docs" / "market.json").exists()
    assert not list((tmp_path / "data").glob("series/*.csv"))


def test_partial_failure_still_publishes(tmp_path):
    code = run_update(
        data_dir=tmp_path / "data",
        docs_dir=tmp_path / "docs",
        series=[by_id()["brent"], by_id()["wti"]],
        http=ScriptedHTTP(fail_wti=True),
        today=TODAY,
        pause=0,
    )
    assert code == 0
    payload = json.loads((tmp_path / "docs" / "market.json").read_text(encoding="utf-8"))
    brent = next(item for item in payload["series"] if item["id"] == "brent")
    wti = next(item for item in payload["series"] if item["id"] == "wti")
    assert brent["last"] is not None
    assert wti["last"] is None
    assert (tmp_path / "data" / "summary.txt").exists()
