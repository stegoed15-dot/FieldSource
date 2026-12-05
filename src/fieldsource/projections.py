"""Weekly projected fantasy scores.

For each player:

    blend   = w_season * season average + w_form * last-k-games average + w_base * last season average
    proj    = blend * matchup ** alpha

Season weight is scaled down early in a season (few games), and any missing piece's
weight moves to the pieces that exist. Games under MIN_TOG % time on ground (subs,
injuries) are left out of averages. The matchup factor is how many points the opponent
concedes to the player's position compared with the league average, shrunk toward 1
when there are few games to judge.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from .players import primary_position
from .scoring import fantasy_points

MIN_TOG = 50
MATCHUP_GAMES = 10      # opponent's recent games used for the matchup factor
MATCHUP_SHRINK = 6      # games of evidence needed to trust the factor half-way
SEASON_SHRINK = 2       # season average gets n / (n + SEASON_SHRINK) of its weight


@dataclass(frozen=True)
class Weights:
    season: float = 0.45
    form: float = 0.35
    base: float = 0.20
    form_games: int = 4
    alpha: float = 1.0


def prepare(stats: pd.DataFrame, positions: pd.DataFrame | None = None) -> pd.DataFrame:
    """Add points, a game order key and each player's primary position."""
    df = stats.copy()
    df["points"] = fantasy_points(df)
    df["order"] = df.season * 100 + df["round"]
    if positions is not None:
        df = df.merge(positions[["player_id", "positions"]], on="player_id", how="left")
    else:
        df["positions"] = pd.NA
    df["pos"] = primary_position(df.positions)
    return df


def _matchup(history: pd.DataFrame) -> pd.DataFrame:
    """Points conceded by each opponent to each position, relative to league average."""
    h = history[history.tog_pct.fillna(100) >= MIN_TOG]
    games = h[["opponent", "match_id", "order"]].drop_duplicates()
    recent = games.sort_values("order").groupby("opponent").tail(MATCHUP_GAMES)
    h = h[h.match_id.isin(recent.match_id)]
    league = h.groupby("pos").points.mean().rename("league")
    conc = h.groupby(["opponent", "pos"]).agg(conceded=("points", "mean"), n=("match_id", "nunique"))
    conc = conc.join(league, on="pos")
    raw = conc.conceded / conc.league
    conc["factor"] = 1 + (raw - 1) * conc.n / (conc.n + MATCHUP_SHRINK)
    return conc[["factor"]].reset_index()


def features(df: pd.DataFrame, season: int, rnd: int, form_games=(3, 4, 5)) -> pd.DataFrame:
    """Per-player inputs for projecting (season, rnd) from games before it."""
    order = season * 100 + rnd
    hist = df[df.order < order]
    played = hist[hist.tog_pct.fillna(100) >= MIN_TOG].sort_values("order")
    g = played.groupby("player_id").points
    out = pd.DataFrame({
        "season_avg": played[played.season == season].groupby("player_id").points.mean(),
        "season_n": played[played.season == season].groupby("player_id").points.size(),
        "base_avg": played[played.season == season - 1].groupby("player_id").points.mean(),
        "sd": g.apply(lambda p: p.tail(15).std()),
    })
    for k in form_games:
        out[f"form{k}"] = g.apply(lambda p, k=k: p.tail(k).mean())
    out["season_n"] = out.season_n.fillna(0)
    info = hist.sort_values("order").groupby("player_id").tail(1).set_index("player_id")
    out = out.join(info[["given_name", "surname", "team", "positions", "pos"]])
    out.attrs["matchup"] = _matchup(hist)
    return out


def combine(feat: pd.DataFrame, opponents: pd.Series, w: Weights) -> pd.DataFrame:
    """Turn features into projections. `opponents` maps player_id -> opponent this round."""
    f = feat.copy()
    f["opponent"] = opponents.reindex(f.index)
    parts = {
        "season_avg": w.season * f.season_n / (f.season_n + SEASON_SHRINK),
        f"form{w.form_games}": pd.Series(w.form, index=f.index),
        "base_avg": pd.Series(w.base, index=f.index),
    }
    num = pd.Series(0.0, index=f.index)
    den = pd.Series(0.0, index=f.index)
    for col, wt in parts.items():
        ok = f[col].notna()
        num += np.where(ok, f[col].fillna(0) * wt, 0)
        den += np.where(ok, wt, 0)
    f["blend"] = num / den.replace(0, np.nan)
    m = feat.attrs["matchup"]
    f = f.reset_index().merge(m, on=["opponent", "pos"], how="left").set_index("player_id")
    f["matchup"] = f.factor.fillna(1.0)
    f["proj"] = f.blend * f.matchup ** w.alpha
    sd = f.sd.fillna(f.sd.median())
    f["low"] = f.proj - 0.67 * sd
    f["high"] = f.proj + 0.67 * sd
    return f.drop(columns="factor")


def rank(proj: pd.DataFrame) -> pd.DataFrame:
    """Overall rank plus a rank within each position the player is eligible for."""
    p = proj.dropna(subset=["proj"]).sort_values("proj", ascending=False).copy()
    p["rank"] = np.arange(1, len(p) + 1)
    for pos in ("DEF", "MID", "RUC", "FWD"):
        elig = p.positions.fillna("").str.split("/").apply(lambda xs, pos=pos: pos in xs)
        p[f"rank_{pos}"] = pd.NA
        p.loc[elig, f"rank_{pos}"] = np.arange(1, elig.sum() + 1)
    return p


def round_opponents(matches: pd.DataFrame, season: int, rnd: int) -> dict[str, str]:
    m = matches[(matches.season == season) & (matches["round"] == rnd)]
    out = dict(zip(m.home_team, m.away_team))
    out.update(zip(m.away_team, m.home_team))
    return out


def project_round(df: pd.DataFrame, matches: pd.DataFrame, season: int, rnd: int,
                  w: Weights = Weights(), squad: pd.Index | None = None,
                  current_team: pd.Series | None = None) -> pd.DataFrame:
    """Projected scores for an upcoming round.

    `squad` limits the list to these player_ids (for example the named teams). By default
    it is everyone who played in the last season on record. `current_team` (player_id ->
    club) overrides each player's last club, for players who changed clubs.
    """
    feat = features(df, season, rnd, form_games=(w.form_games,))
    if squad is None:
        last_season = df[df.order < season * 100 + rnd].season.max()
        squad = df[df.season == last_season].player_id.unique()
    feat = feat[feat.index.isin(squad)].copy()
    if current_team is not None:
        moved = current_team.reindex(feat.index)
        feat["team"] = moved.fillna(feat.team)
    opp = feat.team.map(round_opponents(matches, season, rnd))
    proj = combine(feat, opp, w)
    return rank(proj[proj.opponent.notna()])  # drops teams with a bye
