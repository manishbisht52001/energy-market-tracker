from datetime import date, timedelta
from pathlib import Path

from energy_tracker.dashboard import build
from energy_tracker.store import save_series


def _month(last: float, base: float, count: int = 10) -> list[tuple[date, float]]:
    start = date(2026, 11, 1)
    values = [base] * (count - 2) + [base, last]
    # Week looks back 5 sessions, so index -6 must be the base. With count=10,
    # index 4 is that base. Force it, and force yesterday, so the day change is known.
    values[4] = base
    values[-2] = base
    values[-1] = last
    return [(start + timedelta(days=offset), value) for offset, value in enumerate(values)]


def test_build_is_deterministic_and_writes_the_briefing(tmp_path):
    data = tmp_path / "data"
    docs = tmp_path / "docs"
    save_series(data, "brent", _month(102.1, 100), date(2024, 1, 1))
    save_series(data, "wti", _month(98, 100), date(2024, 1, 1))

    first = build(data, docs)
    market = (docs / "market.json").read_bytes()
    summary = (data / "summary.txt").read_text(encoding="utf-8")
    second = build(data, docs)

    assert first == second
    assert market == (docs / "market.json").read_bytes()
    assert first["headline"] == "Brent up 2.1% this week"
    assert "Brent is trading $4.10 above WTI." in str(first["summary"])
    assert summary.startswith("Brent up 2.1% this week\n")
    brent = next(item for item in first["series"] if item["id"] == "brent")
    assert len(brent["points"]) == 10
    assert brent["source_short"] == "Yahoo"
    assert first["spread"]["last"] == 4.1
    assert "Futures are front-month" in str(first["methodology"])


def test_dashboard_shell_hooks_market_json():
    html = Path("docs/index.html").read_text(encoding="utf-8")
    script = Path("docs/app.js").read_text(encoding="utf-8")
    for token in ('id="headline"', 'id="chart"', "app.js", "styles.css"):
        assert token in html
    assert "market.json" in script
    assert "function drawChart" in script
