"""Injury list and team selections, turned into a status for each player.

Sources (the same AFL website the stats come from):

- The AFL injury list page: one table per club with player, injury and estimated return,
  updated each Tuesday in season. Tables not updated in the last INJURY_MAX_AGE_DAYS are
  ignored, so last season's list doesn't mark anyone out over summer.
- Match rosters (the named teams), as used by the open-source fitzRoy package. A team
  counts as named once at least MIN_NAMED players appear for it.

Statuses, for the next round:

    named      in the named team
    sub        named as the substitute (usually plays part of a game)
    emergency  named as an emergency (only plays after a late change)
    out        team named without him, or on the injury list for longer than this week
    test       on the injury list as "Test" or "TBC" (team not named yet)
"""
from __future__ import annotations

import datetime as dt
import logging
import re

import pandas as pd

from .http import get_json, session
from .players import _norm

log = logging.getLogger(__name__)

INJURY_URLS = ("https://www.afl.com.au/matches/injury-list", "https://www.afl.com.au/news/injury-list")
ROSTER_URL = "https://api.afl.com.au/cfs/afl/matchRoster/full/{match}"
INJURY_MAX_AGE_DAYS = 21
MIN_NAMED = 22

# Projection multiplier for each status. Out and emergency score nothing unless a late
# change happens; a substitute usually plays well under half a game.
PROJECTION_FACTOR = {"out": 0.0, "emergency": 0.0, "sub": 0.35}

INJURY_COLUMNS = ["club", "player", "injury", "estimated_return", "updated"]
LINEUP_COLUMNS = ["season", "round", "match_id", "team", "player_id", "given_name", "surname", "position"]
STATUS_COLUMNS = ["player_id", "given_name", "surname", "team", "status", "detail", "injury_status", "injury",
                  "season", "round", "checked"]

# Club names as written on the AFL site, and nicknames, -> the team names in our data.
# Port Adelaide and North Melbourne come before Adelaide and Melbourne so they match first.
CLUBS = [
    ("port adelaide|power", "Port Adelaide"),
    ("north melbourne|kangaroos", "North Melbourne"),
    ("adelaide|crows", "Adelaide Crows"),
    ("brisbane|lions", "Brisbane Lions"),
    ("carlton|blues", "Carlton"),
    ("collingwood|magpies", "Collingwood"),
    ("essendon|bombers", "Essendon"),
    ("fremantle|dockers", "Fremantle"),
    ("geelong|cats", "Geelong Cats"),
    ("gold coast|suns", "Gold Coast SUNS"),
    ("gws|greater western sydney|giants", "GWS GIANTS"),
    ("hawthorn|hawks", "Hawthorn"),
    ("melbourne|demons", "Melbourne"),
    ("richmond|tigers", "Richmond"),
    ("st kilda|saints", "St Kilda"),
    ("sydney|swans", "Sydney Swans"),
    ("west coast|eagles", "West Coast Eagles"),
    ("western bulldogs|bulldogs|footscray", "Western Bulldogs"),
]


def club_name(text: str) -> str | None:
    t = " " + re.sub(r"[^a-z ]", " ", str(text).lower()) + " "
    for pattern, name in CLUBS:
        if any(f" {p} " in t for p in pattern.split("|")):
            return name
    return None


# ---------------------------------------------------------------- injury list

def _cells(row) -> list[str]:
    return [c.get_text(" ", strip=True) for c in row.find_all(["td", "th"])]


