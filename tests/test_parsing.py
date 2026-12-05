import pandas as pd

from fieldsource import afl, fantasy, squiggle
from fieldsource.scoring import fantasy_points

MATCH = {"season": 2026, "round": 1, "match_id": "CD_M20260140101",
         "utc_start": "2026-03-05T08:30:00.000+0000", "home_team": "Carlton", "away_team": "Richmond"}


def _player(pid, given, surname, kicks, handballs, goals, dt_points):
    return {
        "player": {"player": {"position": "MIDFIELD", "player": {
            "playerId": pid, "playerName": {"givenName": given, "surname": surname}}}},
        "teamId": "CD_T30",
        "playerStats": {
            "stats": {"kicks": kicks, "handballs": handballs, "marks": 4, "tackles": 5, "hitouts": 0,
                      "goals": goals, "behinds": 1, "freesFor": 2, "freesAgainst": 1,
                      "dreamTeamPoints": dt_points, "clearances": {"totalClearances": 6}},
            "timeOnGroundPercentage": 82,
        },
    }


def test_parse_player_stats_finds_nested_fields():
    payload = {"homeTeamPlayerStats": [_player("CD_I1", "Sam", "Walsh", 20, 15, 1, 0)],
               "awayTeamPlayerStats": [_player("CD_I2", "Tim", "Taranto", 12, 18, 0, 0)]}
    df = afl.parse_player_stats(payload, MATCH)
    assert list(df.columns) == afl.PLAYER_STAT_COLUMNS
    walsh = df[df.surname == "Walsh"].iloc[0]
    assert walsh.kicks == 20 and walsh.clearances == 6 and walsh.tog_pct == 82
    assert walsh.team == "Carlton" and walsh.opponent == "Richmond" and bool(walsh.is_home)
    assert df[df.surname == "Taranto"].iloc[0].team == "Richmond"


def test_standard_scoring():
    stats = pd.DataFrame([{"kicks": 20, "handballs": 15, "marks": 4, "tackles": 5, "hitouts": 0,
                           "goals": 1, "behinds": 1, "frees_for": 2, "frees_against": 1}])
    # 60 + 30 + 12 + 20 + 0 + 6 + 1 + 2 - 3
    assert fantasy_points(stats).iloc[0] == 128


def test_parse_matches():
    payload = {"matches": [{"providerId": "CD_M20260140101", "round": {"roundNumber": 1},
                            "utcStartTime": "x", "status": "CONCLUDED", "venue": {"name": "MCG"},
                            "home": {"team": {"name": "Carlton"}}, "away": {"team": {"name": "Richmond"}}}]}
    m = afl.parse_matches(payload, 2026).iloc[0]
    assert m.home_team == "Carlton" and m["round"] == 1 and m.venue == "MCG"


def test_parse_squiggle_games_fills_missing_columns():
    df = squiggle.parse_games({"games": [{"id": 1, "round": 0, "unixtime": 1, "hteam": "Sydney", "ateam": "Carlton"}]})
    assert list(df.columns) == squiggle.GAME_COLUMNS and df.iloc[0].hteam == "Sydney"


def test_parse_fantasy_positions():
    df = fantasy.parse_players([{"id": 9, "first_name": "Max", "last_name": "Gawn", "positions": [3, 4]}])
    assert df.iloc[0].positions == "RUC/FWD"


def test_apply_season_positions_swaps_positions_and_clubs():
    players = pd.DataFrame([
        {"fantasy_id": 1, "first_name": "Harry", "last_name": "Sheezel", "squad_id": 100,
         "positions": "DEF/MID", "dob": "2004-10-13", "cost": 1},
        {"fantasy_id": 2, "first_name": "Toby", "last_name": "Greene", "squad_id": 1010,
         "positions": "FWD", "dob": "1993-12-25", "cost": 1},
        {"fantasy_id": 3, "first_name": "Jeremy", "last_name": "Cameron", "squad_id": 70,
         "positions": "FWD", "dob": "1993-04-01", "cost": 1},
        {"fantasy_id": 5, "first_name": "Gryan", "last_name": "Miers", "squad_id": 70,
         "positions": "FWD", "dob": "1999-02-01", "cost": 1},
        {"fantasy_id": 4, "first_name": "Retired", "last_name": "Player", "squad_id": 70,
         "positions": "MID", "dob": "1990-01-01", "cost": 1},
    ])
    official = pd.DataFrame([
        {"club": "North Melbourne", "name": "Harry Sheezel", "positions": "MID"},
        {"club": "Geelong", "name": "Toby Greene", "positions": "MID/FWD"},
        {"club": "Geelong", "name": "Jeremy Cameron", "positions": "FWD"},
        {"club": "Geelong", "name": "Gryan Miers", "positions": "FWD"},
        {"club": "Geelong", "name": "New Draftee", "positions": "MID"},
    ])
    out = fantasy.apply_season_positions(players, official).set_index("fantasy_id")
    assert sorted(out.index) == [1, 2, 3, 5]  # not on the new list: dropped
    assert out.loc[1, "positions"] == "MID"
    assert out.loc[2, "positions"] == "FWD/MID"  # kept position stays first
    assert out.loc[2, "squad_id"] == 70  # moved to Geelong
