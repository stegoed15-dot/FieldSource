"""Pre-season draft rankings: redraft (this season only) and keeper (this season and the
next four, so younger players rise). Both assume every team drafts from scratch.

How a player is valued (see README "Phase 3" for the plain-language version):

1. Points per game and games played for each coming season are predicted by models learned
   from past seasons (`fit_models`): the player's last three seasons (weighted toward the
   latest, and toward the end of last season), his age in the target season and how many
   AFL games he has played. A separate model learns how many games a player plays, so a
   star who missed half of last season with an injury is expected to play most of the next.
   For the keeper list there is one model per season ahead (1 to 5), and players who retire
   or are delisted count as playing no games, so the age decline is learned, not assumed.
2. Players with no AFL games (new draftees) get the average value of past players taken
   at a similar pick, in the same season after being drafted (tested on past drafts:
   counting the chance of a star more generously drafted them too early).
3. Value for a season = expected games x (points per game - replacement points per game at
   the player's best position). Games a player misses are filled from the bench at
   replacement level, not scored as zero. Replacement is the per-game level of the best
   player left once every team has filled its starting lineup and a share of its bench.
4. Redraft value = next season's value. Keeper value = the next five seasons' values
   (never below zero), weighted 1, 0.85, 0.7, 0.55, 0.4.

Only home-and-away games count (finals are not part of a fantasy season) and games under
50% time on ground are left out of averages (subs and injuries).
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from .projections import MIN_TOG

FULL_SEASON = 23                       # home-and-away games per team
SEASON_WEIGHTS = (0.6, 0.25, 0.15)     # last season, two ago, three ago (for the blend feature)
PRIOR_AVG, PRIOR_GAMES = 55.0, 4.0     # a typical fringe player, and how much it counts
LATE_GAMES = 8                         # "end of last season" form window
KEEPER_DISCOUNT = (1.0, 0.85, 0.7, 0.55, 0.4)   # this season and the four after
BENCH_SHARE = 0.4                      # bench players per starter counted in replacement depth
POSITIONS = ("DEF", "MID", "RUC", "FWD")
AGE_BINS = [0, 20.5, 21.5, 22.5, 23.5, 24.5, 26.5, 28.5, 30.5, 32.5, 99]
PICK_BINS = [0, 5, 10, 20, 35, 60, 999]


@dataclass
class League:
    teams: int = 10
    starters: dict = field(default_factory=lambda: {"DEF": 5, "MID": 7, "RUC": 1, "FWD": 5})
    bench_share: float = BENCH_SHARE


# --------------------------------------------------------------------------- data

def ages(dob: pd.Series, season: int) -> pd.Series:
    """Age on 1 March of `season`, in years."""
    start = pd.Timestamp(f"{season}-03-01")
    return (start - pd.to_datetime(dob, errors="coerce")).dt.days / 365.25


def home_and_away(df: pd.DataFrame) -> pd.DataFrame:
    """Drop finals: rounds from 20 on with four or fewer matches."""
    per = df.groupby(["season", "round"]).match_id.nunique()
    finals = set(per[(per <= 4) & (per.index.get_level_values("round") >= 20)].index)
    if not finals:
        return df
    keys = list(zip(df.season, df["round"]))
    return df[[k not in finals for k in keys]]


def season_table(df: pd.DataFrame) -> pd.DataFrame:
    """Per player per season (home and away): games, average, and average of the last
    LATE_GAMES games (games under MIN_TOG left out)."""
    ha = home_and_away(df)
    full = ha[ha.tog_pct.fillna(100) >= MIN_TOG]
    if "order" in full:
        full = full.sort_values("order")
    g = full.groupby(["player_id", "season"])
    t = g.agg(games=("points", "size"), avg=("points", "mean"))
    t["late"] = full.groupby(["player_id", "season"]).tail(LATE_GAMES).groupby(["player_id", "season"]).points.mean()
    t = t.reset_index()
    # 2020: 16-minute quarters and 17 rounds. Put it on a normal-season footing.
    covid = t.season == 2020
    t.loc[covid, ["avg", "late"]] *= 1.25
    t.loc[covid, "games"] = (t.loc[covid, "games"] * FULL_SEASON / 17).round()
    return t


def features(table: pd.DataFrame, ids, base: int, target: int, info: pd.DataFrame) -> pd.DataFrame:
    """Model inputs for predicting season `target` from seasons up to `base`."""
    ids = pd.Index(ids)
    out = pd.DataFrame(index=ids)
    by = {s: table[table.season == s].set_index("player_id") for s in (base, base - 1, base - 2)}
    num = pd.Series(PRIOR_AVG * PRIOR_GAMES, index=ids)
    den = pd.Series(PRIOR_GAMES, index=ids)
    for i, (s, wt) in enumerate(zip((base, base - 1, base - 2), SEASON_WEIGHTS), start=1):
        r = by[s].reindex(ids)
        out[f"g{i}"] = r.games.fillna(0)
        out[f"a{i}"] = r.avg
        num += (r.avg * r.games * wt).fillna(0)
        den += (r.games * wt).fillna(0)
    out["blend"] = num / den
    g1 = out.g1
    out["a1s"] = ((out.a1.fillna(0) * g1 + out.blend * 4) / (g1 + 4))
    late = by[base].reindex(ids).late
    lg = g1.clip(upper=LATE_GAMES)
    out["late_s"] = ((late.fillna(0) * lg + out.a1s * 4) / (lg + 4))
    career = table[table.season <= base].groupby("player_id").games.sum()
    out["career"] = career.reindex(ids).fillna(0)
    out["age"] = ages(info.dob.reindex(ids), target)
    pick = info.draft_pick.reindex(ids) if "draft_pick" in info else pd.Series(np.nan, index=ids)
    out["pick"] = pd.to_numeric(pick, errors="coerce")
    return out


def _age_dummies(age: pd.Series) -> pd.DataFrame:
    a = age.fillna(25.5)
    cats = pd.cut(a, AGE_BINS, labels=False)
    return pd.get_dummies(cats).reindex(columns=range(len(AGE_BINS) - 1), fill_value=0).astype(float).add_prefix("age")


def design_ppg(f: pd.DataFrame) -> pd.DataFrame:
    d = _age_dummies(f.age)
    # smooth ramps, so a birthday doesn't change a projection in one jump
    young = ((25.5 - f.age.fillna(26)) / 6).clip(0, 1)
    old = ((f.age.fillna(26) - 27.5) / 6).clip(0, 1)
    d["blend"] = f.blend
    d["a1s"] = f.a1s
    d["late_s"] = f.late_s
    d["blend_young"] = f.blend * young
    d["blend_old"] = f.blend * old
    d["log_career"] = np.log1p(f.career)
    d["log_career_young"] = np.log1p(f.career) * young
    return d


def design_games(f: pd.DataFrame) -> pd.DataFrame:
    d = _age_dummies(f.age)
    d["g1"] = f.g1 / FULL_SEASON
    d["g2"] = f.g2 / FULL_SEASON
    d["g3"] = f.g3 / FULL_SEASON
    d["blend"] = f.blend / 100
    d["a1s"] = f.a1s / 100
    d["log_career"] = np.log1p(f.career)
    return d


def _ridge(X: pd.DataFrame, y: pd.Series, w: pd.Series, lam: float = 1.0) -> pd.Series:
    Xv = X.to_numpy(float)
    W = np.sqrt(w.to_numpy(float))[:, None]
    A = Xv * W
    b = y.to_numpy(float) * W[:, 0]
    reg = lam * np.eye(Xv.shape[1])
    coef = np.linalg.solve(A.T @ A + reg, A.T @ b)
    return pd.Series(coef, index=X.columns)


# --------------------------------------------------------------------------- models

@dataclass
class Models:
    ppg: dict            # horizon -> coefficients
    games: dict          # horizon -> coefficients
    rookie: pd.DataFrame  # (pick bin, years since draft) -> ppg, games
    rookie_outcomes: pd.DataFrame | None = None  # every past draftee season: bin, k, games, avg


def training_rows(table, info, lists, horizon, last_season):
    """Rows of (features at base, outcome at base + horizon) for every base season where the
    outcome is known. The player must have played in the base season or the one before,
    and be on a club list in the first season after base (when list data is available)."""
    rows = []
    seasons = sorted(table.season.unique())
    for base in seasons:
        target = base + horizon
        if target > last_season or base < seasons[0] + 2:
            continue
        recent = table[table.season.isin([base, base - 1])].player_id.unique()
        first = base + 1
        if lists is not None and first in lists:
            recent = [p for p in recent if p in lists[first]]
        f = features(table, recent, base, target, info)
        out = table[table.season == target].set_index("player_id").reindex(f.index)
        f["y_games"] = out.games.fillna(0)
        f["y_avg"] = out.avg
        f["base"] = base
        rows.append(f)
    return pd.concat(rows) if rows else pd.DataFrame()


def rookie_table(table, info, last_season, max_horizon=5):
    """Typical points per game and games for players by draft pick and years since drafted,
    from players drafted in seasons we have full data for. Also returns every individual
    outcome (bin, k, games, avg) for valuing draftees."""
    if "draft_year" not in info or info.draft_year.isna().all():
        return pd.DataFrame(), None
    i = info.dropna(subset=["draft_year"]).copy()
    i["draft_year"] = pd.to_numeric(i.draft_year, errors="coerce")
    first = table.season.min()
    i = i[(i.draft_year >= first) & (i.draft_year <= last_season - 1)]
    i["bin"] = pd.cut(pd.to_numeric(i.draft_pick, errors="coerce").fillna(999), PICK_BINS, labels=False)
    rows = []
    t = table.set_index(["player_id", "season"])
    for pid, r in i.iterrows():
        for k in range(1, max_horizon + 1):
            s = int(r.draft_year) + k
            if s > last_season:
                break
            if (pid, s) in t.index:
                rec = t.loc[(pid, s)]
                rows.append((r.bin, k, rec.games, rec.avg))
            else:
                rows.append((r.bin, k, 0.0, np.nan))
    d = pd.DataFrame(rows, columns=["bin", "k", "games", "avg"])
    if d.empty:
        return d, None
    agg = d.groupby(["bin", "k"]).agg(
        games=("games", "mean"),
        avg=("avg", lambda s: np.average(s.dropna(), weights=d.loc[s.dropna().index, "games"]) if s.notna().any() else np.nan),
        n=("games", "size"))
    return agg, d


def _horizon_terms(d: pd.DataFrame, f: pd.DataFrame, h) -> pd.DataFrame:
    """Extra terms for the pooled multi-season model: how far ahead, and how much less the
    player's recent scoring tells us the further ahead we look."""
    h = pd.Series(h, index=f.index, dtype=float)
    d = d.copy()
    d["h"] = h - 2
    d["h_blend"] = (h - 2) * f.blend / 100
    d["h_g1"] = (h - 2) * f.g1 / FULL_SEASON
    return d


