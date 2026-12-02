from datetime import date, timedelta

from energy_tracker.catalog import Series, YahooSource, by_id
from energy_tracker.metrics import performance_for
from energy_tracker.summary import Reading, briefing


def _reading(series_id: str, values: list[float]) -> Reading:
    series = by_id()[series_id]
    start = date(2026, 1, 1)
    points = [(start + timedelta(days=offset), value) for offset, value in enumerate(values)]
    return Reading(series=series, performance=performance_for(series, points))


def test_headline_brent_up_down_and_flat():
    up, _ = briefing({"brent": _reading("brent", [100, 100, 100, 100, 101, 102.1])}, None)
    down, _ = briefing({"brent": _reading("brent", [100, 100, 100, 100, 100, 97.9])}, None)
    flat, _ = briefing({"brent": _reading("brent", [100, 100, 100, 100, 100, 100.04])}, None)
    assert up == "Brent up 2.1% this week"
    assert down == "Brent down 2.1% this week"
    assert flat == "Brent flat this week"


def test_briefing_mentions_levels_spread_and_skips_quiet_products():
    readings = {
        "brent": _reading("brent", [100, 100, 100, 100, 101, 102.1]),
        "wti": _reading("wti", [100, 100, 100, 100, 100, 98]),
        "hh": _reading("hh", [3, 3, 3, 3, 3, 3.3]),
        "rbob": _reading("rbob", [2, 2, 2, 2, 2, 2.02]),
        "dxy": _reading("dxy", [100, 100, 100, 100, 100, 100.1]),
        "xle": _reading("xle", [60, 60, 60, 60, 60, 61.2]),
        "retail_gas": _reading("retail_gas", [3, 3.3]),
    }
    headline, paragraph = briefing(readings, 4.1)
    assert headline == "Brent up 2.1% this week"
    assert (
        "Brent crude is at $102.10 a barrel, up 1.1% on the day and up 2.1% this week." in paragraph
    )
    assert "WTI is at $98.00 a barrel, down 2.0% on the day and down 2.0% this week." in paragraph
    assert "Brent is trading $4.10 above WTI." in paragraph
    assert "Henry Hub natural gas is at $3.300 per MMBtu" in paragraph
    assert "RBOB" not in paragraph
    assert "The dollar index is little changed at 100.10, and energy equities (XLE)" in paragraph
    assert "U.S. retail gasoline averages $3.300 a gallon, up 10.0% this week." in paragraph


def test_notable_product_move_is_included_and_negative_spread_is_named():
    readings = {"rbob": _reading("rbob", [2, 2, 2, 2, 2, 2.06])}
    _, paragraph = briefing(readings, -0.4)
    assert "RBOB gasoline is at $2.060 a gallon" in paragraph
    assert "up 3.0% this week" in paragraph
    assert "WTI is trading $0.40 above Brent." in paragraph


def test_missing_series_are_omitted():
    _, paragraph = briefing({"wti": _reading("wti", [70, 70, 70, 70, 70, 71])}, None)
    assert paragraph.startswith("WTI is at")
    assert "Henry Hub" not in paragraph
    assert "Brent crude" not in paragraph


def test_empty_history_has_a_clear_message():
    assert briefing({}, None) == ("Energy markets", "No prices have been saved yet.")


def test_added_primary_series_gets_a_generic_sentence():
    series = Series(
        id="gold",
        name="Gold",
        short="Gold",
        group="macro",
        unit="USD/oz",
        unit_phrase="an ounce",
        style="usd",
        decimals=2,
        color="#e4b15a",
        description="Example fork ticker.",
        card="primary",
        sources=(YahooSource("GC=F"),),
    )
    start = date(2026, 1, 1)
    values = [100.0] * 5 + [103.0]
    points = [(start + timedelta(days=offset), value) for offset, value in enumerate(values)]
    reading = Reading(series=series, performance=performance_for(series, points))
    _, paragraph = briefing({"gold": reading}, None)
    assert "Gold is at $103.00 an ounce, up 3.0% on the day and up 3.0% this week." in paragraph
