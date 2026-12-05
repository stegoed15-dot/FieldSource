"""Command line entry point: `fieldsource update` and `fieldsource build-db`."""
from __future__ import annotations

import argparse
import datetime as dt
import logging

from . import pipeline, weekly


def main(argv: list[str] | None = None) -> None:
    year = dt.date.today().year
    parser = argparse.ArgumentParser(prog="fieldsource")
    sub = parser.add_subparsers(dest="command", required=True)

    up = sub.add_parser("update", help="pull fixtures, results and player stats into data/")
    up.add_argument("--stats-seasons", type=int, nargs="+", default=list(range(2023, year + 1)))
    up.add_argument("--fixture-seasons", type=int, nargs="+", default=[year, year + 1])
    up.add_argument("--limit", type=int, help="fetch at most this many new matches per season (testing)")

    sub.add_parser("build-db", help="load data/ CSVs into data/fieldsource.db (SQLite)")

    pr = sub.add_parser("project", help="weekly projected scores for a round (default: the next one)")
    pr.add_argument("--season", type=int)
    pr.add_argument("--round", type=int)

    bt = sub.add_parser("backtest", help="score the projections on past rounds and tune the weights")
    bt.add_argument("--seasons", type=int, nargs="+", default=[year - 1])

    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    if args.command == "update":
        pipeline.run(args.stats_seasons, args.fixture_seasons, args.limit)
    elif args.command == "build-db":
        print(pipeline.build_sqlite())
    elif args.command == "project":
        print(weekly.write_projection(args.season, args.round))
    elif args.command == "backtest":
        print(weekly.run_backtest(args.seasons).head(15).to_string())


if __name__ == "__main__":
    main()
