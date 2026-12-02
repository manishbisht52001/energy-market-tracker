"""CSV history under data/series/."""

import csv
import json
from datetime import date
from pathlib import Path

from energy_tracker.models import Point


def series_path(root: Path, series_id: str) -> Path:
    return root / "series" / f"{series_id}.csv"


def format_value(value: float) -> str:
    rounded = round(float(value), 4)
    text = f"{rounded:.4f}".rstrip("0").rstrip(".")
    return text or "0"


def trim_points(points: list[Point], earliest: date) -> list[Point]:
    by_date: dict[date, float] = {}
    for day, value in points:
        if day < earliest or value <= 0:
            continue
        by_date[day] = round(float(value), 4)
    return sorted(by_date.items())


def save_series(root: Path, series_id: str, points: list[Point], earliest: date) -> list[Point]:
    trimmed = trim_points(points, earliest)
    path = series_path(root, series_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(["date", "close"])
        for day, value in trimmed:
            writer.writerow([day.isoformat(), format_value(value)])
    return trimmed


def load_series(root: Path, series_id: str) -> list[Point]:
    path = series_path(root, series_id)
    if not path.exists():
        return []
    points: list[Point] = []
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            day_text = (row.get("date") or "").strip()
            close_text = (row.get("close") or "").strip()
            try:
                day = date.fromisoformat(day_text)
                value = float(close_text)
            except ValueError:
                continue
            if value <= 0:
                continue
            points.append((day, round(value, 4)))
    return sorted(dict(points).items())


def read_source_index(root: Path) -> dict[str, dict[str, str]]:
    path = root / "sources.json"
    if not path.exists():
        return {}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}
    if not isinstance(payload, dict):
        return {}
    cleaned: dict[str, dict[str, str]] = {}
    for series_id, entry in payload.items():
        if not isinstance(series_id, str) or not isinstance(entry, dict):
            continue
        kind = entry.get("kind")
        symbol = entry.get("symbol")
        if isinstance(kind, str) and isinstance(symbol, str):
            cleaned[series_id] = {"kind": kind, "symbol": symbol}
    return cleaned


def write_source_index(root: Path, updates: dict[str, dict[str, str]]) -> None:
    current = read_source_index(root)
    current.update(updates)
    ordered = {key: current[key] for key in sorted(current)}
    root.mkdir(parents=True, exist_ok=True)
    path = root / "sources.json"
    path.write_text(json.dumps(ordered, indent=2) + "\n", encoding="utf-8")