def fit_models(table, info, lists, last_season, horizons=5) -> Models:
    """One model for next season (points per game and games), and one pooled model for
    two to five seasons ahead (age effects shared, so they move smoothly year to year)."""
    ppg, games = {}, {}
    rows = {h: training_rows(table, info, lists, h, last_season) for h in range(1, horizons + 1)}
    r1 = rows[1]
    played = r1[r1.y_games >= 3]
    ppg[1] = _ridge(design_ppg(played), played.y_avg, played.y_games.clip(upper=FULL_SEASON))
    games[1] = _ridge(design_games(r1), r1.y_games, pd.Series(1.0, index=r1.index))
    later = [r.assign(h=h) for h, r in rows.items() if h > 1 and not r.empty]
    if later:
        rl = pd.concat(later)
        pl = rl[rl.y_games >= 3]
        ppg["later"] = _ridge(_horizon_terms(design_ppg(pl), pl, pl.h), pl.y_avg,
                              pl.y_games.clip(upper=FULL_SEASON), lam=5.0)
        games["later"] = _ridge(_horizon_terms(design_games(rl), rl, rl.h), rl.y_games,
                                pd.Series(1.0, index=rl.index), lam=5.0)
    rook, outcomes = rookie_table(table, info, last_season, horizons)
    return Models(ppg, games, rook, outcomes)


