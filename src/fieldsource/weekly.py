"""Glue between stored data and the weekly projection model."""
from __future__ import annotations

import json
import logging
from pathlib import Path

import pandas as pd

from . import backtest, pipeline
from .players import link_fantasy
from .projections import Weights, prepare, project_round

log = logging.getLogger(__name__)
WEIGHTS_FILE = Path("data/model/weekly_weights.json")
OUTPUT_COLUMNS = ["rank", "given_name", "surname", "team", "opponent", "positions", "proj", "low", "high",
                  "rank_DEF", "rank_MID", "rank_RUC", "rank_FWD", "season_avg", "season_n", "matchup"]


def load_prepared() -> tuple[pd.DataFrame, pd.DataFrame]:
    stats = pipeline.load("player_stats")
    fantasy = pipeline.load("players")
    positions = link_fantasy(stats, fantasy) if not fantasy.empty else None
    if positions is not None:
        log.info("linked %d of %d players to fantasy positions",
                 positions.positions.notna().sum(), stats.player_id.nunique())
    return prepare(stats, positions), pipeline.load("matches")


def saved_weights() -> Weights:
    if WEIGHTS_FILE.exists():
        return Weights(**json.loads(WEIGHTS_FILE.read_text())["weights"])
    return Weights()


def write_projection(season: int | None = None, rnd: int | None = None) -> Path:
    df, matches = load_prepared()
    if season is None or rnd is None:
        season, rnd = pipeline.next_round(matches)
    proj = project_round(df, matches, season, rnd, saved_weights())
    out = Path(f"data/projections/{season}_round_{rnd:02d}.csv")
    out.parent.mkdir(parents=True, exist_ok=True)
    proj[OUTPUT_COLUMNS].round(1).to_csv(out, index_label="player_id")
    log.info("projected %d players for %d round %d", len(proj), season, rnd)
    return out


def run_backtest(seasons: list[int]) -> pd.DataFrame:
    df, _ = load_prepared()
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
