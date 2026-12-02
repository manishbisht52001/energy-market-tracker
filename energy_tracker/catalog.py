"""Series the tracker follows.

Add a row to follow something else. ``YahooSource`` takes a Yahoo symbol
(futures, an ETF, an index). ``FredSource`` takes a FRED series id and needs
no API key. Put ``EiaSource`` first when that series should be preferred
once the optional ``EIA_API_KEY`` is set; FRED remains the fallback.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class YahooSource:
    symbol: str
    kind: str = "yahoo"

    @property
    def label(self) -> str:
        return "Yahoo Finance"

    @property
    def short_label(self) -> str:
        return "Yahoo"

    @property
    def symbol_text(self) -> str:
        return self.symbol

    @property
    def url(self) -> str:
        return f"https://finance.yahoo.com/quote/{self.symbol}"


@dataclass(frozen=True)
class FredSource:
    series_id: str
    kind: str = "fred"

    @property
    def label(self) -> str:
        return "FRED"

    @property
    def short_label(self) -> str:
        return "FRED"

    @property
    def symbol_text(self) -> str:
        return self.series_id

    @property
    def url(self) -> str:
        return f"https://fred.stlouisfed.org/series/{self.series_id}"


@dataclass(frozen=True)
class EiaSource:
    route: str
    series_id: str
    frequency: str = "daily"
    kind: str = "eia"

    @property
    def label(self) -> str:
        return "EIA"

    @property
    def short_label(self) -> str:
        return "EIA"

    @property
    def symbol_text(self) -> str:
        return self.series_id

    @property
    def url(self) -> str:
        return "https://www.eia.gov/opendata/"


Source = YahooSource | FredSource | EiaSource


@dataclass(frozen=True)
class Series:
    id: str
    name: str
    short: str
    group: str
    unit: str
    unit_phrase: str | None
    style: str
    decimals: int
    color: str
    description: str
    card: str
    sources: tuple[Source, ...]
    frequency: str = "daily"
    day_sessions: int | None = 1
    week_sessions: int = 5
    month_sessions: int = 21


def license_for(kind: str) -> str:
    if kind == "yahoo":
        return "Yahoo Finance terms of use. Stored for informational display."
    if kind == "eia":
        return "U.S. Energy Information Administration. Public domain."
    return "U.S. government data via FRED. Public domain."


CATALOG: tuple[Series, ...] = (
    Series(
        id="brent",
        name="Brent crude",
        short="Brent",
        group="crude",
        unit="USD/bbl",
        unit_phrase="a barrel",
        style="usd",
        decimals=2,
        color="#e4b15a",
        description=(
            "ICE Brent front-month future. The usual benchmark for seaborne "
            "crude and for geopolitical supply risk."
        ),
        card="primary",
        sources=(YahooSource("BZ=F"),),
    ),
    Series(
        id="wti",
        name="WTI crude",
        short="WTI",
        group="crude",
        unit="USD/bbl",
        unit_phrase="a barrel",
        style="usd",
        decimals=2,
        color="#f0d7a4",
        description="NYMEX WTI front-month future, the U.S. light sweet crude benchmark.",
        card="primary",
        sources=(YahooSource("CL=F"),),
    ),
    Series(
        id="hh",
        name="Henry Hub natural gas",
        short="Henry Hub",
        group="gas",
        unit="USD/MMBtu",
        unit_phrase="per MMBtu",
        style="usd",
        decimals=3,
        color="#8ec4d4",
        description="NYMEX Henry Hub natural gas front-month future.",
        card="primary",
        sources=(YahooSource("NG=F"),),
    ),
    Series(
        id="rbob",
        name="RBOB gasoline",
        short="RBOB",
        group="products",
        unit="USD/gal",
        unit_phrase="a gallon",
        style="usd",
        decimals=3,
        color="#ef8f78",
        description="NYMEX RBOB gasoline front-month future, a wholesale gasoline benchmark.",
        card="primary",
        sources=(YahooSource("RB=F"),),
    ),
    Series(
        id="heat",
        name="Heating oil",
        short="Heating oil",
        group="products",
        unit="USD/gal",
        unit_phrase="a gallon",
        style="usd",
        decimals=3,
        color="#d7a15a",
        description="NY Harbor ULSD front-month future, still the heating oil contract.",
        card="primary",
        sources=(YahooSource("HO=F"),),
    ),
    Series(
        id="dxy",
        name="US dollar index",
        short="Dollar index",
        group="macro",
        unit="index",
        unit_phrase=None,
        style="index",
        decimals=2,
        color="#d9c7a6",
        description="ICE US Dollar Index. A firmer dollar is often a headwind for commodities.",
        card="primary",
        sources=(YahooSource("DX-Y.NYB"),),
    ),
    Series(
        id="xle",
        name="Energy select sector",
        short="XLE",
        group="macro",
        unit="USD",
        unit_phrase=None,
        style="usd",
        decimals=2,
        color="#8dcea8",
        description=(
            "Energy Select Sector SPDR (XLE), a basket of large U.S. energy companies. "
            "Traded price, not a dividend-adjusted total return."
        ),
        card="primary",
        sources=(YahooSource("XLE"),),
    ),
    Series(
        id="retail_gas",
        name="US retail gasoline",
        short="US gasoline",
        group="products",
        unit="USD/gal",
        unit_phrase="a gallon",
        style="usd",
        decimals=3,
        color="#e7b2a4",
        description="U.S. regular retail gasoline, weekly national average (EIA).",
        card="primary",
        sources=(FredSource("GASREGW"),),
        frequency="weekly",
        day_sessions=None,
        week_sessions=1,
        month_sessions=4,
    ),
    Series(
        id="brent_spot",
        name="Brent spot",
        short="Brent spot",
        group="crude",
        unit="USD/bbl",
        unit_phrase="a barrel",
        style="usd",
        decimals=2,
        color="#c4923f",
        description="Europe Brent spot price FOB, the official EIA daily print.",
        card="official",
        sources=(
            EiaSource("petroleum/pri/spt", "RBRTE"),
            FredSource("DCOILBRENTEU"),
        ),
    ),
    Series(
        id="wti_spot",
        name="WTI spot",
        short="WTI spot",
        group="crude",
        unit="USD/bbl",
        unit_phrase="a barrel",
        style="usd",
        decimals=2,
        color="#cbbfa6",
        description="Cushing, Oklahoma WTI spot price FOB, the official EIA daily print.",
        card="official",
        sources=(
            EiaSource("petroleum/pri/spt", "RWTC"),
            FredSource("DCOILWTICO"),
        ),
    ),
    Series(
        id="hh_spot",
        name="Henry Hub spot",
        short="Henry Hub spot",
        group="gas",
        unit="USD/MMBtu",
        unit_phrase="per MMBtu",
        style="usd",
        decimals=3,
        color="#6ea0b0",
        description="Henry Hub natural gas spot price, the official EIA daily print.",
        card="official",
        sources=(
            EiaSource("natural-gas/pri/spt", "RNGWHHD"),
            FredSource("DHHNGSP"),
        ),
    ),
    Series(
        id="diesel",
        name="US diesel",
        short="US diesel",
        group="products",
        unit="USD/gal",
        unit_phrase="a gallon",
        style="usd",
        decimals=3,
        color="#c4b49a",
        description="U.S. on-highway diesel, weekly national average (EIA).",
        card="official",
        sources=(FredSource("GASDESW"),),
        frequency="weekly",
        day_sessions=None,
        week_sessions=1,
        month_sessions=4,
    ),
    Series(
        id="usd_broad",
        name="Fed broad dollar",
        short="Fed broad dollar",
        group="macro",
        unit="index",
        unit_phrase=None,
        style="index",
        decimals=2,
        color="#b7a48a",
        description=(
            "Nominal Broad U.S. Dollar Index (goods and services). "
            "January 2006 = 100. This is not the ICE Dollar Index."
        ),
        card="official",
        sources=(FredSource("DTWEXBGS"),),
    ),
)


def by_id() -> dict[str, Series]:
    return {series.id: series for series in CATALOG}


def _validate(catalog: tuple[Series, ...]) -> None:
    ids = [series.id for series in catalog]
    if len(ids) != len(set(ids)):
        raise RuntimeError("duplicate series id in catalog")
    for series in catalog:
        if not series.sources:
            raise RuntimeError(f"{series.id} has no sources")
        if series.card not in {"primary", "official"}:
            raise RuntimeError(f"{series.id} has an unknown card")
        if series.frequency not in {"daily", "weekly"}:
            raise RuntimeError(f"{series.id} has an unknown frequency")
        if series.style not in {"usd", "index"}:
            raise RuntimeError(f"{series.id} has an unknown style")


_validate(CATALOG)

# Re-exported so type checkers and readers see Point next to the catalog.
__all__ = [
    "CATALOG",
    "EiaSource",
    "FredSource",
    "Series",
    "Source",
    "YahooSource",
    "by_id",
    "license_for",
]
