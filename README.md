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

## Running locally

```
pip install -e ".[dev]"
pytest              # offline tests
pytest -m live -s   # checks against the real data sites
fieldsource update --stats-seasons 2026 --limit 5
```

Set `FIELDSOURCE_CONTACT` (an email) so Squiggle can identify the bot, as its usage rules ask. In GitHub, add it as a repository secret.

## Data use

The AFL owns its match data. This project uses it for personal rankings; check licensing before opening the site to the public.
