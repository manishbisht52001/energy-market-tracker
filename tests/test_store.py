from datetime import date

from energy_tracker.store import load_series, save_series, trim_points


def test_trim_drops_old_rows_and_keeps_the_latest_duplicate():
    points = [
        (date(2020, 1, 1), 10),
        (date(2026, 11, 24), 80),
        (date(2026, 11, 24), 82.25),
        (date(2026, 11, 25), -1),
    ]
    assert trim_points(points, date(2024, 1, 1)) == [(date(2026, 11, 24), 82.25)]


def test_save_and_load_roundtrip(tmp_path):
    saved = save_series(
        tmp_path,
        "wti",
        [
            (date(2026, 11, 24), 82.23999),
            (date(2026, 11, 21), 78.5),
        ],
        date(2024, 1, 1),
    )
    assert saved[0][0] == date(2026, 11, 21)
    text = (tmp_path / "series" / "wti.csv").read_text(encoding="utf-8")
    assert text.startswith("date,close\n")
    assert "\r" not in text
    assert load_series(tmp_path, "wti") == [
        (date(2026, 11, 21), 78.5),
        (date(2026, 11, 24), 82.24),
    ]
    assert load_series(tmp_path, "missing") == []
