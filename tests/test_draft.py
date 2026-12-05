import pandas as pd

from fieldsource import draft


def test_replacement_fills_lineups_then_takes_best_leftover():
    pts = pd.Series({"a": 100, "b": 90, "c": 80, "d": 70, "e": 60, "f": 50})
    pos = pd.Series({"a": "MID", "b": "MID", "c": "RUC", "d": "MID", "e": "RUC", "f": "DEF"})
    league = draft.League(teams=1, starters={"DEF": 1, "MID": 2, "RUC": 1, "FWD": 0})
    repl = draft.replacement(pts, pos, league)
    assert repl["MID"] == 70 and repl["RUC"] == 60
    vor = draft.value_over_replacement(pts, pos, repl)
    assert vor["a"] == 30 and vor["c"] == 20


def test_dual_position_uses_easier_replacement():
    repl = {"DEF": 50.0, "MID": 80.0, "RUC": 40.0, "FWD": 45.0}
    vor = draft.value_over_replacement(pd.Series({"x": 90.0}), pd.Series({"x": "MID/FWD"}), repl)
    assert vor["x"] == 45.0  # judged against the weaker FWD pool


def _df():
    rows = []
    for season in (2024, 2025, 2026):
        for rnd in range(1, 21):
            for pid, avg in (("young", 80), ("old", 80), ("mid", 80), ("scrub", 40)):
                rows.append(dict(player_id=pid, season=season, round=rnd, points=avg, tog_pct=80,
                                 order=season * 100 + rnd, given_name=pid, surname=pid))
    return pd.DataFrame(rows)


def test_keeper_favours_younger_player_with_same_scores():
    linked = pd.DataFrame({"player_id": ["young", "old", "mid", "scrub"], "positions": ["MID"] * 4,
                           "dob": ["2005-06-01", "1992-06-01", "1999-06-01", "1999-06-01"],
                           "current_team": ["A", "B", "C", "D"]})
    league = draft.League(teams=1, starters={"DEF": 0, "MID": 3, "RUC": 0, "FWD": 0})
    red, keep, _ = draft.rankings(_df(), linked, 2027, league)
    # same history: keeper ranks the 21-year-old above the 34-year-old; redraft doesn't care
    assert keep.loc["young", "rank"] < keep.loc["old", "rank"]
    assert red.loc["young", "value"] == red.loc["old", "value"]
