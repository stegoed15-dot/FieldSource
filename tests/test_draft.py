import numpy as np
import pandas as pd

from fieldsource import draft


def test_replacement_is_per_game_after_lineups_and_bench():
    ppg = pd.Series({"a": 100, "b": 90, "c": 80, "d": 70, "e": 60, "f": 50})
    pos = pd.Series({"a": "MID", "b": "MID", "c": "RUC", "d": "MID", "e": "RUC", "f": "DEF"})
    league = draft.League(teams=1, starters={"DEF": 1, "MID": 2, "RUC": 1, "FWD": 0}, bench_share=0)
    repl = draft.replacement(ppg, pos, league)
    assert repl["MID"] == 70 and repl["RUC"] == 60


def test_dual_position_uses_easier_replacement():
    repl = {"DEF": 50.0, "MID": 80.0, "RUC": 40.0, "FWD": 45.0}
    vor = draft.value_over_replacement(pd.Series({"x": 90.0}), pd.Series({"x": "MID/FWD"}), repl)
    assert vor["x"] == 45.0  # judged against the weaker FWD pool


def test_missed_games_are_filled_at_replacement_not_zero():
    # a 115-average star expected to play 15 games beats a 90-average who plays all 23,
    # because the 8 missed games are covered by a bench player at replacement level (80)
    proj = pd.DataFrame({"proj_avg": [115.0, 90.0], "proj_games": [15.0, 23.0]}, index=["star", "iron"])
    pos = pd.Series({"star": "MID", "iron": "MID"})
    v = draft.season_value(proj, pos, {"DEF": 70, "MID": 80, "RUC": 70, "FWD": 65})
    assert v["star"] == 15 * 35 and v["iron"] == 23 * 10
    assert v["star"] > v["iron"]


def test_finals_are_left_out_and_2020_is_scaled():
    rows = []
    for rnd in range(1, 25):
        n_matches = 9 if rnd <= 23 else 2
        for m in range(n_matches):
            rows.append(dict(season=2020, round=rnd, match_id=f"{rnd}-{m}", player_id=f"p{m}",
                             points=80.0, tog_pct=90, order=2020 * 100 + rnd))
    t = draft.season_table(pd.DataFrame(rows))
    p0 = t[t.player_id == "p0"].iloc[0]
    assert p0.avg == 100.0                    # 80 x 1.25 for the short-quarter season
    assert p0.games == round(23 * 23 / 17)    # finals (round 24) left out, games scaled


def _history(seed=1):
    """Synthetic league: players improve to 25, fade from 29 and retire by 33."""
    rng = np.random.default_rng(seed)
    rows, dob = [], {}
    pid = 0
    players = []
    for season in range(2012, 2027):
        for _ in range(30):  # new draftees each year
            players.append(dict(id=f"p{pid}", born=season - 18, talent=rng.normal(70, 12)))
            pid += 1
        for p in players:
            age = season - p["born"]
            if age < 19 or age > 33:
                continue
            level = p["talent"] + 4 * min(age - 19, 6) - 3 * max(age - 29, 0)
            for rnd in range(1, 21):
                rows.append(dict(player_id=p["id"], season=season, round=rnd, match_id=f"{season}-{rnd}-{p['id']}",
                                 points=level + rng.normal(0, 15), tog_pct=80, order=season * 100 + rnd,
                                 given_name=p["id"], surname=p["id"]))
            dob[p["id"]] = f"{p['born']}-06-01"
    return pd.DataFrame(rows), dob


def test_keeper_favours_younger_player_with_same_recent_scores():
    df, dob = _history()
    # two players with the same last three seasons: one is 22, one is 31
    for pid, born in (("young", 2005), ("old", 1996)):
        for season in (2024, 2025, 2026):
            for rnd in range(1, 21):
                df.loc[len(df)] = dict(player_id=pid, season=season, round=rnd, match_id=f"{season}-{rnd}-{pid}",
                                       points=95.0, tog_pct=80, order=season * 100 + rnd,
                                       given_name=pid, surname=pid)
        dob[pid] = f"{born}-06-01"
    recent = df[df.season == 2026].player_id.unique()
    linked = pd.DataFrame({"player_id": recent, "positions": "MID", "dob": [dob[p] for p in recent],
                           "current_team": "A"})
    league = draft.League(teams=4, starters={"DEF": 0, "MID": 7, "RUC": 0, "FWD": 0})
    red, keep, _ = draft.rankings(df, linked, 2027, league)
    assert keep.loc["young", "rank"] < keep.loc["old", "rank"]
    assert keep.loc["young", "y5_avg"] > keep.loc["old", "y5_avg"]
    assert keep.loc["old", "y5_games"] < keep.loc["young", "y5_games"]  # retirement is learned


def test_draftee_value_is_average_of_similar_past_picks():
    outcomes = pd.DataFrame({"bin": [0, 0, 0, 0], "k": [1, 1, 1, 1],
                             "games": [20.0, 0.0, 10.0, 0.0], "avg": [100.0, np.nan, 60.0, np.nan]})
    proj = pd.DataFrame({"proj_avg": [70.0], "proj_games": [7.5], "bin": [0], "k": [1]}, index=["kid"])
    v = draft.season_value(proj, pd.Series({"kid": "MID"}), {"DEF": 75, "MID": 80, "RUC": 75, "FWD": 70}, outcomes)
    # (20 x 20 + 0 + 10 x -20 + 0) / 4 players
    assert v["kid"] == 50.0