def predict(models: Models, f: pd.DataFrame, h: int) -> pd.DataFrame:
    if h == 1 or "later" not in models.ppg:
        p = design_ppg(f) @ models.ppg[1]
        g = design_games(f) @ models.games[1]
    else:
        p = _horizon_terms(design_ppg(f), f, h) @ models.ppg["later"]
        g = _horizon_terms(design_games(f), f, h) @ models.games["later"]
    return pd.DataFrame({"proj_avg": p, "proj_games": g.clip(0, FULL_SEASON)})


def predict_rookies(models: Models, picks: pd.Series, h: int) -> pd.DataFrame:
    """Draftees with no games: typical outcome for their pick range, h seasons after the draft."""
    r = models.rookie
    bins = pd.cut(picks.fillna(999), PICK_BINS, labels=False)
    out = pd.DataFrame(index=picks.index, columns=["proj_avg", "proj_games"], dtype=float)
    if r is None or r.empty:
        return out.fillna({"proj_avg": 40.0, "proj_games": 0.0})
    for pid, b in bins.items():
        key = (b, min(h, r.index.get_level_values("k").max()))
        if key in r.index:
            out.loc[pid] = [r.loc[key, "avg"], r.loc[key, "games"]]
    return out.fillna({"proj_avg": 45.0, "proj_games": 1.0})


# --------------------------------------------------------------------------- value

