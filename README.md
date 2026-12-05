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

`fieldsource rankings` writes `data/rankings/redraft_<season>.csv` and `data/rankings/keeper_<season>.csv`. Both are ranked as if every team drafts from scratch, overall and within each position. Only players on the current AFL Fantasy list are ranked; players with no AFL games yet are not.

How they are built (`draft.py`):

- **Per-game projection:** the last three seasons weighted 0.6 / 0.25 / 0.15 (and by games played), pulled toward a typical player when there are few games, then moved by one year of the **age curve**. The curve is learned from the data (`data/model/age_curve.csv`): about +3 points a game per year at 19 to 21, flat at 25, about -1.5 to -2 a year from 27.
- **Games:** recent games played, capped at 23.
- **Value:** season total minus the replacement level at the player's best position. Replacement is the best player left after every team fills its starting lineup. Default league: 10 teams starting 5 DEF, 7 MID, 1 RUC, 5 FWD; change it with `--teams 8 --lineup 6 8 2 6`.
- **Keeper value:** the same value over five seasons (weights 1, 0.85, 0.7, 0.55, 0.4), with each future season aged by the curve and discounted by the chance an older player has retired (assumed: 95% stay on at 30, 82% at 33, 65% at 35).

Check against 2026 (projected from 2023 to 2025, 406 players with 10+ games): average miss 7.4 points a game, against 8.3 for "same as last season".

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
