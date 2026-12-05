"""Glue between stored data and the weekly projection model."""
from __future__ import annotations

import json
import logging
from pathlib import Path

import pandas as pd

from . import backtest, draft, pipeline
from . import fantasy as fantasy_lists
from .players import link_fantasy
from .projections import Weights, prepare, project_round

log = logging.getLogger(__name__)
WEIGHTS_FILE = Path("data/model/weekly_weights.json")
OUTPUT_COLUMNS = ["rank", "given_name", "surname", "team", "opponent", "positions", "proj", "low", "high",
                  "rank_DEF", "rank_MID", "rank_RUC", "rank_FWD", "season_avg", "season_n", "matchup"]


# Squiggle team name -> AFL website team name
SQUIGGLE_TEAMS = {
    "Adelaide": "Adelaide Crows", "Geelong": "Geelong Cats", "Gold Coast": "Gold Coast SUNS",
    "Greater Western Sydney": "GWS GIANTS", "Sydney": "Sydney Swans", "West Coast": "West Coast Eagles",
}


def fixture() -> pd.DataFrame:
    """AFL match list, plus Squiggle's fixture for seasons the AFL list doesn't have yet."""
    matches = pipeline.load("matches")
    games = pipeline.load("fixtures")
    if games.empty:
        return matches
    have = set(matches.season.unique()) if not matches.empty else set()
    extra = games[~games.year.isin(have)]
    extra = pd.DataFrame({
        "season": extra.year, "round": extra["round"],
        "home_team": extra.hteam.replace(SQUIGGLE_TEAMS), "away_team": extra.ateam.replace(SQUIGGLE_TEAMS),
        "status": extra.complete.eq(100).map({True: "CONCLUDED", False: "SCHEDULED"}),
    })
    return pd.concat([matches, extra], ignore_index=True)


def linked_players() -> pd.DataFrame | None:
    stats, fantasy = pipeline.load("player_stats"), pipeline.load("players")
    if fantasy.empty:
        return None
    # Between seasons the AFL publishes next year's positions before the Fantasy game opens.
    # Use them until the new season's first games are in; after that the game's own list
    # (with its in-season position updates) is current.
    official = fantasy_lists.season_positions(int(stats.season.max()) + 1)
    if official is not None:
        fantasy = fantasy_lists.apply_season_positions(fantasy, official)
        log.info("using %d official positions for %d", len(fantasy), int(stats.season.max()) + 1)
    linked = link_fantasy(stats, fantasy)
    log.info("linked %d of %d players to the AFL Fantasy list",
             linked.positions.notna().sum(), stats.player_id.nunique())
    return linked


def load_prepared(linked: pd.DataFrame | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    return prepare(pipeline.load("player_stats"), linked), fixture()


def saved_weights() -> Weights:
    if WEIGHTS_FILE.exists():
        return Weights(**json.loads(WEIGHTS_FILE.read_text())["weights"])
    return Weights()


def write_projection(season: int | None = None, rnd: int | None = None) -> Path:
    linked = linked_players()
    df, matches = load_prepared(linked)
    if season is None or rnd is None:
        season, rnd = pipeline.next_round(matches)
    squad, current_team = None, None
    if linked is not None and season > df.season.max():
        # new season: only players on this year's AFL Fantasy list, at their current club
        on_list = linked[linked.positions.notna()]
        squad = on_list.player_id
        current_team = on_list.set_index("player_id").current_team.dropna()
    proj = project_round(df, matches, season, rnd, saved_weights(), squad, current_team)
    out = Path(f"data/projections/{season}_round_{rnd:02d}.csv")
    out.parent.mkdir(parents=True, exist_ok=True)
    proj[OUTPUT_COLUMNS].round(1).to_csv(out, index_label="player_id")
    log.info("projected %d players for %d round %d", len(proj), season, rnd)
    return out


def run_backtest(seasons: list[int]) -> pd.DataFrame:
    df, _ = load_prepared(linked_players())
    rounds = backtest.collect(df, seasons)
    results = backtest.tune(rounds)
    best = results.iloc[0]
    naive = backtest.score(rounds, Weights(1.0, 0.0, 0.0, 4, 0.0))
    WEIGHTS_FILE.parent.mkdir(parents=True, exist_ok=True)
    WEIGHTS_FILE.write_text(json.dumps({
        "weights": {k: (int(best[k]) if k == "form_games" else float(best[k]))
                    for k in ("season", "form", "base", "form_games", "alpha")},
        "backtest_seasons": seasons,
        "mae": round(float(best.mae), 2),
        "rank_corr": round(float(best.rank_corr), 3),
        "season_average_only": {k: round(v, 3) for k, v in naive.items()},
    }, indent=2))
    results.to_csv(WEIGHTS_FILE.with_name("weekly_backtest.csv"), index=False)
    return results


DRAFT_COLUMNS = {
    "redraft": ["rank", "given_name", "surname", "team", "positions", "age", "proj_avg", "proj_games",
                "total", "value", "rank_DEF", "rank_MID", "rank_RUC", "rank_FWD",
                "last_season_avg", "last_season_games"],
    "keeper": ["rank", "given_name", "surname", "team", "positions", "age", "y1_avg", "y2_avg", "y3_avg",
               "y4_avg", "y5_avg", "value", "rank_DEF", "rank_MID", "rank_RUC", "rank_FWD"],
}


def write_draft_rankings(season: int | None = None, league: draft.League = draft.League()) -> list[Path]:
    linked = linked_players()
    if linked is None:
        raise SystemExit("No AFL Fantasy player list in data/players yet; run `fieldsource update` first.")
    df, _ = load_prepared(linked)
    season = season or int(df.season.max()) + 1
    red, keep, curve = draft.rankings(df, linked, season, league)
    out_dir = Path("data/rankings")
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    for kind, frame in (("redraft", red), ("keeper", keep)):
        path = out_dir / f"{kind}_{season}.csv"
        frame[DRAFT_COLUMNS[kind]].round(1).to_csv(path, index_label="player_id")
        paths.append(path)
    curve.round(2).to_csv(Path("data/model/age_curve.csv"), index_label="age")
    log.info("ranked %d players for %d (%d teams, lineup %s)", len(red), season, league.teams, league.starters)
    return paths
