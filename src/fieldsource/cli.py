"""Command line entry point: `fieldsource update`, `news`, `project`, `rankings` and more."""
from __future__ import annotations

import argparse
import datetime as dt
import logging

from . import draft, pipeline, weekly


def main(argv: list[str] | None = None) -> None:
    year = dt.date.today().year
    parser = argparse.ArgumentParser(prog="fieldsource")
    sub = parser.add_subparsers(dest="command", required=True)

    up = sub.add_parser("update", help="pull fixtures, results and player stats into data/")
    up.add_argument("--stats-seasons", type=int, nargs="+", default=list(range(2023, year + 1)))
    up.add_argument("--fixture-seasons", type=int, nargs="+", default=[year, year + 1])
    up.add_argument("--limit", type=int, help="fetch at most this many new matches per season (testing)")

    hi = sub.add_parser("history", help="backfill older seasons and club lists (dates of birth, draft picks)")
    hi.add_argument("--stats-seasons", type=int, nargs="*", default=[])
    hi.add_argument("--details-seasons", type=int, nargs="*", default=[year])

    sub.add_parser("news", help="injury list and named teams for the next round -> data/news/")

    sub.add_parser("build-db", help="load data/ CSVs into data/fieldsource.db (SQLite)")

    pr = sub.add_parser("project", help="weekly projected scores for a round (default: the next one)")
    pr.add_argument("--season", type=int)
    pr.add_argument("--round", type=int)

    dr = sub.add_parser("rankings", help="pre-season redraft and keeper rankings")
    dr.add_argument("--season", type=int, help="default: the season after the latest stats")
    dr.add_argument("--teams", type=int, default=10)
    dr.add_argument("--lineup", type=int, nargs=4, metavar=("DEF", "MID", "RUC", "FWD"), default=[5, 7, 1, 5])

    bt = sub.add_parser("backtest", help="score the projections on past rounds and tune the weights")
    bt.add_argument("--seasons", type=int, nargs="+", default=[year - 1])

    db = sub.add_parser("draft-backtest", help="simulate past drafts: our rankings vs drafting by last season's average")
    db.add_argument("--seasons", type=int, nargs="+", default=list(range(2016, year + 1)))

    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    if args.command == "update":
        pipeline.run(args.stats_seasons, args.fixture_seasons, args.limit)
    elif args.command == "history":
        pipeline.history(args.stats_seasons, args.details_seasons)
    elif args.command == "news":
        print(weekly.write_news())
    elif args.command == "build-db":
        print(pipeline.build_sqlite())
    elif args.command == "project":
        print(weekly.write_projection(args.season, args.round))
    elif args.command == "rankings":
        league = draft.League(args.teams, dict(zip(("DEF", "MID", "RUC", "FWD"), args.lineup)))
        for path in weekly.write_draft_rankings(args.season, league):
            print(path)
    elif args.command == "draft-backtest":
        print(weekly.run_draft_backtest(args.seasons).to_string(index=False))
    elif args.command == "backtest":
        print(weekly.run_backtest(args.seasons).head(15).to_string())


if __name__ == "__main__":
    main()
