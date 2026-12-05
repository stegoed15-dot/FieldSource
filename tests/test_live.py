"""Checks against the real data sites. Run with: pytest -m live"""
import pytest

from fieldsource import afl, fantasy, squiggle
from fieldsource.http import session
from fieldsource.pipeline import check_scoring

pytestmark = pytest.mark.live
SEASON = 2026


def test_squiggle_fixture():
    games = squiggle.fetch_games(SEASON)
    print(games.head())
    assert len(games) > 200


def test_afl_player_stats_one_match():
    s = session()
    matches = afl.fetch_matches(SEASON, s)
    print(matches.head())
    done = matches[matches.status == "CONCLUDED"]
    assert len(done) > 200
    stats = afl.fetch_player_stats(done.iloc[0].to_dict(), afl.token(s), s)
    print(stats.head().T)
    assert len(stats) >= 44
    assert stats[["player_id", "surname", "kicks", "handballs", "afl_fantasy_points"]].notna().all().all()
    rate = check_scoring(stats)
    print(f"standard scoring matches AFL fantasy points for {rate:.0%} of players")
    assert rate > 0.95


def test_fantasy_player_list():
    players = fantasy.fetch_players()
    print(players.head())
    print(players.positions.value_counts().head(10))
    assert len(players) > 500
