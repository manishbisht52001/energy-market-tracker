"""Shared value types."""

from dataclasses import dataclass
from datetime import date

Point = tuple[date, float]


@dataclass(frozen=True)
class Change:
    absolute: float
    percent: float


@dataclass(frozen=True)
class Performance:
    points: tuple[Point, ...]
    day: Change | None
    week: Change | None
    month: Change | None

    @property
    def last(self) -> float | None:
        return self.points[-1][1] if self.points else None

    @property
    def as_of(self) -> date | None:
        return self.points[-1][0] if self.points else None
