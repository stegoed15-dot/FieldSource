"""Link match-stat players (AFL ids) to the AFL Fantasy player list (positions, date of birth)."""
from __future__ import annotations

import re
import unicodedata

import pandas as pd


def _norm(name: str) -> str:
    name = unicodedata.normalize("NFKD", str(name)).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z ]", "", name.lower().replace("-", " ")).strip()


def link_fantasy(stats: pd.DataFrame, fantasy: pd.DataFrame) -> pd.DataFrame:
    """One row per AFL player_id with fantasy positions, dob and current club where matched.

    Players are matched by full name and, where two players share a name, by club. The
    club for each fantasy squad_id is learned from the players whose names are unique.
    """
    latest = (stats.sort_values(["season", "round"])
                   .groupby("player_id").tail(1)[["player_id", "given_name", "surname", "team", "season"]])
    latest["key"] = (latest.given_name.map(_norm) + " " + latest.surname.map(_norm)).str.strip()
    fp = fantasy.copy()
    fp["key"] = (fp.first_name.map(_norm) + " " + fp.last_name.map(_norm)).str.strip()

    unique_f = fp[~fp.key.duplicated(keep=False)]
    unique_s = latest[~latest.key.duplicated(keep=False)]
    first = unique_s.merge(unique_f, on="key")
    squad_team = (first.groupby("squad_id")["team"]
                       .agg(lambda t: t.value_counts().index[0]).to_dict())
    fp["team"] = fp.squad_id.map(squad_team)

    by_name = latest.merge(unique_f.drop(columns="team", errors="ignore")
                                    .merge(fp[["fantasy_id", "team"]], on="fantasy_id"),
                           on="key", how="left", suffixes=("", "_f"))
    dupes = fp[fp.key.duplicated(keep=False)]
    by_club = latest.merge(dupes, on=["key", "team"], how="inner")
    by_club["team_f"] = by_club["team"]
    # Two players years apart can share a name (an older, retired Sam Butler): the Fantasy
    # list means the one who played most recently.
    by_name = by_name.sort_values("season")
    older = by_name.fantasy_id.notna() & by_name.duplicated("fantasy_id", keep="last")
    by_name.loc[older, ["fantasy_id", "positions", "dob", "team_f"]] = pd.NA
    out = by_name.set_index("player_id")
    for col in ("fantasy_id", "positions", "dob", "team_f"):
        out.loc[by_club.player_id, col] = by_club.set_index("player_id")[col]
    out = out.reset_index().rename(columns={"team_f": "current_team"})
    return out[["player_id", "fantasy_id", "positions", "dob", "current_team"]]


def primary_position(positions: pd.Series) -> pd.Series:
    return positions.fillna("").str.split("/").str[0].replace("", "UNK")
