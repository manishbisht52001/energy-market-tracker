"""Command line for fetching prices and building the dashboard."""

import argparse
import logging
import sys
from pathlib import Path

from energy_tracker import __version__
from energy_tracker.catalog import CATALOG
from energy_tracker.dashboard import build, compose
from energy_tracker.service import run_fetch, run_update, select_series
from energy_tracker.summary import format_briefing


def _add_data(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--data-dir",
        default="data",
        help="Directory for CSV history (default: data)",
    )


def _add_docs(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--docs-dir",
        default="docs",
        help="Dashboard directory published by GitHub Pages (default: docs)",
    )


def _add_fetch(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--years",
        type=int,
        default=2,
        help="Years of history to keep (default: 2)",
    )
    parser.add_argument("--only", help="Comma-separated series ids to fetch")
    parser.add_argument(
        "--eia-api-key",
        default=None,
        help="Optional EIA API key. Overrides the EIA_API_KEY environment variable.",
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="energy_tracker",
        description="Fetch oil, gas, and energy prices and build the static Energy Desk.",
    )
    parser.add_argument("--version", action="version", version=f"energy-tracker {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)

    fetch = commands.add_parser("fetch", help="Download history into data/")
    _add_data(fetch)
    _add_fetch(fetch)

    backfill = commands.add_parser("backfill", help="Alias of fetch, meant for the first run")
    _add_data(backfill)
    _add_fetch(backfill)

    update = commands.add_parser("update", help="Fetch prices and rebuild the dashboard")
    _add_data(update)
    _add_docs(update)
    _add_fetch(update)

    built = commands.add_parser("build", help="Rebuild the dashboard from saved CSV files")
    _add_data(built)
    _add_docs(built)

    summary = commands.add_parser("summary", help="Print the plain-English briefing")
    _add_data(summary)

    listed = commands.add_parser("list", help="List series ids")
    listed.set_defaults(command="list")
    return parser


def _print_summary(data_dir: Path) -> int:
    payload = compose(data_dir)
    as_of = payload["as_of"] if isinstance(payload["as_of"], str) else None
    sys.stdout.write(format_briefing(str(payload["headline"]), str(payload["summary"]), as_of))
    return 0


def _fetch_from_args(args: argparse.Namespace, *, also_build: bool) -> int:
    if args.years < 1:
        print("--years must be at least 1", file=sys.stderr)
        return 2
    chosen, error = select_series(args.only)
    if error:
        print(error, file=sys.stderr)
        return 2
    if also_build:
        return run_update(
            data_dir=Path(args.data_dir),
            docs_dir=Path(args.docs_dir),
            series=chosen,
            years=args.years,
            eia_api_key=args.eia_api_key,
        )
    return run_fetch(
        data_dir=Path(args.data_dir),
        series=chosen,
        years=args.years,
        eia_api_key=args.eia_api_key,
    )


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    args = build_parser().parse_args(argv)
    if args.command == "list":
        for series in CATALOG:
            source = series.sources[-1]
            print(f"{series.id:12} {source.kind:5} {source.symbol_text:16} {series.name}")
        return 0
    if args.command == "summary":
        return _print_summary(Path(args.data_dir))
    if args.command == "build":
        payload = build(Path(args.data_dir), Path(args.docs_dir))
        print(payload["headline"])
        print(f"Wrote {Path(args.docs_dir) / 'market.json'}")
        return 0
    if args.command in {"fetch", "backfill", "update"}:
        return _fetch_from_args(args, also_build=args.command == "update")
    print(f"Unknown command {args.command}", file=sys.stderr)
    return 2
