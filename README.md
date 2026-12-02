# Energy Market Tracker

[![CI](https://github.com/manishbisht52001/energy-market-tracker/actions/workflows/ci.yml/badge.svg)](https://github.com/manishbisht52001/energy-market-tracker/actions/workflows/ci.yml)
[![Update market data](https://github.com/manishbisht52001/energy-market-tracker/actions/workflows/update.yml/badge.svg)](https://github.com/manishbisht52001/energy-market-tracker/actions/workflows/update.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

A weekday briefing on oil, natural gas, refined products, the dollar, and energy equities. A GitHub Action fetches free public prices, commits the history to this repository, and rebuilds a static dashboard. No server, no paid API, and no API key required.

**Live dashboard:** [manishbisht52001.github.io/energy-market-tracker](https://manishbisht52001.github.io/energy-market-tracker/)

The link starts working after GitHub Pages is turned on for the `docs/` folder. The steps are at the bottom of this file.

![The Energy Desk, with Brent up 2.9 percent this week, price cards, and a Brent and WTI chart](assets/dashboard.png)

Maintained in public by [@CipherExplains](https://x.com/CipherExplains).

## What it tracks

Two years of daily closes are already in [`data/`](data/). The plain-English note for the latest print is [`data/summary.txt`](data/summary.txt).

| Series | What it is | Default source |
| --- | --- | --- |
| Brent, WTI | Front-month crude futures | Yahoo Finance `BZ=F`, `CL=F` |
| Henry Hub | Front-month natural gas | Yahoo Finance `NG=F` |
| RBOB, heating oil | Front-month gasoline and NY Harbor ULSD | Yahoo Finance `RB=F`, `HO=F` |
| Dollar index | ICE US Dollar Index | Yahoo Finance `DX-Y.NYB` |
| XLE | Energy Select Sector SPDR, traded price | Yahoo Finance `XLE` |
| US gasoline, US diesel | Weekly national retail averages | FRED `GASREGW`, `GASDESW` (EIA) |
| Brent, WTI, Henry Hub spots | Official daily spot prices | FRED `DCOILBRENTEU`, `DCOILWTICO`, `DHHNGSP` |
| Fed broad dollar | Nominal broad dollar index, Jan 2006 = 100 | FRED `DTWEXBGS` |

The dashboard also draws the Brent–WTI spread from those closes. “Week” is five sessions for daily series and one print for the weekly retail series. “Month” is 21 sessions, or four weekly prints. Futures are continuous front-month series, so a contract roll can leave a small jump that is not a move in the physical market.

Spot and retail series are the official EIA prints and usually arrive one to several business days late. The futures update through the latest Yahoo session.

## How it works

```text
weekday 22:15 UTC
        │
        ▼
GitHub Actions  ──►  python -m energy_tracker update
        │
        ├── data/series/*.csv     two years of closes
        ├── data/summary.txt      the briefing
        ├── data/manifest.json    latest values, no price history
        └── docs/market.json      payload for the page
                │
                ▼
        GitHub Pages serves docs/
```

The same inputs always produce the same files, so a rerun with unchanged prices does not create an empty commit. One series failing leaves yesterday’s file in place. If every source fails, the job stops and does not publish an empty dashboard.

Runtime code is the Python standard library. Tests and lint use pytest and ruff.

## Run it locally

```bash
git clone https://github.com/manishbisht52001/energy-market-tracker.git
cd energy-market-tracker
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt   # pytest and ruff; the fetcher needs nothing else

python -m energy_tracker update       # fetch, then rebuild docs/market.json
python -m http.server 8000 -d docs    # open http://localhost:8000
```

Other commands:

```bash
python -m energy_tracker list         # series ids and symbols
python -m energy_tracker backfill     # download history only
python -m energy_tracker build        # rebuild the dashboard from saved CSV
python -m energy_tracker summary      # print the briefing
python -m energy_tracker update --only brent,wti
```

`EIA_API_KEY` is optional. When it is set, the three spot series try the EIA API first and fall back to FRED. When it is unset, those series come from FRED and nothing else changes.

```bash
export EIA_API_KEY=your-free-key   # https://www.eia.gov/opendata/register.php
python -m energy_tracker update
```

Windows may need the `tzdata` package if Yahoo session dates fail to resolve `America/New_York`. Linux and macOS already ship the timezone database.

## Tests

```bash
ruff check energy_tracker tests
ruff format --check energy_tracker tests
pytest
```

The test suite does not call the network. Parsers, the EIA-to-FRED fallback, percent changes, the briefing, and a stable dashboard build are covered with fixtures.

## Fork it for your own tickers

Series live in [`energy_tracker/catalog.py`](energy_tracker/catalog.py). Add a `Series`. A `card` of `"primary"` puts it on the top row and, if the briefing does not already name it, adds one sentence. `"official"` puts it on the reference row and in the table.

```python
Series(
    id="ung",
    name="US natural gas fund",
    short="UNG",
    group="gas",
    unit="USD",
    unit_phrase=None,
    style="usd",
    decimals=2,
    color="#9fd0dc",
    description="US Natural Gas Fund, a retail natural-gas ETF.",
    card="primary",
    sources=(YahooSource("UNG"),),
),
```

A FRED series needs no key: `sources=(FredSource("GASDESW"),)`. Put an `EiaSource` first only when that series should be preferred once `EIA_API_KEY` is set, and keep a `FredSource` behind it.

Then run `python -m energy_tracker update`. If you change the footer attribution in `docs/index.html`, mention the new source there too. The table already links each series to the source that produced the file.

## Data sources and licenses

| Source | Used for | Terms |
| --- | --- | --- |
| [FRED](https://fred.stlouisfed.org/), Federal Reserve Bank of St. Louis | EIA spot and retail prices, and the Fed’s broad dollar index | US government data, public domain. Please attribute FRED. FRED® is a trademark of the Federal Reserve Bank of St. Louis. This project is not endorsed or certified by the St. Louis Fed. |
| [U.S. Energy Information Administration](https://www.eia.gov/) | The petroleum and natural-gas series FRED redistributes, and the optional direct API | Public domain. Attribute EIA. A free API key is optional and is never required. |
| [Yahoo Finance](https://finance.yahoo.com/) | Front-month futures, the ICE dollar index, and XLE | Read from the public chart endpoint for informational display. Yahoo’s terms still apply to that data. This repository stores closes so the page can render without calling Yahoo on every visit. |

Stooq’s historical CSV endpoint is not used. It is gated for scripts, and the published terms do not allow republishing the file.

Prices are for reading the market, not for trading or valuation. Nothing here is investment advice.

## Turn on Pages and the weekday update

Do this after merging to `main`. Scheduled workflows and Pages both read the default branch.

**GitHub Pages**

1. Open the repository **Settings → Pages**.
2. Under **Build and deployment**, set **Source** to **Deploy from a branch**.
3. Set the branch to **main** and the folder to **/docs**.
4. Save. The site is [https://manishbisht52001.github.io/energy-market-tracker/](https://manishbisht52001.github.io/energy-market-tracker/). The first deploy can take a minute.

**Let the Action commit data**

The update workflow already asks for `permissions: contents: write`. That is not enough when the repository default is read-only.

1. Open **Settings → Actions → General**.
2. Under **Workflow permissions**, select **Read and write permissions**.
3. Save.
4. Open the **Actions** tab, choose **Update market data**, and **Run workflow** on `main` once. The log should end with a briefing, and `main` should gain a commit if any price changed.
5. Optional: **Settings → Secrets and variables → Actions → New repository secret**, name `EIA_API_KEY`. Leave it unset and spots still update from FRED.

The job runs at 22:15 UTC, Monday through Friday, after the NYMEX energy settlement (14:30 America/New_York). It only pushes when it is running on `main`.

If a ruleset requires a pull request before anything can land on `main`, the Action cannot update the data until `github-actions[bot]` is allowed to bypass that rule. A push made with the built-in token does not start another Actions run, so the job does not loop. Pages still rebuilds from that commit.

## Layout

```text
energy_tracker/     fetch, storage, briefing, dashboard build, CLI
data/series/        one CSV per series (date, close)
data/summary.txt    the latest briefing
docs/               GitHub Pages site (index, chart code, market.json)
tests/              fixtures only, no network
.github/workflows/  ci.yml and the weekday update
```
