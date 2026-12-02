from energy_tracker.catalog import CATALOG


def test_catalog_ids_are_unique_and_complete():
    ids = [series.id for series in CATALOG]
    assert len(ids) == len(set(ids))
    assert {"brent", "wti", "hh", "retail_gas", "brent_spot", "usd_broad"} <= set(ids)
    for series in CATALOG:
        assert series.sources
        assert series.card in {"primary", "official"}
        assert series.frequency in {"daily", "weekly"}
        if series.frequency == "weekly":
            assert series.day_sessions is None
            assert series.week_sessions == 1
