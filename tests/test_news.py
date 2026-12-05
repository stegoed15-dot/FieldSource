import datetime as dt

import pandas as pd

from fieldsource import news

HTML = """
<html><body>
<h2>Medical room</h2>
<p>Port Adelaide's star is close.</p>
<div><img alt="Adelaide Crows logo"></div>
<!-- <picture><img src="https://x/26_0134_Editorial-GFX_Straps-Badge-Refresh_ADEL_FA_v2-1x.jpg?width=839" alt=""></picture> -->
<table>
  <tr><th>PLAYER</th><th>INJURY</th><th>ESTIMATED RETURN</th></tr>
  <tr><td>Jordan Dawson</td><td>Hamstring</td><td>2-3 weeks</td></tr>
  <tr><td>Taylor Walker</td><td>Knee</td><td>Test</td></tr>
  <tr><td>Updated: March 10, 2027</td><td></td><td></td></tr>
</table>
<h3>Port Adelaide</h3>
<!-- <img src="https://x/26_0134_Editorial-GFX_Straps-Badge-Refresh_FREM_FA-1x.jpg?width=1511" alt=""> -->
<div><img src="https://x/Badge-Refresh_PORT_FA-1x.jpg" alt=""></div>
<table>
  <tr><th>Player</th><th>Injury</th><th>Estimated return</th></tr>
  <tr><td>Zak Butters</td><td>Ankle</td><td>Season</td></tr>
  <tr><td>Updated: 2 September 2026</td></tr>
</table>
<table><tr><th>Club</th><th>Wins</th></tr><tr><td>X</td><td>1</td></tr></table>
</body></html>
"""


def test_parse_injury_list_finds_club_tables():
    inj = news.parse_injury_list(HTML)
    assert list(inj.player) == ["Jordan Dawson", "Taylor Walker", "Zak Butters"]
    assert list(inj.club) == ["Adelaide Crows", "Adelaide Crows", "Port Adelaide"]
    assert list(inj.updated) == ["2027-03-10", "2027-03-10", "2026-09-02"]


def test_badge_codes():
    assert news.badge_club("BRIS") == "Brisbane Lions"
    assert news.badge_club("FREM") == "Fremantle"
    assert news.badge_club("WCE") == "West Coast Eagles"
    assert news.badge_club("WB") == "Western Bulldogs"
    assert news.badge_club("GWS") == "GWS GIANTS"


def test_weeks_out():
    assert news.weeks_out("Test") is None
    assert news.weeks_out("TBC") is None
    assert news.weeks_out("1-2 weeks") == 1
    assert news.weeks_out("Season") == 99
    assert news.weeks_out("Indefinite") == 99


def _roster(team_size=22, emergencies=("E1",), sub="S1"):
    def side(prefix):
        players = [{"position": "INT" if i > 17 else "FB",
                    "player": {"playerId": f"{prefix}{i}", "playerName": {"givenName": "P", "surname": f"{prefix}{i}"}}}
                   for i in range(team_size)]
        if sub:
            players.append({"position": "SUB", "player": {"playerId": f"{prefix}{sub}",
                                                          "playerName": {"givenName": "P", "surname": "Sub"}}})
        for e in emergencies:
            players.append({"position": "EMERG", "player": {"playerId": f"{prefix}{e}",
                                                            "playerName": {"givenName": "P", "surname": "Emg"}}})
        return {"teamId": prefix, "positions": players,
                "outs": [{"player": {"playerId": f"{prefix}OUT"}}]}
    return {"matchRoster": {"homeTeam": side("H"), "awayTeam": side("A")}}


MATCH = {"season": 2027, "round": 1, "match_id": "CD_M1", "home_team": "Adelaide Crows", "away_team": "Port Adelaide"}


def test_parse_roster_reads_positions_and_skips_outs():
    lu = news.parse_roster(_roster(), MATCH)
    assert len(lu) == 2 * 24
    assert "HOUT" not in set(lu.player_id)
    h = lu[lu.team == "Adelaide Crows"].set_index("player_id").position
    assert h["HS1"] == "SUB" and h["HE1"] == "EMERG" and h["H0"] == "FB"


def _players():
    rows = [("H0", "P", "H0", "Adelaide Crows"), ("HS1", "P", "Sub", "Adelaide Crows"),
            ("HE1", "P", "Emg", "Adelaide Crows"), ("DAW", "Jordan", "Dawson", "Adelaide Crows"),
            ("WAL", "Taylor", "Walker", "Adelaide Crows"), ("BUT", "Zak", "Butters", "Port Adelaide"),
            ("RAN", "Some", "One", "Carlton")]
    return pd.DataFrame(rows, columns=["player_id", "given_name", "surname", "team"])


def test_injury_list_only_when_fresh():
    inj = news.parse_injury_list(HTML)
    st = news.player_status(_players(), inj, pd.DataFrame(columns=news.LINEUP_COLUMNS), 2027, 1,
                            today=dt.date(2027, 3, 12)).set_index("player_id")
    assert st.loc["DAW", "status"] == "out" and "Hamstring" in st.loc["DAW", "detail"]
    assert st.loc["WAL", "status"] == "test"
    assert "BUT" not in st.index  # Port's table is from last September


def test_off_season_list_is_ignored():
    inj = news.parse_injury_list(HTML)
    st = news.player_status(_players(), inj, pd.DataFrame(columns=news.LINEUP_COLUMNS), 2027, 1,
                            today=dt.date(2027, 12, 5))
    assert st.empty


def test_named_team_wins_over_injury_list():
    inj = news.parse_injury_list(HTML)
    lu = news.parse_roster(_roster(), MATCH)
    st = news.player_status(_players(), inj, lu, 2027, 1, today=dt.date(2027, 3, 12)).set_index("player_id")
    assert st.loc["H0", "status"] == "named"
    assert st.loc["HS1", "status"] == "sub"
    assert st.loc["HE1", "status"] == "emergency"
    assert st.loc["WAL", "status"] == "out" and st.loc["WAL", "detail"].startswith("Not named")
    assert st.loc["WAL", "injury_status"] == "test" and st.loc["WAL", "injury"] == "Knee · Test"
    assert st.loc["H0", "injury"] == ""
    assert "RAN" not in st.index  # Carlton hasn't named a team


def test_part_team_is_not_treated_as_named():
    lu = news.parse_roster(_roster(team_size=5, emergencies=(), sub=None), MATCH)
    st = news.player_status(_players(), pd.DataFrame(columns=news.INJURY_COLUMNS), lu, 2027, 1)
    assert st.empty


def test_apply_status_scales_projection():
    proj = pd.DataFrame({"proj": [100.0, 90.0, 80.0, 70.0], "low": [80.0] * 4, "high": [120.0] * 4},
                        index=pd.Index(["A", "B", "C", "D"], name="player_id"))
    status = pd.DataFrame({"player_id": ["A", "B", "C"], "status": ["out", "sub", "test"], "detail": ["", "", ""]})
    p = news.apply_status(proj, status)
    assert list(p.proj.round(1)) == [0.0, 31.5, 80.0, 70.0]
    assert p.loc["D", "status"] != p.loc["D", "status"]  # NaN: no news
