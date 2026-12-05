"""Backtest weekly projections against what players actually scored, and tune the weights."""
from __future__ import annotations

import itertools
import logging

import numpy as np
import pandas as pd

from .projections import MIN_TOG, Weights, combine, features

log = logging.getLogger(__name__)
FORM_GAMES = (3, 4, 5)


def collect(df: pd.DataFrame, seasons: list[int], first_round: int = 3) -> list[tuple]:
    """Features and actual scores for every round of the given seasons."""
    rounds = []
    for season in seasons:
        for rnd in sorted(df[df.season == season]["round"].unique()):
            if rnd < first_round:
                continue
            actual = df[(df.season == season) & (df["round"] == rnd) & (df.tog_pct.fillna(100) >= MIN_TOG)]
            # a rescheduled game can put a team in one round twice; keep each player's first
            actual = actual.drop_duplicates("player_id").set_index("player_id")
            feat = features(df, season, rnd, FORM_GAMES)
            feat = feat[feat.index.isin(actual.index)]
            rounds.append((season, rnd, feat, actual.opponent, actual.points))
    log.info("collected %d rounds", len(rounds))
    return rounds


def score(rounds: list[tuple], w: Weights) -> dict[str, float]:
    errs, corrs, n = [], [], 0
    for _, _, feat, opp, actual in rounds:
        p = combine(feat, opp, w).proj.dropna()
        a = actual.reindex(p.index)
        errs.append((p - a).abs().sum())
        n += len(p)
        corrs.append(p.rank().corr(a.rank()))
    return {"mae": sum(errs) / n, "rank_corr": float(np.nanmean(corrs)), "player_games": n}


def grid() -> list[Weights]:
    steps = np.round(np.arange(0, 1.01, 0.1), 2)
    out = []
    for ws, wf in itertools.product(steps, steps):
        wb = round(1 - ws - wf, 2)
        if wb < 0:
            continue
        for k in FORM_GAMES:
            for alpha in (0.0, 0.5, 1.0):
                out.append(Weights(ws, wf, wb, k, alpha))
    return out


def tune(rounds: list[tuple]) -> pd.DataFrame:
    rows = [{**w.__dict__, **score(rounds, w)} for w in grid()]
    return pd.DataFrame(rows).sort_values("mae").reset_index(drop=True)
