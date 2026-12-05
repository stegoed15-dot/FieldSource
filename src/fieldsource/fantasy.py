"""AFL Fantasy player list: fantasy positions (DEF, MID, RUC, FWD) and player details.

Positions drive the per-position rankings. The list for a new season usually appears
in February, once AFL Fantasy opens.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from .http import get_json, session

PLAYERS_URL = "https://fantasy.afl.com.au/data/afl/players.json"
POSITION_CODES = {1: "DEF", 2: "MID", 3: "RUC", 4: "FWD"}
PLAYER_COLUMNS = ["fantasy_id", "first_name", "last_name", "squad_id", "positions", "dob", "cost"]


def parse_players(payload) -> pd.DataFrame:
    players = payload if isinstance(payload, list) else payload.get("players", [])
    rows = []
    for p in players:
        codes = p.get("positions") or []
        rows.append({
            "fantasy_id": p.get("id"),
            "first_name": p.get("first_name"),
            "last_name": p.get("last_name"),
            "squad_id": p.get("squad_id"),
            "positions": "/".join(POSITION_CODES.get(c, str(c)) for c in codes),
            "dob": p.get("dob"),
            "cost": p.get("cost"),
        })
    return pd.DataFrame(rows, columns=PLAYER_COLUMNS)


def fetch_players(s=None) -> pd.DataFrame:
    s = s or session()
    return parse_players(get_json(s, PLAYERS_URL))


# Pre-season position lists, published by the AFL (Champion Data) before the new Fantasy
# game opens: data/positions/<season>.csv with columns club, name, positions.
POSITIONS_DIR = Path(__file__).resolve().parents[2] / "data" / "positions"
# Official list spelling -> AFL Fantasy player list spelling, where they differ.
NAME_ALIASES = {"alix tauru": "alixzander tauru", "callum brown": "callum m brown", "tom sims": "thomas sims"}


def season_positions(season: int, directory: Path = POSITIONS_DIR) -> pd.DataFrame | None:
    path = directory / f"{season}.csv"
    if not path.exists():
        return None
    df = pd.read_csv(path)
    df["positions"] = df.positions.str.replace("RUCK", "RUC")
    return df


def _merge_order(old: str, new: str) -> str:
    """New positions, keeping the old order for positions a player keeps (the first one is
    treated as the main position) and adding gained ones after."""
    old_list = [p for p in str(old or "").split("/") if p]
    new_list = new.split("/")
    kept = [p for p in old_list if p in new_list]
    return "/".join(kept + [p for p in new_list if p not in kept])


def apply_season_positions(players: pd.DataFrame, official: pd.DataFrame) -> pd.DataFrame:
    """Swap in a new season's official positions and clubs before the Fantasy game's own list
    has them. Players missing from the official list (retired, delisted) are dropped."""
    from .players import _norm

    off = official.copy()
    off["key"] = off.name.map(_norm).replace(NAME_ALIASES)
    fp = players.copy()
    fp["key"] = (fp.first_name.map(_norm) + " " + fp.last_name.map(_norm)).str.strip()
    # Two players can share a name (two Max Kings); give each his own row by club order.
    off["n"] = off.groupby("key").cumcount()
    fp["n"] = fp.groupby("key").cumcount()
    out = fp.merge(off[["key", "n", "club", "positions"]], on=["key", "n"], how="inner",
                   suffixes=("_old", ""))
    out["positions"] = [_merge_order(o, n) for o, n in zip(out.positions_old, out.positions)]
    # New club: map each club name to the squad_id most of its listed players already carry.
    club_squad = out.groupby("club").squad_id.agg(lambda s: s.value_counts().index[0])
    out["squad_id"] = out.club.map(club_squad).fillna(out.squad_id).astype(players.squad_id.dtype)
    return out[PLAYER_COLUMNS].reset_index(drop=True)
