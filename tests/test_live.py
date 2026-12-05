"""Checks against the real data sites. Run with: pytest -m live"""
import re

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


def test_afl_injury_list():
    from fieldsource import news
    s = session()
    for url in news.INJURY_URLS:
        resp = s.get(url, timeout=30)
        print(url, resp.status_code, len(resp.text))
        if resp.ok:
            from bs4 import BeautifulSoup
            soup = BeautifulSoup(resp.text, "html.parser")
            print("tables:", len(soup.find_all("table")))
            print("headings:", [h.get_text(" ", strip=True)[:50] for h in soup.find_all(["h1", "h2", "h3", "h4", "strong"])][:40])
            print("img alts:", [i.get("alt") for i in soup.find_all("img") if i.get("alt")][:40])
            html = resp.text
            start = 0
            for _ in range(2):
                i = html.find("<table", start)
                if i < 0:
                    break
                print("---- before table ----")
                print(re.sub(r"\s+", " ", html[max(0, i - 3000):i]))
                start = i + 10
    inj = news.fetch_injury_list(s)
    print(inj.to_string(max_rows=60))
    print(inj.club.value_counts(dropna=False), inj.updated.value_counts(dropna=False))
    assert len(inj) > 0
    assert inj.club.notna().all()
    assert inj.updated.notna().all()


def test_afl_named_teams_one_match():
    import json

    from fieldsource import news
    from fieldsource.http import get_json
    s = session()
    matches = afl.fetch_matches(SEASON, s)
    match = matches[matches.status == "CONCLUDED"].iloc[-1].to_dict()
    payload = get_json(s, news.ROSTER_URL.format(match=match["match_id"]),
                       headers={"x-media-mis-token": afl.token(s)})
    print(json.dumps(payload)[:3000])
    lu = news.parse_roster(payload, match)
    print(lu.to_string(max_rows=60))
    print(lu.position.value_counts())
    assert lu.groupby("team").size().ge(23).all()
    assert lu.player_id.str.startswith("CD_I").all()