def replacement(ppg: pd.Series, positions: pd.Series, league: League, games: pd.Series | None = None) -> dict[str, float]:
    """Per-game replacement level at each position: fill every team's starting lineup plus a
    share of its bench with the best per-game players (regulars only), each in the position
    that is scarcest, then return the best per-game score left at each position."""
    regular = ppg if games is None else ppg[games.reindex(ppg.index).fillna(0) >= 10]
    share = league.bench_share if isinstance(league.bench_share, dict) else {p: league.bench_share for p in league.starters}
    open_slots = {p: round(league.teams * n * (1 + share.get(p, BENCH_SHARE))) for p, n in league.starters.items()}
    need = dict(open_slots)
    taken = set()
    for pid in regular.sort_values(ascending=False).index:
        elig = [p for p in str(positions.get(pid, "")).split("/") if open_slots.get(p, 0) > 0]
        if elig:
            slot = min(elig, key=lambda p: open_slots[p] / max(need[p], 1))
            open_slots[slot] -= 1
            taken.add(pid)
        if not any(open_slots.values()):
            break
    left = regular.drop(index=list(taken))
    out = {}
    for pos in POSITIONS:
        elig = left[positions.reindex(left.index).fillna("").str.split("/").apply(lambda xs, pos=pos: pos in xs)]
        out[pos] = float(elig.max()) if len(elig) else 0.0
    return out


def best_replacement(positions: pd.Series, repl: dict[str, float]) -> pd.Series:
    def best(p):
        pos = [x for x in str(p or "").split("/") if x in repl]
        return min((repl[x] for x in pos), default=max(repl.values()))
    return positions.map(best).astype(float)


def value_over_replacement(points: pd.Series, positions: pd.Series, repl: dict[str, float]) -> pd.Series:
    """Points above the easiest replacement among a player's positions."""
    return points - best_replacement(positions.reindex(points.index), repl).values


def season_value(proj: pd.DataFrame, positions: pd.Series, repl: dict[str, float],
                 outcomes: pd.DataFrame | None = None) -> pd.Series:
    """Expected games x points per game above replacement.

    Draftees who haven't played are valued from what past players taken at a similar pick
    went on to do in the same season after the draft: the average of their games x points
    above replacement, where a season without games counts as zero."""
    per_game = value_over_replacement(proj.proj_avg, positions.reindex(proj.index), repl)
    value = proj.proj_games * per_game
    if outcomes is not None and "bin" in proj and proj.bin.notna().any():
        rl = best_replacement(positions.reindex(proj.index), repl)
        for pid in proj.index[proj.bin.notna()]:
            o = outcomes[(outcomes.bin == proj.at[pid, "bin"]) & (outcomes.k == min(int(proj.at[pid, "k"]), 5))]
            if len(o):
                v = o.games * (o.avg.fillna(rl[pid]) - rl[pid])
                value[pid] = max(float(v.mean()), 0.0)
    return value


def position_ranks(frame: pd.DataFrame, by: str) -> pd.DataFrame:
    f = frame.sort_values(by, ascending=False).copy()
    f["rank"] = np.arange(1, len(f) + 1)
    for pos in POSITIONS:
        elig = f.positions.fillna("").str.split("/").apply(lambda xs, pos=pos: pos in xs)
        f[f"rank_{pos}"] = pd.NA
        f.loc[elig, f"rank_{pos}"] = np.arange(1, elig.sum() + 1)
    return f


# --------------------------------------------------------------------------- rankings

def project_players(table, info, ids, season, models, horizons=5):
    """Per-season projections for `ids` for `season` .. season + horizons - 1."""
    base = season - 1
    has_games = set(table[table.season <= base].player_id)
    vets = [p for p in ids if p in has_games]
    rookies = [p for p in ids if p not in has_games]
    years = []
    for h in range(1, horizons + 1):
        target = base + h
        f = features(table, vets, base, target, info)
        pv = predict(models, f, h)
        pv["age"] = f.age
        pr = pd.DataFrame(index=pd.Index(rookies), columns=["proj_avg", "proj_games"], dtype=float)
        if rookies:
            dy = pd.to_numeric(info.draft_year.reindex(rookies), errors="coerce") if "draft_year" in info else pd.Series(np.nan, index=rookies)
            since = (target - dy.fillna(base)).clip(lower=1).astype(int)
            picks = pd.to_numeric(info.draft_pick.reindex(rookies), errors="coerce") if "draft_pick" in info else pd.Series(np.nan, index=rookies)
            for k in sorted(since.unique()):
                sel = since[since == k].index
                pr.loc[sel] = predict_rookies(models, picks.reindex(sel), int(k)).values
            pr["bin"] = pd.cut(picks.fillna(999), PICK_BINS, labels=False)
            pr["k"] = since
            pr["age"] = ages(info.dob.reindex(rookies), target)
        years.append(pd.concat([pv, pr]))
    return years


