"""AFL Fantasy player list: fantasy positions (DEF, MID, RUC, FWD) and player details.

Positions drive the per-position rankings. The list for a new season usually appears
in February, once AFL Fantasy opens.
"""
from __future__ import annotations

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