# The AFL page marks each club's table with a badge image whose file name carries a club
# code, for example "..._Straps-Badge-Refresh_BRIS_FA_v2-1x.jpg". Code prefix -> team name.
BADGE_RE = re.compile(r"Badge[A-Za-z-]*_([A-Z]{2,5})_")
BADGE_CODES = [
    ("ADEL", "Adelaide Crows"), ("ADE", "Adelaide Crows"), ("BRI", "Brisbane Lions"), ("BL", "Brisbane Lions"),
    ("CAR", "Carlton"), ("COL", "Collingwood"), ("ESS", "Essendon"), ("FRE", "Fremantle"),
    ("GEE", "Geelong Cats"), ("GCS", "Gold Coast SUNS"), ("GC", "Gold Coast SUNS"), ("GOLD", "Gold Coast SUNS"),
    ("GWS", "GWS GIANTS"), ("HAW", "Hawthorn"), ("MEL", "Melbourne"), ("NM", "North Melbourne"),
    ("NOR", "North Melbourne"), ("KAN", "North Melbourne"), ("PA", "Port Adelaide"), ("POR", "Port Adelaide"),
    ("RIC", "Richmond"), ("STK", "St Kilda"), ("SK", "St Kilda"), ("SYD", "Sydney Swans"),
    ("WCE", "West Coast Eagles"), ("WC", "West Coast Eagles"), ("WB", "Western Bulldogs"),
    ("FOO", "Western Bulldogs"),
]
HEADING_RE = re.compile(r"<(h[1-6]|strong|b|figcaption)\b[^>]*>(.*?)</\1>", re.S | re.I)
ALT_RE = re.compile(r"\balt=\"([^\"]{1,60})\"", re.I)


def badge_club(code: str) -> str | None:
    code = code.upper()
    return next((name for prefix, name in BADGE_CODES if code.startswith(prefix)), None)


def _club_before(segment: str) -> str | None:
    """The last club named in the HTML between the previous table and this one."""
    hits: list[tuple[int, str]] = []
    for m in BADGE_RE.finditer(segment):
        if badge_club(m.group(1)):
            hits.append((m.start(), badge_club(m.group(1))))
    for m in HEADING_RE.finditer(segment):
        text = re.sub(r"<[^>]+>", " ", m.group(2)).strip()
        if 0 < len(text) <= 40 and club_name(text):
            hits.append((m.start(), club_name(text)))
    for m in ALT_RE.finditer(segment):
        if club_name(m.group(1)):
            hits.append((m.start(), club_name(m.group(1))))
    return max(hits)[1] if hits else None


def parse_injury_list(html: str) -> pd.DataFrame:
    """Every injury table on the page, with the club it belongs to.

    The club comes from what sits between the previous table and this one: the club badge
    image (also inside HTML comments), a short heading, or an image caption.
    """
    from bs4 import BeautifulSoup

    rows, prev_end = [], 0
    for m in re.finditer(r"<table\b.*?</table>", html, re.S | re.I):
        club = _club_before(html[prev_end:m.start()])
        prev_end = m.end()
        table = BeautifulSoup(m.group(0), "html.parser").find("table")
        rows.extend(_parse_table(table, club))
    return pd.DataFrame(rows, columns=INJURY_COLUMNS)


def _parse_table(table, club: str | None) -> list[dict]:
    trs = table.find_all("tr")
    if not trs:
        return []
    header = [h.lower() for h in _cells(trs[0])]
    if not any("player" in h for h in header) or not any("injur" in h for h in header):
        return []
    i_player = next(i for i, h in enumerate(header) if "player" in h)
    i_injury = next(i for i, h in enumerate(header) if "injur" in h)
    i_return = next((i for i, h in enumerate(header) if "return" in h), None)
    found, updated = [], None
    for tr in trs[1:]:
        cells = _cells(tr)
        if not cells or not any(cells):
            continue
        joined = " ".join(cells)
        if joined.lower().startswith("updated"):
            updated = _parse_date(joined)
            continue
        if len(cells) <= max(i_player, i_injury):
            continue
        found.append({"club": club, "player": cells[i_player], "injury": cells[i_injury],
                      "estimated_return": cells[i_return] if i_return is not None and i_return < len(cells) else ""})
    for r in found:
        r["updated"] = updated
    return found


def _parse_date(text: str) -> str | None:
    text = re.sub(r"(?i)^updated[:\s]*", "", text).strip()
    text = re.sub(r"(\d+)(st|nd|rd|th)\b", r"\1", text)
    try:
        return pd.to_datetime(text, dayfirst=True).date().isoformat()
    except (ValueError, TypeError):
        return None


def fetch_injury_list(s=None) -> pd.DataFrame:
    s = s or session()
    last_exc = None
    for url in INJURY_URLS:
        try:
            resp = s.get(url, timeout=30)
            resp.raise_for_status()
            df = parse_injury_list(resp.text)
            if not df.empty:
                return df
            log.warning("no injury tables found at %s", url)
        except Exception as exc:
            last_exc = exc
            log.warning("injury list %s unavailable: %s", url, exc)
    if last_exc is not None:
        raise last_exc
    return pd.DataFrame(columns=INJURY_COLUMNS)


