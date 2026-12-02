"""Session changes and the Brent–WTI spread."""

from energy_tracker.catalog import Series
from energy_tracker.models import Change, Performance, Point


def _change(points: tuple[Point, ...] | list[Point], sessions: int | None) -> Change | None:
    if sessions is None or sessions < 1 or len(points) <= sessions:
        return None
    latest = points[-1][1]
    base = points[-1 - sessions][1]
    if base == 0:
        return None
    absolute = round(latest - base, 4)
    percent = round((latest - base) / base * 100, 4)
    return Change(absolute=absolute, percent=percent)


def performance(
    points: list[Point] | tuple[Point, ...],
    *,
    day_sessions: int | None,
    week_sessions: int,
    month_sessions: int,
) -> Performance:
    ordered = tuple(sorted(points))
    return Performance(
        points=ordered,
        day=_change(ordered, day_sessions),
        week=_change(ordered, week_sessions),
        month=_change(ordered, month_sessions),
    )


def performance_for(series: Series, points: list[Point]) -> Performance:
    return performance(
        points,
        day_sessions=series.day_sessions,
        week_sessions=series.week_sessions,
        month_sessions=series.month_sessions,
    )


def aligned_spread(
    left: list[Point] | tuple[Point, ...],
    right: list[Point] | tuple[Point, ...],
) -> list[Point]:
    right_map = dict(right)
    spread: list[Point] = []
    for day, value in left:
        other = right_map.get(day)
        if other is None:
            continue
        spread.append((day, round(value - other, 4)))
    return spread