def rankings(df: pd.DataFrame, linked: pd.DataFrame, season: int, league: League = League(),
             details: pd.DataFrame | None = None):
    """Redraft and keeper rankings for `season`. Returns (redraft, keeper, models).

    `linked` lists the players to rank (with positions, dob, current_team); `details` is
    the club lists by season (dob and draft pick for every player, past and present)."""
    table = season_table(df)
    info, lists = player_info(linked, details)
    last = int(table.season.max())
    models = fit_models(table, info, lists, min(last, season - 1))

    on_list = linked[linked.positions.notna()].set_index("player_id")
    ids = list(on_list.index)
    years = project_players(table, info, ids, season, models)

    pos = on_list.positions
    y1 = years[0]
    repl = replacement(y1.proj_avg, pos, league, y1.proj_games)
    names = player_names(df, on_list)
    team = on_list.current_team.rename("team")

    red = y1.join(pos).join(team).join(names)
    unplayed = ~red.index.isin(table[table.season < season].player_id)
    red["draft_pick"] = info.draft_pick.reindex(red.index).where(unplayed)
    red["total"] = red.proj_avg * red.proj_games
    red["value"] = season_value(y1, pos, repl, models.rookie_outcomes).reindex(red.index)
    last_tab = table[table.season == season - 1].set_index("player_id")
    red["last_season_avg"] = last_tab.avg.reindex(red.index)
    red["last_season_games"] = last_tab.games.reindex(red.index).fillna(0)
    red = position_ranks(red, "value")

    keep = y1[["age", "proj_games"]].join(pos).join(team).join(names)
    keep["draft_pick"] = red.draft_pick.reindex(keep.index)
    keep["value"] = 0.0
    for k, (proj, disc) in enumerate(zip(years, KEEPER_DISCOUNT), start=1):
        keep[f"y{k}_avg"] = proj.proj_avg.reindex(keep.index)
        keep[f"y{k}_games"] = proj.proj_games.reindex(keep.index)
        keep["value"] += disc * season_value(proj, pos, repl, models.rookie_outcomes).reindex(keep.index).clip(lower=0)
    keep = position_ranks(keep, "value")
    return red, keep, models


def player_names(df, on_list):
    names = (df.sort_values("order").groupby("player_id").tail(1).set_index("player_id")[["given_name", "surname"]]
             if "order" in df else df.groupby("player_id").tail(1).set_index("player_id")[["given_name", "surname"]])
    extra = on_list[[c for c in ("given_name", "surname") if c in on_list]] if "given_name" in on_list else None
    if extra is not None:
        names = names.combine_first(extra)
    return names.reindex(on_list.index)


def player_info(linked: pd.DataFrame, details: pd.DataFrame | None):
    """dob and draft details per player (what `linked` says first, then the club lists),
    and the set of listed players for each season."""
    cols = ["dob", "draft_year", "draft_pick", "draft_type"]
    info = linked.set_index("player_id").reindex(columns=cols)
    info = info[~info.index.duplicated()]
    lists = None
    if details is not None and not details.empty:
        d = details.sort_values("season").groupby("player_id").tail(1).set_index("player_id")
        extra = d.reindex(columns=cols)
        extra["dob"] = pd.to_datetime(extra.dob, errors="coerce").dt.strftime("%Y-%m-%d")
        info = info.combine_first(extra)
        lists = {int(s): set(g.player_id) for s, g in details.groupby("season")}
    # Only national-draft style picks say how highly a player was rated; rookie-list and
    # mid-season picks are numbered separately, so they count as "no pick".
    national = info.draft_type.fillna("").astype(str).str.contains("National|Father|Academy|Next Gen", case=False)
    info["draft_pick"] = pd.to_numeric(info.draft_pick, errors="coerce").where(national)
    info["draft_year"] = pd.to_numeric(info.draft_year, errors="coerce")
    return info, lists


def describe(models: Models) -> pd.DataFrame:
    """The fitted model weights, for reference (data/model/draft_model.csv)."""
    rows = []
    for kind, table in (("points_per_game", models.ppg), ("games", models.games)):
        for horizon, coef in table.items():
            for term, w in coef.items():
                rows.append({"model": kind, "seasons_ahead": "1" if horizon == 1 else "2-5",
                             "term": term, "weight": round(float(w), 4)})
    return pd.DataFrame(rows)
