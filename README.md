# FieldSource

AFL Fantasy Draft rankings: pre-season redraft and keeper rankings, plus weekly projected scores, each overall and by position. Scoring is standard AFL Fantasy points (kick 3, handball 2, mark 3, tackle 4, hitout 1, goal 6, behind 1, free for 1, free against -3).

## Phase 1: data pipeline

`fieldsource update` pulls:

| Data | Source | Saved to |
| --- | --- | --- |
| Fixtures and results | [Squiggle API](https://api.squiggle.com.au/) | `data/fixtures/games_<year>.csv` |
| Match list | AFL website data endpoints (as used by fitzRoy) | `data/matches/matches_<year>.csv` |
| Player match stats, one row per player per game | AFL website data endpoints | `data/player_stats/player_stats_<year>.csv` |
| Fantasy positions (DEF, MID, RUC, FWD) | AFL Fantasy player list | `data/players/fantasy_players.csv` |

Runs are incremental: matches already stored are skipped. The **Update data** GitHub Action runs every Tuesday night and commits new data; it can also be started by hand from the Actions tab.

`fieldsource build-db` loads the CSVs into `data/fieldsource.db` (SQLite) for local querying.

## Phase 2: weekly projections

`fieldsource project` writes `data/projections/<season>_round_<nn>.csv` for the next round: every player's projected score, a likely low to high range, an overall rank and a rank within each fantasy position (DEF, MID, RUC, FWD). The weekly Action runs it after each data update.

How a projection is built (`projections.py`):

- **Blend** of season average, average of the last few games, and last season's average. Early in a season the season average counts for less. Games under 50% time on ground are left out.
- **Matchup**: how many points the opponent has conceded to that position over its last 10 games, compared with the league average.
- For a new season, only players on the current AFL Fantasy list are projected, at their current club.

`fieldsource backtest --seasons 2026` replays every round from round 3, compares projections with what players actually scored, tries 594 weight combinations and saves the best to `data/model/weekly_weights.json`.

| Backtest | Average miss (points) | Rank correlation |
| --- | --- | --- |
| 2026, tuned weights | 16.0 | 0.607 |
| 2026, season average only | 16.7 | 0.582 |
| 2025 (weights tuned on 2026) | 16.4 | 0.614 |
| 2025, season average only | 17.0 | 0.594 |

## Running locally

```
pip install -e ".[dev]"
pytest              # offline tests
pytest -m live -s   # checks against the real data sites
fieldsource update --stats-seasons 2026 --limit 5
fieldsource project
fieldsource backtest --seasons 2026
```

Set `FIELDSOURCE_CONTACT` (an email) so Squiggle can identify the bot, as its usage rules ask. In GitHub, add it as a repository secret.

## Data use

The AFL owns its match data. This project uses it for personal rankings; check licensing before opening the site to the public.