def weeks_out(estimated_return: str) -> float | None:
    """Smallest number of weeks the estimate allows, or None for Test / TBC / unknown."""
    t = str(estimated_return).strip().lower()
    if not t or t in ("test", "tbc", "available", "-", "–", "nan", "none"):
        return None
    if any(w in t for w in ("season", "indefinite", "omitted", "suspension")):
        return 99
    m = re.search(r"(\d+)", t)
    if m:
        n = int(m.group(1))
        if "month" in t:
            return n * 4.0
        if "round" in t and "week" not in t:
            return None  # "Round 5": we don't know the current round here; caller decides
        return float(n)
    return 1.0  # anything else ("Concussion protocols", "Late") counts as out this week


# ---------------------------------------------------------------- named teams

SKIP_KEYS = {"ins", "outs", "milestones", "clubDebuts", "debuts"}


def _roster_players(node, key: str = "", position: str | None = None):
    """Walk a roster JSON tree; yield (player dict, position, list key) for each player."""
    if isinstance(node, dict):
        player = node.get("player") if isinstance(node.get("player"), dict) else None
        pos = node.get("position") or position
        if player is not None and (player.get("playerId") or player.get("id")):
            yield player, pos, key
            return
        if node.get("playerId") and ("playerName" in node or "givenName" in node or "surname" in node):
            yield node, pos, key
            return
        for k, v in node.items():
            if k in SKIP_KEYS:
                continue
            yield from _roster_players(v, k, pos if k == "player" else None)
    elif isinstance(node, list):
        for v in node:
            yield from _roster_players(v, key, position)


def _name(p: dict, field: str) -> str:
    pn = p.get("playerName") if isinstance(p.get("playerName"), dict) else {}
    return str(pn.get(field) or p.get(field) or "")


def parse_roster(payload: dict, match: dict) -> pd.DataFrame:
    roster = payload.get("matchRoster", payload) or {}
    rows = []
    for side, team_key in (("homeTeam", "home_team"), ("awayTeam", "away_team")):
        for player, pos, key in _roster_players(roster.get(side) or {}):
            position = str(pos or "").upper()
            k = key.lower()
            if "emerg" in k:
                position = "EMERG"
            elif k in ("sub", "subs", "substitute", "substitutes"):
                position = "SUB"
            rows.append({
                "season": match.get("season"), "round": match.get("round"),
                "match_id": match.get("match_id"), "team": match.get(team_key),
                "player_id": player.get("playerId") or player.get("id"),
                "given_name": _name(player, "givenName"), "surname": _name(player, "surname"),
                "position": position,
            })
    df = pd.DataFrame(rows, columns=LINEUP_COLUMNS)
    return df.drop_duplicates("player_id")


def fetch_lineups(matches: pd.DataFrame, s=None) -> pd.DataFrame:
    """Named teams for the given matches (an empty table before teams are announced)."""
    from . import afl

    s = s or session()
    if matches.empty:
        return pd.DataFrame(columns=LINEUP_COLUMNS)
    tok = afl.token(s)
    frames = []
    for match in matches.to_dict("records"):
        try:
            payload = get_json(s, ROSTER_URL.format(match=match["match_id"]),
                               headers={"x-media-mis-token": tok})
            frames.append(parse_roster(payload, match))
        except Exception as exc:  # not named yet, or a hiccup; the next run tries again
            log.info("no named teams for %s yet (%s)", match["match_id"], exc)
    frames = [f for f in frames if not f.empty]
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=LINEUP_COLUMNS)


# ---------------------------------------------------------------- statuses

def _lineup_status(position: str) -> str:
    p = str(position).upper()
    if p.startswith("EMERG"):
        return "emergency"
    if p in ("SUB", "SUBSTITUTE", "MED SUB", "MEDICAL SUB"):
        return "sub"
    return "named"


