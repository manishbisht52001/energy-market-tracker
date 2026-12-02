"""Fetch prices and publish the dashboard."""

import logging
import os
import time
from datetime import date, timedelta
from pathlib import Path

from energy_tracker.catalog import CATALOG, Series, by_id
from energy_tracker.dashboard import build
from energy_tracker.errors import SourceError
from energy_tracker.http import HttpClient
from energy_tracker.sources import fetch_series, window_start
from energy_tracker.store import save_series, write_source_index

logger = logging.getLogger("energy_tracker")


def resolve_eia_key(explicit: str | None = None) -> str | None:
    raw = explicit if explicit is not None else os.environ.get("EIA_API_KEY")
    if raw is None:
        return None
    key = raw.strip()
    return key or None


def select_series(only: str | None) -> tuple[list[Series], str | None]:
    """Return the chosen series, or an error message."""
    catalog = by_id()
    if not only:
        return list(CATALOG), None
    wanted = [part.strip() for part in only.split(",") if part.strip()]
    missing = [name for name in wanted if name not in catalog]
    if missing:
        known = ", ".join(series.id for series in CATALOG)
        return [], f"Unknown series: {', '.join(missing)}. Choose from: {known}"
    return [catalog[name] for name in wanted], None


def run_fetch(
    *,
    data_dir: Path,
    series: list[Series] | None = None,
    http: HttpClient | None = None,
    years: int = 2,
    today: date | None = None,
    eia_api_key: str | None = None,
    pause: float = 0.35,
) -> int:
    """Download each series. Returns 0 when at least one series was saved."""
    chosen = list(CATALOG if series is None else series)
    if not chosen:
        logger.error("No series selected.")
        return 2
    client = http or HttpClient()
    clock = today or date.today()
    start = window_start(clock, years)
    end = clock + timedelta(days=1)
    key = resolve_eia_key(eia_api_key)
    if key:
        logger.info("EIA_API_KEY is set. Spot series will try EIA, then FRED.")
    else:
        logger.info("EIA_API_KEY is not set. Official spots come from FRED.")

    saved = 0
    notes: dict[str, dict[str, str]] = {}
    for index, item in enumerate(chosen):
        if index and pause:
            time.sleep(pause)
        try:
            points, source = fetch_series(item, client, api_key=key, start=start, end=end)
        except SourceError as exc:
            logger.warning("fail  %-12s %s", item.id, exc)
            continue
        except Exception as exc:
            logger.warning("fail  %-12s unexpected %s: %s", item.id, type(exc).__name__, exc)
            continue
        written = save_series(data_dir, item.id, points, start)
        if len(written) < 2:
            logger.warning(
                "fail  %-12s not enough prices inside the %s-year window",
                item.id,
                years,
            )
            continue
        notes[item.id] = {"kind": source.kind, "symbol": source.symbol_text}
        saved += 1
        logger.info(
            "ok    %-12s %-5s %-14s %s -> %s  %4d closes  last %s",
            item.id,
            source.kind,
            source.symbol_text,
            written[0][0].isoformat(),
            written[-1][0].isoformat(),
            len(written),
            written[-1][1],
        )
    if notes:
        write_source_index(data_dir, notes)
    logger.info("Updated %s of %s series.", saved, len(chosen))
    if saved == 0:
        logger.error("No series updated. Existing files were left untouched.")
        return 1
    return 0


def run_update(
    *,
    data_dir: Path,
    docs_dir: Path,
    series: list[Series] | None = None,
    http: HttpClient | None = None,
    years: int = 2,
    today: date | None = None,
    eia_api_key: str | None = None,
    pause: float = 0.35,
) -> int:
    code = run_fetch(
        data_dir=data_dir,
        series=series,
        http=http,
        years=years,
        today=today,
        eia_api_key=eia_api_key,
        pause=pause,
    )
    if code != 0:
        return code
    payload = build(data_dir, docs_dir)
    logger.info("%s", payload["headline"])
    logger.info("%s", payload["summary"])
    logger.info("Wrote %s", docs_dir / "market.json")
    return 0
