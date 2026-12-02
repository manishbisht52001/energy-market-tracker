"""Download and parse prices from FRED, Yahoo Finance, and the optional EIA API."""

import csv
import io
import urllib.parse
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from energy_tracker.catalog import EiaSource, FredSource, Series, Source, YahooSource
from energy_tracker.errors import SourceError
from energy_tracker.http import HttpClient
from energy_tracker.models import Point


def _as_float(value: object) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, str):
        text = value.strip()
        if text in {"", ".", "null", "None"}:
            return None
        value = text
    try:
        number = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None
    if number != number or number in {float("inf"), float("-inf")} or number <= 0:
        return None
    return round(number, 4)


def _point(day_text: object, value: object) -> Point | None:
    if not isinstance(day_text, str) or len(day_text) < 10:
        return None
    try:
        day = date.fromisoformat(day_text[:10])
    except ValueError:
        return None
    number = _as_float(value)
    if number is None:
        return None
    return day, number


def _sorted_unique(points: list[Point]) -> list[Point]:
    by_date: dict[date, float] = {}
    for day, value in points:
        by_date[day] = value
    return sorted(by_date.items())


def parse_fred(text: str) -> list[Point]:
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames or len(reader.fieldnames) < 2:
        raise SourceError("FRED CSV did not have a value column")
    date_key = reader.fieldnames[0]
    value_key = reader.fieldnames[1]
    points: list[Point] = []
    for row in reader:
        parsed = _point(row.get(date_key), row.get(value_key))
        if parsed:
            points.append(parsed)
    if not points:
        raise SourceError("FRED CSV had no prices")
    return _sorted_unique(points)


def _session_date(timestamp: int, tz_name: str) -> date:
    try:
        zone = ZoneInfo(tz_name)
    except ZoneInfoNotFoundError:
        zone = UTC
    return datetime.fromtimestamp(timestamp, zone).date()


def parse_yahoo(payload: object) -> list[Point]:
    if not isinstance(payload, dict):
        raise SourceError("Yahoo response was not an object")
    chart = payload.get("chart")
    if not isinstance(chart, dict):
        raise SourceError("Yahoo response had no chart")
    error = chart.get("error")
    if error:
        description = error.get("description") if isinstance(error, dict) else str(error)
        raise SourceError(f"Yahoo error: {description}")
    result = chart.get("result")
    if not isinstance(result, list) or not result or not isinstance(result[0], dict):
        raise SourceError("Yahoo response had no prices")
    block = result[0]
    meta = block.get("meta") if isinstance(block.get("meta"), dict) else {}
    tz_name = str(meta.get("exchangeTimezoneName") or "UTC")
    timestamps = block.get("timestamp")
    indicators = block.get("indicators") if isinstance(block.get("indicators"), dict) else {}
    quote = indicators.get("quote")
    if (
        not isinstance(timestamps, list)
        or not isinstance(quote, list)
        or not quote
        or not isinstance(quote[0], dict)
    ):
        raise SourceError("Yahoo response had no closes")
    closes = quote[0].get("close")
    if not isinstance(closes, list):
        raise SourceError("Yahoo response had no closes")
    points: list[Point] = []
    for timestamp, close in zip(timestamps, closes, strict=False):
        if not isinstance(timestamp, int | float):
            continue
        number = _as_float(close)
        if number is None:
            continue
        points.append((_session_date(int(timestamp), tz_name), number))
    if not points:
        raise SourceError("Yahoo response had no prices")
    return _sorted_unique(points)


def parse_eia(payload: object) -> list[Point]:
    if not isinstance(payload, dict):
        raise SourceError("EIA response was not an object")
    response = payload.get("response", payload)
    if not isinstance(response, dict):
        raise SourceError("EIA response was missing data")
    rows = response.get("data")
    if not isinstance(rows, list):
        message = payload.get("error") or "EIA response was missing data"
        raise SourceError(str(message))
    points: list[Point] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        period = row.get("period")
        parsed = _point(period if isinstance(period, str) else "", row.get("value"))
        if parsed:
            points.append(parsed)
    if not points:
        raise SourceError("EIA response had no prices")
    return _sorted_unique(points)


def yahoo_url(symbol: str, start: date, end: date, host: str) -> str:
    # period2 is exclusive. Pad so the latest session is included across time zones.
    period1 = int(datetime(start.year, start.month, start.day, tzinfo=UTC).timestamp())
    period2 = int(datetime(end.year, end.month, end.day, tzinfo=UTC).timestamp() + 3 * 24 * 60 * 60)
    quoted = urllib.parse.quote(symbol, safe="")
    return (
        f"https://{host}/v8/finance/chart/{quoted}"
        f"?interval=1d&period1={period1}&period2={period2}&includeAdjustedClose=false"
    )


def fred_url(series_id: str) -> str:
    quoted = urllib.parse.quote(series_id, safe="")
    return f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={quoted}"


def eia_url(source: EiaSource, api_key: str, start: date) -> str:
    query = urllib.parse.urlencode(
        [
            ("api_key", api_key),
            ("frequency", source.frequency),
            ("data[0]", "value"),
            ("facets[series][]", source.series_id),
            ("start", start.isoformat()),
            ("sort[0][column]", "period"),
            ("sort[0][direction]", "asc"),
            ("offset", "0"),
            ("length", "5000"),
        ]
    )
    return f"https://api.eia.gov/v2/{source.route}/?{query}"


def _fetch_yahoo(source: YahooSource, http: HttpClient, start: date, end: date) -> list[Point]:
    errors: list[str] = []
    for host in ("query1.finance.yahoo.com", "query2.finance.yahoo.com"):
        url = yahoo_url(source.symbol, start, end, host)
        try:
            return parse_yahoo(http.get_json(url))
        except SourceError as exc:
            errors.append(str(exc))
    raise SourceError("; ".join(errors))


def _fetch_source(
    source: Source,
    http: HttpClient,
    *,
    api_key: str | None,
    start: date,
    end: date,
) -> list[Point]:
    if isinstance(source, YahooSource):
        return _fetch_yahoo(source, http, start, end)
    if isinstance(source, FredSource):
        return parse_fred(http.get_text(fred_url(source.series_id)))
    if isinstance(source, EiaSource):
        if not api_key:
            raise SourceError("EIA_API_KEY is not set")
        return parse_eia(http.get_json(eia_url(source, api_key, start)))
    raise SourceError(f"unknown source {source!r}")


def fetch_series(
    series: Series,
    http: HttpClient,
    *,
    api_key: str | None,
    start: date,
    end: date,
) -> tuple[list[Point], Source]:
    """Try each configured source. The first one with prices wins.

    A successful response replaces the saved window, so two sources are never
    spliced into one file. EIA is skipped entirely when no key is configured.
    """
    errors: list[str] = []
    attempted = 0
    for source in series.sources:
        if isinstance(source, EiaSource) and not api_key:
            continue
        attempted += 1
        try:
            points = _fetch_source(source, http, api_key=api_key, start=start, end=end)
        except SourceError as exc:
            errors.append(f"{source.kind} {source.symbol_text}: {exc}")
            continue
        if len(points) < 2:
            errors.append(f"{source.kind} {source.symbol_text}: not enough prices")
            continue
        return points, source
    if attempted == 0:
        raise SourceError("no source configured")
    raise SourceError("; ".join(errors))


def window_start(today: date, years: int) -> date:
    """Earliest date kept on disk. A few extra days so a 2-year chart is full."""
    return today - timedelta(days=int(years * 365.25) + 14)
