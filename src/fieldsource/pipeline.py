"""Pull fixtures, results and player stats, and store them as CSV files under data/.

CSV keeps the data readable on GitHub and easy to diff week to week. The website phase
will load these files into the hosted database.
"""
from __future__ import annotations

import logging
import sqlite3
from pathlib import Path

import pandas as pd

from . import afl, fantasy, squiggle
from .http import session
from .scoring import fantasy_points

log = logging.getLogger(__name__)

DATA = Path("data")


def _path(kind: str, name: str) -> Path:
    p = DATA / kind / name
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


def update_fixture(year: int, s) -> pd.DataFrame:
    games = squiggle.fetch_games(year, s)
    games.to_csv(_path("fixtures", f"games_{year}.csv"), index=False)
    log.info("fixture %s: %d games", year, len(games))
    return games


def update_matches(year: int, s) -> pd.DataFrame:
    matches = afl.fetch_matches(year, s)
    if not matches.empty:
        matches.to_csv(_path("matches", f"matches_{year}.csv"), index=False)
    return matches


def update_player_stats(year: int, s, limit: int | None = None) -> pd.DataFrame:
    """Add stats for every finished match of `year` not already stored."""
    matches = afl.fetch_matches(year, s)
    matches.to_csv(_path("matches", f"matches_{year}.csv"), index=False)

    out = _path("player_stats", f"player_stats_{year}.csv")
    existing = pd.read_csv(out) if out.exists() else pd.DataFrame(columns=afl.PLAYER_STAT_COLUMNS)
    have = set(existing["match_id"].astype(str))
    todo = matches[(matches["status"] == "CONCLUDED") & ~matches["match_id"].astype(str).isin(have)]
    if limit is not None:
        todo = todo.head(limit)
    log.info("stats %s: %d matches stored, %d to fetch", year, len(have), len(todo))
    if todo.empty:
        return existing

    tok = afl.token(s)
    new = []
    for match in todo.to_dict("records"):
        try:
            new.append(afl.fetch_player_stats(match, tok, s))
        except Exception as exc:  # keep going; the next run retries this match
            log.warning("skipped %s: %s", match["match_id"], exc)
    frames = [f for f in [existing, *new] if not f.empty]
    stats = pd.concat(frames, ignore_index=True) if frames else existing
    stats = stats.sort_values(["round", "match_id", "team", "surname"]).reset_index(drop=True)
    stats.to_csv(out, index=False)
    return stats


def update_player_details(year: int, s) -> pd.DataFrame:
    """Club lists for `year`: date of birth and draft details for every listed player."""
    details = afl.fetch_player_details(year, s)
    if not details.empty:
        details.to_csv(_path("player_details", f"player_details_{year}.csv"), index=False)
    log.info("player details %s: %d players", year, len(details))
    return details


def update_players(s) -> pd.DataFrame | None:
    try:
        players = fantasy.fetch_players(s)
    except Exception as exc:
        log.warning("AFL Fantasy player list unavailable: %s", exc)
        return None
    players.to_csv(_path("players", "fantasy_players.csv"), index=False)
    log.info("fantasy players: %d", len(players))
    return players


def check_scoring(stats: pd.DataFrame) -> float:
    """Share of player games where our standard scoring matches the AFL's own fantasy points."""
    known = stats.dropna(subset=["afl_fantasy_points"])
    if known.empty:
        return float("nan")
    return float((fantasy_points(known) == known["afl_fantasy_points"]).mean())


def load(kind: str) -> pd.DataFrame:
    files = sorted((DATA / kind).glob("*.csv"))
    return pd.concat([pd.read_csv(f) for f in files], ignore_index=True) if files else pd.DataFrame()


def next_round(matches: pd.DataFrame) -> tuple[int, int]:
    """The first round, in season order, that has a match not yet played."""
    todo = matches[matches.status != "CONCLUDED"].sort_values(["season", "round"])
    if todo.empty:
        last = matches.sort_values(["season", "round"]).iloc[-1]
        return int(last.season), int(last["round"]) + 1
    return int(todo.iloc[0].season), int(todo.iloc[0]["round"])


def build_sqlite(db_path: Path = DATA / "fieldsource.db") -> Path:
    """Load every CSV under data/ into one SQLite file for local querying."""
    with sqlite3.connect(db_path) as con:
        for kind, table in (("fixtures", "games"), ("matches", "matches"),
                            ("player_stats", "player_stats"), ("players", "fantasy_players")):
            files = sorted((DATA / kind).glob("*.csv"))
            if files:
                pd.concat([pd.read_csv(f) for f in files]).to_sql(table, con, if_exists="replace", index=False)
    return db_path


def run(stats_seasons: list[int], fixture_seasons: list[int], limit: int | None = None) -> None:
    s = session()
    for year in fixture_seasons:
        try:
            update_fixture(year, s)
        except Exception as exc:  # keep the stored fixture; player stats still update
            log.warning("Squiggle fixture %s unavailable (%s). Set FIELDSOURCE_CONTACT so Squiggle "
                        "can identify this bot.", year, exc)
        if year not in stats_seasons:
            update_matches(year, s)
    for year in stats_seasons:
        stats = update_player_stats(year, s, limit)
        if not stats.empty:
            log.info("stats %s: %d player games, standard scoring matches AFL points in %.1f%%",
                     year, len(stats), 100 * check_scoring(stats))
    update_players(s)


def history(stats_seasons: list[int], details_seasons: list[int]) -> None:
    """Backfill player stats for older seasons and club lists (dob, draft details)."""
    s = session()
    for year in stats_seasons:
        stats = update_player_stats(year, s)
        log.info("stats %s: %d player games", year, len(stats))
    for year in details_seasons:
        try:
            update_player_details(year, s)
        except Exception as exc:  # a season the API doesn't have yet
            log.warning("player details %s unavailable: %s", year, exc)
