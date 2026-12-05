"""Pre-season draft rankings: redraft (this season only) and keeper (this season and the
next four, so younger players rise). Both assume every team drafts from scratch.

Per-game projection for the coming season
    weighted average of the last three seasons (0.6 / 0.25 / 0.15, each weighted by games
    played), pulled toward a typical player's average when there are few games, then
    moved by the age curve for one year of development or decline.

Season total = per-game projection x expected games.

Value = season total minus the replacement level at the player's best position:
replacement is the best player left once every team has filled its starting lineup.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from .projections import MIN_TOG

SEASON_WEIGHTS = (0.6, 0.25, 0.15)     # last season, two ago, three ago
PRIOR_GAMES = 6                        # games of evidence that count as much as the prior
FULL_SEASON = 23                       # home-and-away games per team
KEEPER_DISCOUNT = (1.0, 0.85, 0.7, 0.55, 0.4)   # this season and the four after
# Chance a player is still playing a full season the following year, by age. An assumption
# (retired players drop out of our data, so it can't be learned from it): no drop-off to 29,
# then increasingly likely to retire or lose their spot.
STAY_ON = {30: 0.95, 31: 0.92, 32: 0.88, 33: 0.82, 34: 0.75, 35: 0.65, 36: 0.55, 37: 0.45}
POSITIONS = ("DEF", "MID", "RUC", "FWD")


@dataclass
class League:
    teams: int = 10
    starters: dict = field(default_factory=lambda: {"DEF": 6, "MID": 8, "RUC": 2, "FWD": 6})


def ages(dob: pd.Series, season: int) -> pd.Series:
    """Age on 1 March of `season`, in years."""
    start = pd.Timestamp(f"{season}-03-01")
    return (start - pd.to_datetime(dob, errors="coerce")).dt.days / 365.25


def season_table(df: pd.DataFrame) -> pd.DataFrame:
    """Per player per season: games played and average points (games under MIN_TOG left out)."""
    full = df[df.tog_pct.fillna(100) >= MIN_TOG]
    return (full.groupby(["player_id", "season"])
                .agg(games=("points", "size"), avg=("points", "mean"))
                .reset_index())


def age_curve(table: pd.DataFrame, dob: pd.Series, min_games: int = 8) -> pd.Series:
    """Average change in points per game from one season to the next, by age.

    Learned from players with `min_games` or more in both seasons, smoothed across
    neighbouring ages and shrunk toward zero where there are few players.
    """
    t = table[table.games >= min_games].copy()
    start = pd.to_datetime(t.season.astype(str) + "-03-01")
    t["age"] = (start - pd.to_datetime(t.player_id.map(dob), errors="coerce")).dt.days / 365.25
    nxt = t[["player_id", "season", "avg"]].assign(season=lambda x: x.season - 1)
    pairs = t.merge(nxt, on=["player_id", "season"], suffixes=("", "_next")).dropna(subset=["age"])
    pairs["delta"] = pairs.avg_next - pairs.avg
    pairs["age_bin"] = pairs.age.round().clip(18, 34).astype(int)
    by = pairs.groupby("age_bin").delta.agg(["mean", "size"]).reindex(range(18, 35))
    by["mean"] = by["mean"].fillna(0)
    by["size"] = by["size"].fillna(0)
    smooth = by["mean"].rolling(3, center=True, min_periods=1).mean()
    n = by["size"].rolling(3, center=True, min_periods=1).sum()
    return (smooth * n / (n + 30)).rename("delta")


def project_season(table: pd.DataFrame, season: int, curve: pd.Series, age: pd.Series) -> pd.DataFrame:
    """Per-game and games-played projection for `season` from the three seasons before it."""
    prior_avg = table[table.season == season - 1].avg.median()
    rows = {}
    for i, wt in enumerate(SEASON_WEIGHTS, start=1):
        s = table[table.season == season - i].set_index("player_id")
        rows[i] = s
    ids = pd.Index(sorted(set().union(*[r.index for r in rows.values()])))
    num = pd.Series(0.0, index=ids)
    den = pd.Series(0.0, index=ids)
    for i, wt in enumerate(SEASON_WEIGHTS, start=1):
        s = rows[i].reindex(ids)
        num += (s.avg * s.games * wt).fillna(0)
        den += (s.games * wt).fillna(0)
    evidence = den
    blended = (num + prior_avg * PRIOR_GAMES * 0.3) / (evidence + PRIOR_GAMES * 0.3)
    out = pd.DataFrame({"base_avg": blended})
    out["age"] = age.reindex(ids)
    bump = out.age.round().clip(18, 34).map(curve).fillna(0)
    out["proj_avg"] = out.base_avg + bump
    last = rows[1].reindex(ids).games.fillna(0)
    prev = rows[2].reindex(ids).games.fillna(0)
    played = (0.65 * last + 0.35 * prev)
    out["proj_games"] = (played * 0.8 + 18 * 0.2).clip(upper=FULL_SEASON).round(1)
    out["last_season_avg"] = rows[1].reindex(ids).avg
    out["last_season_games"] = last
    return out


def replacement(points: pd.Series, positions: pd.Series, league: League) -> dict[str, float]:
    """Fill every team's starting lineup with the best players, then return the best
    leftover score at each position."""
    open_slots = {p: league.teams * n for p, n in league.starters.items()}
    taken = set()
    for pid in points.sort_values(ascending=False).index:
        elig = [p for p in str(positions.get(pid, "")).split("/") if open_slots.get(p, 0) > 0]
        if elig:
            # use the slot that is scarcest relative to demand
            slot = min(elig, key=lambda p: open_slots[p] / league.starters[p])
            open_slots[slot] -= 1
            taken.add(pid)
        if not any(open_slots.values()):
            break
    left = points.drop(index=list(taken))
    out = {}
    for pos in POSITIONS:
        elig = left[positions.reindex(left.index).fillna("").str.split("/").apply(lambda xs, pos=pos: pos in xs)]
        out[pos] = float(elig.max()) if len(elig) else 0.0
    return out


def value_over_replacement(points: pd.Series, positions: pd.Series, repl: dict[str, float]) -> pd.Series:
    def best(pid):
        pos = [p for p in str(positions.get(pid, "")).split("/") if p in repl]
        return min((repl[p] for p in pos), default=max(repl.values()))
    return points - points.index.map(best).astype(float)


def position_ranks(frame: pd.DataFrame, by: str) -> pd.DataFrame:
    f = frame.sort_values(by, ascending=False).copy()
    f["rank"] = np.arange(1, len(f) + 1)
    for pos in POSITIONS:
        elig = f.positions.fillna("").str.split("/").apply(lambda xs, pos=pos: pos in xs)
        f[f"rank_{pos}"] = pd.NA
        f.loc[elig, f"rank_{pos}"] = np.arange(1, elig.sum() + 1)
    return f


def rankings(df: pd.DataFrame, linked: pd.DataFrame, season: int, league: League = League()):
    """Redraft and keeper rankings for `season`. Returns (redraft, keeper, age_curve)."""
    table = season_table(df)
    on_list = linked[linked.positions.notna()].set_index("player_id")
    dob = on_list.dob
    curve = age_curve(table, dob)

    years = []
    for k in range(len(KEEPER_DISCOUNT)):
        age_k = ages(dob, season + k)
        if k == 0:
            proj = project_season(table, season, curve, age_k)
        else:
            # carry the previous year's projection forward one more year of ageing
            prev = years[-1]
            proj = prev.copy()
            proj["age"] = age_k.reindex(prev.index)
            proj["proj_avg"] = prev.proj_avg + proj.age.round().clip(18, 34).map(curve).fillna(0)
        proj = proj[proj.index.isin(on_list.index)]
        proj["total"] = proj.proj_avg * proj.proj_games
        years.append(proj)

    info = on_list[["positions", "current_team"]].rename(columns={"current_team": "team"})
    names = df.sort_values("order").groupby("player_id").tail(1).set_index("player_id")[["given_name", "surname"]]

    y1 = years[0]
    repl = replacement(y1.total, info.positions, league)
    red = y1.join(info).join(names)
    red["value"] = value_over_replacement(red.total, red.positions, repl)
    red = position_ranks(red, "value")

    keep = y1[["age", "proj_games"]].join(info).join(names)
    keep["value"] = 0.0
    still_playing = pd.Series(1.0, index=keep.index)
    for k, (proj, disc) in enumerate(zip(years, KEEPER_DISCOUNT)):
        if k > 0:
            age_before = years[k - 1].age.reindex(keep.index).round()
            stay = age_before.map(STAY_ON)
            still_playing *= stay.fillna(pd.Series(np.where(age_before > 37, 0.35, 1.0), index=stay.index))
        keep[f"y{k + 1}_avg"] = proj.proj_avg
        vor = value_over_replacement(proj.total, info.positions, repl).reindex(keep.index)
        # a player who has retired is worth nothing, not a negative amount
        keep["value"] += disc * still_playing * vor.clip(lower=0)
    keep = position_ranks(keep, "value")
    return red, keep, curve
