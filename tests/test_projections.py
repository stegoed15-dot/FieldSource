import numpy as np
import pandas as pd

from fieldsource import backtest
from fieldsource.projections import Weights, prepare, project_round

TEAMS = ["A", "B", "C", "D"]


def _stats():
    """Two seasons, 4 teams, 3 players each. Player skill = index; team D concedes extra."""
    rng = np.random.default_rng(0)
    rows = []
    for season in (2025, 2026):
        for rnd in range(1, 9):
            pairs = [("A", "B"), ("C", "D")] if rnd % 2 else [("A", "D"), ("B", "C")]
            for home, away in pairs:
                mid = f"{season}{rnd:02d}{home}{away}"
                for team, opp in ((home, away), (away, home)):
                    for i in range(3):
                        k = 8 + 4 * i + (3 if opp == "D" else 0) + rng.integers(-1, 2)
                        rows.append(dict(season=season, round=rnd, match_id=mid, utc_start="", team=team,
                                         opponent=opp, is_home=team == home, player_id=f"{team}{i}",
                                         given_name=f"P{i}", surname=team, team_id=team, kicks=k,
                                         handballs=5, marks=3, tackles=2, hitouts=0, goals=0, behinds=0,
                                         frees_for=0, frees_against=0, tog_pct=80))
    return pd.DataFrame(rows)


def _matches():
    return pd.DataFrame([dict(season=2026, round=9, home_team="A", away_team="D", status="SCHEDULED"),
                         dict(season=2026, round=9, home_team="B", away_team="C", status="SCHEDULED")])


def _positions():
    return pd.DataFrame({"player_id": [f"{t}{i}" for t in TEAMS for i in range(3)],
                         "positions": ["DEF", "MID", "MID/FWD"] * 4})


def test_project_round_orders_by_skill_and_matchup():
    df = prepare(_stats(), _positions())
    out = project_round(df, _matches(), 2026, 9)
    assert len(out) == 12 and list(out["rank"]) == list(range(1, 13))
    best = out.iloc[0]
    assert best.name.endswith("2")
    # Team A plays D, which concedes more, so A's best player should top the list
    assert best.team == "A" and best.matchup > 1
    assert out.rank_FWD.notna().sum() == 4 and out.rank_DEF.notna().sum() == 4


def test_backtest_runs_and_prefers_some_weights():
    df = prepare(_stats(), _positions())
    rounds = backtest.collect(df, [2026], first_round=3)
    s = backtest.score(rounds, Weights())
    assert s["player_games"] > 0 and s["mae"] < 10