def player_status(players: pd.DataFrame, injuries: pd.DataFrame, lineups: pd.DataFrame,
                  season: int, rnd: int, today: dt.date | None = None) -> pd.DataFrame:
    """One row per player with news.

    `players` has player_id, given_name, surname, team (their current club). Named teams
    win over the injury list for clubs that have named their team.
    """
    today = today or dt.date.today()
    checked = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
    p = players[["player_id", "given_name", "surname", "team"]].drop_duplicates("player_id").copy()
    p["key"] = (p.given_name.map(_norm) + " " + p.surname.map(_norm)).str.strip()
    p["skey"] = p.surname.map(_norm)

    # Injury list, current tables only, matched by name and club (then surname and club).
    inj = injuries.copy()
    if not inj.empty:
        # A table with no readable "Updated" date is treated as old and ignored.
        age = (pd.Timestamp(today) - pd.to_datetime(inj.updated, errors="coerce")).dt.days
        fresh = age.le(INJURY_MAX_AGE_DAYS).fillna(False).astype(bool)
        if (~fresh).any():
            log.info("ignoring %d injury list rows not updated in the last %d days",
                     int((~fresh).sum()), INJURY_MAX_AGE_DAYS)
        inj = inj[fresh].copy()
    rows: dict[str, dict] = {}
    if not inj.empty:
        inj["key"] = inj.player.map(_norm)
        inj["skey"] = inj.player.map(lambda n: _norm(n).split(" ")[-1] if _norm(n) else "")
        by_key = p.merge(inj, left_on=["key", "team"], right_on=["key", "club"])
        missed = inj[~inj.set_index(["key", "club"]).index.isin(by_key.set_index(["key", "club"]).index)]
        uniq = p[~p.duplicated(["skey", "team"], keep=False)]
        by_skey = uniq.merge(missed, left_on=["skey", "team"], right_on=["skey", "club"])
        matched = pd.concat([by_key, by_skey], ignore_index=True)
        unmatched = len(inj) - len(matched)
        if unmatched > 0:
            log.info("%d injury list names not matched to a player", unmatched)
        for r in matched.to_dict("records"):
            weeks = weeks_out(r["estimated_return"])
            ret = str(r["estimated_return"] or "").strip()
            status = "test" if weeks is None else "out"
            injury = " · ".join(x for x in (str(r["injury"] or "").strip(), ret) if x)
            rows[r["player_id"]] = {"status": status, "detail": injury, "injury_status": status, "injury": injury}

    # Named teams: for each club with a full team, everyone else at that club is out.
    if not lineups.empty:
        lu = lineups[(lineups.season == season) & (lineups["round"] == rnd)]
        named_teams = lu.groupby("team").player_id.size()
        named_teams = set(named_teams[named_teams >= MIN_NAMED].index)
        lu = lu[lu.team.isin(named_teams)]
        in_team = dict(zip(lu.player_id, lu.position))
        for pid, team in zip(p.player_id, p.team):
            if team not in named_teams:
                continue
            prev = rows.get(pid, {})
            injury = prev.get("injury", "")
            if pid in in_team:
                status = _lineup_status(in_team[pid])
                label = {"named": "Named", "sub": "Named as sub", "emergency": "Named as emergency"}[status]
            else:
                status, label = "out", "Not named"
            rows[pid] = {"status": status, "detail": " · ".join(x for x in (label, injury) if x),
                         "injury_status": prev.get("injury_status", ""), "injury": injury}

    out = pd.DataFrame.from_dict(rows, orient="index").rename_axis("player_id").reset_index()
    if out.empty:
        return pd.DataFrame(columns=STATUS_COLUMNS)
    out = out.merge(p[["player_id", "given_name", "surname", "team"]], on="player_id", how="left")
    out[["injury_status", "injury"]] = out[["injury_status", "injury"]].fillna("")
    out["season"], out["round"], out["checked"] = season, rnd, checked
    return out[STATUS_COLUMNS].sort_values(["team", "surname"]).reset_index(drop=True)


def apply_status(proj: pd.DataFrame, status: pd.DataFrame) -> pd.DataFrame:
    """Add status columns to a projection and scale scores for out, emergency and sub."""
    p = proj.copy()
    st = status.set_index("player_id")
    p["status"] = st.status.reindex(p.index)
    p["status_detail"] = st.detail.reindex(p.index)
    factor = p.status.map(PROJECTION_FACTOR).fillna(1.0)
    for col in ("proj", "low", "high"):
        p[col] = (p[col] * factor).clip(lower=0)
    return p
