"""Plain-English daily briefing. Deterministic: no model, no network."""

from dataclasses import dataclass

from energy_tracker.catalog import Series
from energy_tracker.models import Performance

FLAT = 0.05
QUIET_DOLLAR = 0.15
NOTABLE_PRODUCT = 2.0

# Series the briefing already writes in its own words. Anything else marked
# primary (a ticker you add) gets one generic sentence.
COVERED = {"brent", "wti", "hh", "dxy", "xle", "retail_gas", "rbob", "heat"}


@dataclass(frozen=True)
class Reading:
    series: Series
    performance: Performance
    source_kind: str | None = None
    source_symbol: str | None = None


def _word(pct: float) -> str:
    if abs(pct) < FLAT:
        return "flat"
    direction = "up" if pct > 0 else "down"
    return f"{direction} {abs(pct):.1f}%"


def move_clause(day: float | None, week: float | None) -> str:
    day_word = _word(day) if day is not None else None
    week_word = _word(week) if week is not None else None
    if day_word == "flat" and week_word == "flat":
        return ", little changed on the day and this week"
    parts: list[str] = []
    if day_word == "flat":
        parts.append("flat on the day")
    elif day_word:
        parts.append(f"{day_word} on the day")
    if week_word == "flat":
        parts.append("flat this week")
    elif week_word:
        parts.append(f"{week_word} this week")
    if not parts:
        return ""
    if len(parts) == 1:
        return ", " + parts[0]
    return ", " + parts[0] + " and " + parts[1]


def format_level(series: Series, value: float) -> str:
    if series.style == "usd":
        rendered = f"${value:,.{series.decimals}f}"
    else:
        rendered = f"{value:,.{series.decimals}f}"
    if series.unit_phrase:
        return f"{rendered} {series.unit_phrase}"
    return rendered


def _day(perf: Performance) -> float | None:
    return perf.day.percent if perf.day else None


def _week(perf: Performance) -> float | None:
    return perf.week.percent if perf.week else None


def level_sentence(subject: str, series: Series, perf: Performance, *, verb: str = "is at") -> str:
    move = move_clause(_day(perf), _week(perf))
    return f"{subject} {verb} {format_level(series, perf.last or 0)}{move}."


def headline_text(label: str, pct: float) -> str:
    if abs(pct) < FLAT:
        return f"{label} flat this week"
    direction = "up" if pct > 0 else "down"
    return f"{label} {direction} {abs(pct):.1f}% this week"


def headline_from(readings: dict[str, Reading]) -> str:
    for key, label in (("brent", "Brent"), ("wti", "WTI"), ("hh", "Henry Hub")):
        reading = readings.get(key)
        if reading and reading.performance.week:
            return headline_text(label, reading.performance.week.percent)
    return "Energy markets"


def spread_sentence(spread_last: float | None) -> str | None:
    if spread_last is None:
        return None
    if abs(spread_last) < 0.005:
        return "Brent and WTI are trading at the same price."
    gap = f"${abs(spread_last):,.2f}"
    if spread_last > 0:
        return f"Brent is trading {gap} above WTI."
    return f"WTI is trading {gap} above Brent."


def _dollar_sentence(series: Series, perf: Performance) -> str:
    level = format_level(series, perf.last or 0)
    week = _week(perf)
    if week is None:
        return f"The dollar index is at {level}."
    if abs(week) < QUIET_DOLLAR:
        return f"The dollar index is little changed at {level}."
    tone = "firmer" if week > 0 else "softer"
    return f"The dollar index is {tone} at {level}, {_word(week)} this week."


def _equity_sentence(series: Series, perf: Performance) -> str:
    move = move_clause(_day(perf), _week(perf))
    return f"Energy equities (XLE) are at {format_level(series, perf.last or 0)}{move}."


def _macro_sentence(readings: dict[str, Reading]) -> str | None:
    bits: list[str] = []
    dollar = readings.get("dxy")
    equities = readings.get("xle")
    if dollar and dollar.performance.last is not None:
        bits.append(_dollar_sentence(dollar.series, dollar.performance).rstrip("."))
    if equities and equities.performance.last is not None:
        text = _equity_sentence(equities.series, equities.performance).rstrip(".")
        if bits:
            text = text[0].lower() + text[1:]
        bits.append(text)
    if not bits:
        return None
    return ", and ".join(bits) + "."


def _product_sentence(readings: dict[str, Reading]) -> str | None:
    sentences: list[str] = []
    for key, subject in (("rbob", "RBOB gasoline"), ("heat", "Heating oil")):
        reading = readings.get(key)
        if reading is None or reading.performance.last is None or reading.performance.week is None:
            continue
        if abs(reading.performance.week.percent) < NOTABLE_PRODUCT:
            continue
        sentences.append(level_sentence(subject, reading.series, reading.performance))
    if not sentences:
        return None
    return " ".join(sentences)


def _generic_sentences(readings: dict[str, Reading]) -> list[str]:
    sentences: list[str] = []
    for reading in readings.values():
        if reading.series.id in COVERED or reading.series.card != "primary":
            continue
        if reading.performance.last is None:
            continue
        sentences.append(level_sentence(reading.series.name, reading.series, reading.performance))
    return sentences


def briefing(readings: dict[str, Reading], spread_last: float | None) -> tuple[str, str]:
    """Return ``(headline, paragraph)``."""
    if not readings or all(not reading.performance.points for reading in readings.values()):
        return "Energy markets", "No prices have been saved yet."

    sentences: list[str] = []
    brent = readings.get("brent")
    if brent and brent.performance.last is not None:
        sentences.append(level_sentence("Brent crude", brent.series, brent.performance))

    wti = readings.get("wti")
    if wti and wti.performance.last is not None:
        sentences.append(level_sentence("WTI", wti.series, wti.performance))
    spread = spread_sentence(spread_last)
    if spread:
        sentences.append(spread)

    gas = readings.get("hh")
    if gas and gas.performance.last is not None:
        sentences.append(level_sentence("Henry Hub natural gas", gas.series, gas.performance))

    products = _product_sentence(readings)
    if products:
        sentences.append(products)

    macro = _macro_sentence(readings)
    if macro:
        sentences.append(macro)

    retail = readings.get("retail_gas")
    if retail and retail.performance.last is not None:
        sentences.append(
            level_sentence(
                "U.S. retail gasoline",
                retail.series,
                retail.performance,
                verb="averages",
            )
        )

    sentences.extend(_generic_sentences(readings))
    paragraph = " ".join(sentences) if sentences else "No prices have been saved yet."
    return headline_from(readings), paragraph


def format_briefing(headline: str, paragraph: str, as_of: str | None) -> str:
    lines = [headline, "", paragraph]
    if as_of:
        lines.extend(["", f"As of {as_of}."])
    return "\n".join(lines) + "\n"
