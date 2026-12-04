"""Fixtures and results from the Squiggle API (https://api.squiggle.com.au/).

Squiggle asks clients to cache results and keep request volume low, so we pull one
season of games per call and store it.
"""
from __future__ import annotations

import pandas as pd

from .http import get_json, session

BASE = "https://api.squiggle.com.au/"

GAME_COLUMNS = [
    "id", "year", "round", "roundname", "date", "tz", "unixtime", "venue",
    "hteam", "hteamid", "ateam", "ateamid", "hscore", "ascore", "complete", "is_final", "winner",
]


def parse_games(payload: dict) -> pd.DataFrame:
    games = pd.DataFrame(payload.get("games", []))
    if games.empty:
        return pd.DataFrame(columns=GAME_COLUMNS)
    for col in GAME_COLUMNS:
        if col not in games:
            games[col] = pd.NA
    return games[GAME_COLUMNS].sort_values(["round", "unixtime"]).reset_index(drop=True)


def fetch_games(year: int, s=None) -> pd.DataFrame:
    s = s or session()
    return parse_games(get_json(s, f"{BASE}?q=games;year={year}"))
