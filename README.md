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

Runs are incremental: matches already stored are skipped. Injury and team news is separate; see below. The **Update data** GitHub Action runs every Tuesday night and commits new data; it can also be started by hand from the Actions tab.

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

### Injury and team news

`fieldsource news` (`news.py`) checks two sources on the AFL website and writes `data/news/`:

- **Injury list** (`injuries.csv`): every club's table of player, injury and estimated return. Tables not updated in the last 21 days are ignored, so last season's list doesn't mark anyone out over summer.
- **Named teams** (`lineups.csv`) for the next round, once announced. A club counts as named once 22 or more players appear.

`status.csv` gives each player with news a status for the next round: **named**, **sub**, **emergency**, **out** (not named, or injured for a week or more) or **test** (injury list says Test or TBC). Named teams win over the injury list.

`fieldsource project` then sets out and emergency players to 0 and substitutes to 35% of their projection, and re-ranks. Teams currently list 23 players with no separate substitute, so **sub** only applies if the AFL lists one again. The site shows a badge (Out, Test, Emg, Sub) on the weekly list and profiles, and an Inj or Test badge from the injury list on the redraft and keeper lists.

The **Team news** GitHub Action runs this from February to September: every day late morning (Adelaide time), Wednesday and Thursday evenings after teams are announced, and every two hours from early afternoon to night Thursday to Sunday for final teams. It commits only when something changed, which rebuilds the site. The weekly **Update data** Action runs it too.

## Phase 3: pre-season redraft and keeper rankings

`fieldsource rankings` writes `data/rankings/redraft_<season>.csv` and `data/rankings/keeper_<season>.csv`. Both are ranked as if every team drafts from scratch, overall and within each position. Everyone on the season's official position list is ranked, including new draftees.

How they are built (`draft.py`), learned from every season 2012 to 2026:

- **Home-and-away only.** Finals don't count, games under 50% time on ground are left out of averages, and 2020 (16-minute quarters, 17 rounds) is scaled up to a normal season.
- **Points per game** for next season: a model fitted on 2014 to 2026 from the last three seasons' averages, the end of last season (last 8 games), age in the coming season, and career games. Younger players are given more weight on their recent jump, older players less.
- **Games played** comes from its own model (age, games in each of the last three seasons, scoring level). A star who missed half of last season injured is expected to play most of the next, not repeat the injury.
- **Value** = expected games x (points per game - replacement points per game at the player's best position). Missed games are covered from the bench at replacement level instead of counting as zero. Replacement is the best per-game player left once every team has filled its starting lineup and 40% of it again on the bench (default league: 10 teams starting 5 DEF, 7 MID, 1 RUC, 5 FWD; change it with `--teams 8 --lineup 6 8 2 6`).
- **Keeper value** adds the next four seasons (weights 1, 0.85, 0.7, 0.55, 0.4). Points and games two to five seasons ahead come from a second model fitted the same way, where players who retired or were delisted count as playing no games, so the age decline and retirement risk are learned rather than assumed.
- **Draftees and players yet to debut** are valued from what past players taken at a similar pick (1-5, 6-10, 11-20, 21-35, 36-60, rookie list) went on to do in the same season after the draft. The latest national draft is read from `data/draft/<year>.csv` (pick, player, club); older picks come from the club lists.
- The fitted weights are saved to `data/model/draft_model.csv`.

Data: `fieldsource history --stats-seasons 2012 ... --details-seasons 2012 ...` backfills older seasons and the AFL's club lists (`data/player_details/`: date of birth, draft year, pick and type for every listed player). The weekly Action refreshes the current season's club list.

### Testing on past drafts

`fieldsource draft-backtest` replays the 2016 to 2026 drafts using only what was known before each season. Ten teams snake-draft 22-player squads, five using these rankings and five drafting by last season's average, then every round each team's best lineup is scored from what players actually scored (alternating slots, then swapped). Keeper drafts keep their squads for five seasons, weighted like the keeper value.

| Ranking (points per round per team, vs drafting by last season's average) | Seasons | Average edge | Seasons ahead |
| --- | --- | --- | --- |
| Redraft, this method | 2016-2026 | +99 | 11 of 11 |
| Redraft, previous method (3-season blend, age curve, total points over starters-only replacement) | 2016-2026 | +33 | 7 of 11 |
| Keeper, this method (5 seasons) | 2016-2022 | +153 | 7 of 7 |
| Keeper, previous method | 2016-2022 | +53 | 7 of 7 |

Head to head, this method beat the previous one by 51 points per round in redraft (ahead in 7 of 11 seasons) and 85 in keeper (7 of 7), and in a 2026 redraft against AFL.com.au's published expert top 100 it finished 46 points per round ahead. Points per game are closer too: an average miss of 7.7 points a game on 2016 to 2026 (excluding 2020) against 8.5 before. Choices that tested worse and were dropped: counting more bench rucks in the replacement level (rucks valued higher), replacement from starters only, and valuing draftees by their best-case outcomes (drafted them too early).

## Phase 4: website

`web/` is a Next.js site built as static pages from the CSV files in `data/`:

| Page | Shows |
| --- | --- |
| `/weekly` | Projected scores for the next round, overall and by position |
| `/redraft` | Redraft draft order, overall and by position |
| `/keeper` | Keeper startup draft order, overall and by position |
| `/trade` | Trade calculator: compares both sides on redraft or keeper value |

The trade calculator raises each player's value to the power 1.25 before adding, so one star outweighs two players with the same combined value. Trades within 5% are called fair.

In keeper mode, future draft picks (next three drafts, rounds 1 to 6, early / mid / late) can be added to either side. A pick is worth the keeper value of the player expected at that spot once every team has kept its players (keepers per team is set on the page, default 4), times 85% for next year's draft, 70% the year after and 55% after that.

```
cd web
npm install
npm run dev      # http://localhost:3000
npm test         # trade maths
npm run build    # static site in web/out
```

### Hosting on Vercel

1. Sign in at [vercel.com](https://vercel.com) with GitHub and import this repository.
2. Set **Root Directory** to `web`. Leave the other settings as detected.
3. Deploy. Every push to `main`, including the weekly data update, rebuilds the site.

## Running locally

```
pip install -e ".[dev]"
pytest              # offline tests
pytest -m live -s   # checks against the real data sites
fieldsource update --stats-seasons 2026 --limit 5
fieldsource project
fieldsource backtest --seasons 2026
fieldsource rankings --teams 10 --lineup 5 7 1 5
```

Set `FIELDSOURCE_CONTACT` (an email) so Squiggle can identify the bot, as its usage rules ask. In GitHub, add it as a repository secret.

## Data use

The AFL owns its match data. This project uses it for personal rankings; check licensing before opening the site to the public.
