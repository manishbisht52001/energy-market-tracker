"""Build the static dashboard payload from saved CSV history."""

import json
from datetime import date
from pathlib import Path

from energy_tracker.catalog import CATALOG, by_id, license_for
from energy_tracker.metrics import aligned_spread, performance, performance_for
from energy_tracker.models import Performance
from energy_tracker.store import load_series, read_source_index
from energy_tracker.summary import Reading, briefing, format_briefing

METHODOLOGY = (
    "Day, week, and month changes use 1, 5, and 21 sessions. "
    "Weekly series (U.S. gasoline and diesel) use 1 and 4 prints for the week and the month. "
    "Futures are front-month continuous contracts, so a contract roll can create a small jump "
    "that is not a move in the physical market. "
    "EIA spot and retail series publish with a lag of one to several business days."
)

SPREAD_PAIRS = (
    ("brent", "wti", "Front-month Brent minus front-month WTI."),
    ("brent_spot", "wti_spot", "EIA Brent spot minus EIA WTI spot."),
)


def _fallback_origin(series_id: str) -> dict[str, str] | None:
    series = by_id().get(series_id)
    if series is None:
        return None
    for source in reversed(series.sources):
        if source.kind != "eia":
            return {"kind": source.kind, "symbol": source.symbol_text}
    source = series.sources[0]
    return {"kind": source.kind, "symbol": source.symbol_text}


def _origin_meta(series_id: str, saved: dict[str, str] | None) -> dict[str, str]:
    series = by_id()[series_id]
    origin = saved or _fallback_origin(series_id) or {"kind": "fred", "symbol": ""}
    matched = next(
        (
            source
            for source in series.sources
            if source.kind == origin["kind"] and source.symbol_text == origin["symbol"]
        ),
        None,
    )
    if matched is None:
        matched = next((source for source in series.sources if source.kind == origin["kind"]), None)
    if matched is None:
        matched = series.sources[-1]
    return {
        "kind": matched.kind,
        "symbol": matched.symbol_text,
        "label": matched.label,
        "short_label": matched.short_label,
        "url": matched.url,
        "license": license_for(matched.kind),
    }


def load_readings(data_dir: Path) -> dict[str, Reading]:
    saved = read_source_index(data_dir)
    readings: dict[str, Reading] = {}
    for series in CATALOG:
        origin = saved.get(series.id)
        readings[series.id] = Reading(
            series=series,
            performance=performance_for(series, load_series(data_dir, series.id)),
            source_kind=origin["kind"] if origin else None,
            source_symbol=origin["symbol"] if origin else None,
        )
    return readings


def choose_spread(readings: dict[str, Reading]) -> tuple[str, list[tuple[date, float]]] | None:
    for left_id, right_id, basis in SPREAD_PAIRS:
        left = readings[left_id].performance.points
        right = readings[right_id].performance.points
        points = aligned_spread(left, right)
        if len(points) >= 10:
            return basis, points
    return None


def _change_fields(perf: Performance) -> dict[str, float | None]:
    def pack(change, prefix: str) -> dict[str, float | None]:
        if change is None:
            return {f"{prefix}": None, f"{prefix}_pct": None}
        return {f"{prefix}": change.absolute, f"{prefix}_pct": change.percent}

    fields: dict[str, float | None] = {}
    fields.update(pack(perf.day, "change_1d"))
    fields.update(pack(perf.week, "change_1w"))
    fields.update(pack(perf.month, "change_1m"))
    return fields


def _series_payload(reading: Reading, saved: dict[str, str] | None) -> dict[str, object]:
    series = reading.series
    perf = reading.performance
    origin = _origin_meta(series.id, saved)
    payload: dict[str, object] = {
        "id": series.id,
        "name": series.name,
        "short": series.short,
        "group": series.group,
        "unit": series.unit,
        "style": series.style,
        "decimals": series.decimals,
        "color": series.color,
        "frequency": series.frequency,
        "description": series.description,
        "card": series.card,
        "source": origin["label"],
        "source_short": origin["short_label"],
        "source_symbol": origin["symbol"],
        "source_url": origin["url"],
        "license": origin["license"],
        "as_of": perf.as_of.isoformat() if perf.as_of else None,
        "last": perf.last,
        "points": [[day.isoformat(), value] for day, value in perf.points],
    }
    payload.update(_change_fields(perf))
    return payload


def _spread_payload(basis: str, points: list[tuple[date, float]]) -> dict[str, object]:
    perf = performance(points, day_sessions=1, week_sessions=5, month_sessions=21)
    payload: dict[str, object] = {
        "name": "Brent–WTI",
        "unit": "USD/bbl",
        "style": "usd",
        "decimals": 2,
        "color": "#e4b15a",
        "basis": basis,
        "as_of": perf.as_of.isoformat() if perf.as_of else None,
        "last": perf.last,
        "points": [[day.isoformat(), value] for day, value in perf.points],
    }
    payload.update(_change_fields(perf))
    return payload


def page_as_of(readings: dict[str, Reading]) -> date | None:
    preferred = [
        readings[key].performance.as_of
        for key in ("brent", "wti", "hh")
        if readings[key].performance.as_of is not None
    ]
    if preferred:
        return max(day for day in preferred if day is not None)
    dates = [
        reading.performance.as_of for reading in readings.values() if reading.performance.as_of
    ]
    if not dates:
        return None
    return max(day for day in dates if day is not None)


def compose(data_dir: Path) -> dict[str, object]:
    readings = load_readings(data_dir)
    saved = read_source_index(data_dir)
    chosen = choose_spread(readings)
    spread_last = chosen[1][-1][1] if chosen else None
    headline, paragraph = briefing(readings, spread_last)
    as_of = page_as_of(readings)
    payload: dict[str, object] = {
        "name": "The Energy Desk",
        "as_of": as_of.isoformat() if as_of else None,
        "headline": headline,
        "summary": paragraph,
        "methodology": METHODOLOGY,
        "series": [
            _series_payload(
                readings[series.id],
                saved.get(series.id),
            )
            for series in CATALOG
        ],
        "spread": _spread_payload(chosen[0], chosen[1]) if chosen else None,
    }
    return payload


def _manifest(payload: dict[str, object]) -> dict[str, object]:
    series_rows = []
    for item in payload["series"]:  # type: ignore[union-attr]
        assert isinstance(item, dict)
        series_rows.append(
            {
                "id": item["id"],
                "name": item["name"],
                "as_of": item["as_of"],
                "last": item["last"],
                "change_1d_pct": item["change_1d_pct"],
                "change_1w_pct": item["change_1w_pct"],
                "change_1m_pct": item["change_1m_pct"],
                "rows": len(item["points"]),  # type: ignore[arg-type]
                "source": item["source"],
                "source_symbol": item["source_symbol"],
            }
        )
    return {
        "as_of": payload["as_of"],
        "headline": payload["headline"],
        "summary": payload["summary"],
        "series": series_rows,
    }


def _dump(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
    path.write_text(text, encoding="utf-8")


def build(data_dir: Path, docs_dir: Path) -> dict[str, object]:
    """Write docs/market.json, data/manifest.json, and data/summary.txt."""
    payload = compose(data_dir)
    _dump(docs_dir / "market.json", payload)
    _dump(data_dir / "manifest.json", _manifest(payload))
    as_of = payload["as_of"] if isinstance(payload["as_of"], str) else None
    summary = format_briefing(
        str(payload["headline"]),
        str(payload["summary"]),
        as_of,
    )
    data_dir.mkdir(parents=True, exist_ok=True)
    (data_dir / "summary.txt").write_text(summary, encoding="utf-8")
    return payload
