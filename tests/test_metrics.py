from datetime import date, timedelta

from energy_tracker.metrics import aligned_spread, performance


def _closes(values: list[float]):
    start = date(2026, 1, 1)
    return [(start + timedelta(days=offset), value) for offset, value in enumerate(values)]


def test_week_change_looks_back_five_sessions():
    points = _closes([float(day) for day in range(1, 11)])
    perf = performance(points, day_sessions=1, week_sessions=5, month_sessions=21)
    assert perf.day is not None
    assert perf.day.absolute == 1
    assert perf.week is not None
    assert perf.week.absolute == 5
    assert perf.week.percent == 100
    assert perf.month is None


def test_weekly_series_uses_one_print_for_the_week():
    points = _closes([3.0, 3.3])
    perf = performance(points, day_sessions=None, week_sessions=1, month_sessions=4)
    assert perf.day is None
    assert perf.week is not None
    assert perf.week.percent == 10


def test_spread_aligns_on_shared_dates():
    left = [(date(2026, 1, 1), 10), (date(2026, 1, 2), 12)]
    right = [(date(2026, 1, 2), 9), (date(2026, 1, 3), 9)]
    assert aligned_spread(left, right) == [(date(2026, 1, 2), 3)]
