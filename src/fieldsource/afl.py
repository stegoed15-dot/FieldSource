"""Player match stats from the AFL website's public data endpoints.

These are the same endpoints the open-source fitzRoy package uses. They are not a
documented API, so parsing is defensive: nested JSON is flattened and each stat is
found by its field name wherever it sits.
"""
from __future__ import annotations

import pandas as pd

from .http import get_json, session

TOKEN_URL = "https://api.afl.com.au/cfs/afl/WMCTok"
COMPSEASONS_URL = "https://aflapi.afl.com.au/afl/v2/competitions/1/compseasons?pageSize=100"
MATCHES_URL = "https://aflapi.afl.com.au/afl/v2/matches?competitionId=1&compSeasonId={cs}&pageSize=1000"
PLAYER_STATS_URL = "https://api.afl.com.au/cfs/afl/playerStats/match/{match}"

# AFL field name -> our column name
STAT_FIELDS = {
    "kicks": "kicks",
    "handballs": "handballs",
    "disposals": "disposals",
    "marks": "marks",
    "tackles": "tackles",
    "hitouts": "hitouts",
    "goals": "goals",
    "behinds": "behinds",
    "freesFor": "frees_for",
    "freesAgainst": "frees_against",
    "contestedPossessions": "contested_possessions",
    "uncontestedPossessions": "uncontested_possessions",
    "contestedMarks": "contested_marks",
    "marksInside50": "marks_inside_50",
    "inside50s": "inside_50s",
    "rebound50s": "rebound_50s",
    "totalClearances": "clearances",
    "tacklesInside50": "tackles_inside_50",
    "intercepts": "intercepts",
    "metresGained": "metres_gained",
    "turnovers": "turnovers",
    "clangers": "clangers",
    "ratingPoints": "rating_points",
    "dreamTeamPoints": "afl_fantasy_points",
    "timeOnGroundPercentage": "tog_pct",
}
ID_FIELDS = {"playerId": "player_id", "givenName": "given_name", "surname": "surname", "teamId": "team_id"}

STAT_COLUMNS = list(STAT_FIELDS.values())
PLAYER_STAT_COLUMNS = [
    "season", "round", "match_id", "utc_start", "team", "opponent", "is_home",
    "player_id", "given_name", "surname", "team_id", *STAT_COLUMNS,
]


def _find(columns: list[str], field: str) -> str | None:
    """The flattened column whose last part is `field`, preferring the shallowest."""
    hits = [c for c in columns if c == field or c.endswith("." + field)]
    return min(hits, key=lambda c: c.count(".")) if hits else None


def token(s) -> str:
    resp = s.post(TOKEN_URL, timeout=30)
    resp.raise_for_status()
    return resp.json()["token"]


def comp_season_id(year: int, s) -> int | None:
    seasons = get_json(s, COMPSEASONS_URL).get("compSeasons", [])
    for cs in seasons:
        if str(cs.get("providerId", "")).startswith(f"CD_S{year}014") or str(cs.get("name", "")).startswith(str(year)):
            return cs["id"]
    return None


def parse_matches(payload: dict, season: int) -> pd.DataFrame:
    rows = []
    for m in payload.get("matches", []):
        rows.append({
            "season": season,
            "match_id": m.get("providerId"),
            "round": (m.get("round") or {}).get("roundNumber"),
            "utc_start": m.get("utcStartTime"),
            "status": m.get("status"),
            "venue": (m.get("venue") or {}).get("name"),
            "home_team": ((m.get("home") or {}).get("team") or {}).get("name"),
            "away_team": ((m.get("away") or {}).get("team") or {}).get("name"),
        })
    cols = ["season", "match_id", "round", "utc_start", "status", "venue", "home_team", "away_team"]
    return pd.DataFrame(rows, columns=cols)


def fetch_matches(year: int, s=None) -> pd.DataFrame:
    s = s or session()
    cs = comp_season_id(year, s)
    if cs is None:
        return parse_matches({}, year)
    return parse_matches(get_json(s, MATCHES_URL.format(cs=cs)), year)


def parse_player_stats(payload: dict, match: dict) -> pd.DataFrame:
    """Flatten one match's player stats into one row per player."""
    frames = []
    for side, is_home in (("homeTeamPlayerStats", True), ("awayTeamPlayerStats", False)):
        players = payload.get(side) or []
        if not players:
            continue
        flat = pd.json_normalize(players)
        cols = list(flat.columns)
        out = pd.DataFrame(index=flat.index)
        for field, name in {**ID_FIELDS, **STAT_FIELDS}.items():
            col = _find(cols, field)
            out[name] = flat[col] if col else pd.NA
        out["is_home"] = is_home
        out["team"] = match["home_team"] if is_home else match["away_team"]
        out["opponent"] = match["away_team"] if is_home else match["home_team"]
        frames.append(out)
    if not frames:
        return pd.DataFrame(columns=PLAYER_STAT_COLUMNS)
    df = pd.concat(frames, ignore_index=True)
    for key in ("season", "round", "match_id", "utc_start"):
        df[key] = match[key]
    for col in STAT_COLUMNS:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    return df[PLAYER_STAT_COLUMNS]


def fetch_player_stats(match: dict, tok: str, s=None) -> pd.DataFrame:
    s = s or session()
    payload = get_json(s, PLAYER_STATS_URL.format(match=match["match_id"]),
                       headers={"x-media-mis-token": tok})
    return parse_player_stats(payload, match)


TEAMS_URL = "https://aflapi.afl.com.au/afl/v2/teams?pageSize=100"
SQUAD_URL = "https://aflapi.afl.com.au/afl/v2/squads?teamId={team}&compSeasonId={cs}"
# AFL field name -> our column name, for each player on a club's list
DETAIL_FIELDS = {
    "providerId": "player_id", "firstName": "given_name", "surname": "surname",
    "dateOfBirth": "dob", "draftYear": "draft_year", "draftType": "draft_type",
    "draftPosition": "draft_pick", "debutYear": "debut_year", "heightInCm": "height_cm",
    "position": "afl_position", "recruitedFrom": "recruited_from",
}
DETAIL_COLUMNS = ["season", "team", *DETAIL_FIELDS.values()]


def parse_squad(payload: dict, season: int, team: str) -> pd.DataFrame:
    """One club's list for one season: id, date of birth, draft details."""
    squad = payload.get("squad") or payload
    players = squad.get("players") or []
    if not players:
        return pd.DataFrame(columns=DETAIL_COLUMNS)
    flat = pd.json_normalize(players)
    cols = list(flat.columns)
    out = pd.DataFrame(index=flat.index)
    for field, name in DETAIL_FIELDS.items():
        col = _find(cols, field)
        out[name] = flat[col] if col else pd.NA
    out["season"] = season
    out["team"] = team
    return out[DETAIL_COLUMNS]


def fetch_player_details(year: int, s=None) -> pd.DataFrame:
    """Every men's club list for `year` (the AFL API's squads, as fitzRoy reads them)."""
    s = s or session()
    cs = comp_season_id(year, s)
    if cs is None:
        return pd.DataFrame(columns=DETAIL_COLUMNS)
    teams = [t for t in get_json(s, TEAMS_URL).get("teams", [])
             if str(t.get("teamType", "MEN")).upper().startswith("MEN")]
    frames = []
    for t in teams:
        try:
            frames.append(parse_squad(get_json(s, SQUAD_URL.format(team=t["id"], cs=cs)), year, t.get("name")))
        except Exception:  # noqa: BLE001 - a club missing from one season is fine
            continue
    frames = [f for f in frames if not f.empty]
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=DETAIL_COLUMNS)
