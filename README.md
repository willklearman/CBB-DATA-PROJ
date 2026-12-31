# Hoopothesis

One college basketball trend every day, with the numbers to back it up: https://hoopothesiscbb.com/

Behind it is every Division I men's basketball game ESPN has data for, 2005-06 to now, in one file you can query.

| Step | What it does |
|---|---|
| `python 01_download.py` | Downloads the raw data (1.1 GB). Add `--refresh` to update the current season. |
| `python 02_build_db.py` | Organizes it into `cbb.duckdb`. Safe to rerun any time. |
| `python 03_export.py` | Makes the data for the stats lookup tool in `browser/` (for your own computer, not on the website): run this, then `python -m http.server -d browser`. |
| `python 04_find_trends.py` | The big scan: tests 1,300+ possible trends, then keeps only the ones that show up again in seasons it hasn't seen. Results in `trends/ideas.csv`. Add `--scramble` to check it finds nothing in shuffled data. |
| `python 05_trend_of_the_day.py` | Researches, picks and publishes the trend of the day. No AI, so it's free. Add `--list` to see today's candidates, or `--research` for a round of research. |
| `mathsteps.py` | Writes the step-by-step math on the data page, and checks every line by doing the arithmetic again. |
| `plain.py` | The words on every graph: a plain label that says what the number is, and the exact meaning in small print. Change a label here and it changes on every graph, old ones too. |
| `python 06_build_site.py` | Builds the website into `_site/`, with a page and a share picture for every trend. |
| `python 07_newsletter.py` | Emails the trend of the day to the newsletter through Resend. Needs `RESEND_API_KEY` and `FIREBASE_KEY` in the repository secrets. Add `--draft` to save a draft and send nothing. |
| `lab.py` | The deeper trends: shot quality, runs, shot clock, rule breakers, title odds and more. Run it by itself once a year to refresh `trends/history.parquet`. |
| `trends/coach_questions.py` | Rebuilds the coaching trends (2-for-1, timeouts, second-half teams). |
| `trends/make_library.py` | Rebuilds the ready-made trends that get mixed in. Needs play-by-play for every season. |
| `analysis/champions.py` | What national champions had in common and how they have changed (`champions_chart.py` and `champions_flip.py` draw the charts in `analysis/charts`). |
| `analysis/levers.py` | Which things teams can control go along with getting better (`levers_chart.py` draws the chart). Needs play-by-play for all seasons, so run `python 01_download.py` without `--recent-plays`. |
| `analysis/` (the rest) | Trend ideas, drafted but **not run yet**. |

Setup: `pip install -r requirements.txt`

## Tables
| Table | One row per |
|---|---|
| `games` | game |
| `teams` | team per season |
| `results` | team per season: March Madness finish, conference tournament title and final AP rank |
| `team_games` | team per game, with possessions and efficiency |
| `player_games` | player per game |
| `plays` | play |
| `shots` | field goal attempt with a court location |

A season is named for the year it ends: 2027 means 2026-27.

## Try a question
```python
import duckdb
con = duckdb.connect("cbb.duckdb", read_only=True)
print(con.sql("SELECT player, team, season, pts FROM player_games ORDER BY pts DESC LIMIT 10"))
```

## Know your data
- Division I only. Games against smaller schools count in D1 teams' records and averages, but are marked `d1_game = false`.
- Play-by-play is patchy early on: about 1,100 games in 2006, versus about 6,300 in 2026.
- Shot locations start in 2014, cover only some games through 2025, and cover nearly everything from 2026.
- Neutral-site flags don't exist before 2008.
- Layups aren't labeled separately from other shots before 2014.

- Schedule-adjusted ratings (AdjO, AdjD, AdjNet) are our own, from `ratings.py`. They're similar in spirit to KenPom's but won't match them.
- Final AP rankings come from [College Poll Archive](https://www.collegepollarchive.com). Add a finished season each April with `python get_ap_poll.py 2027`.
- **Careful:** through 2023 the final AP poll came out before the NCAA tournament. From 2024 on it comes out after, so those ranks already reflect March Madness results. Don't mix the two when testing which stats matter.
- Season stats include tournament games. To test what *predicts* March Madness, recompute them using only games before it.

## Sources
Games, box scores and play-by-play come from ESPN, collected by [SportsDataverse](https://github.com/sportsdataverse/sportsdataverse-data) and shared under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). We filter them to Division I and work out our own stats. Final AP rankings come from [College Poll Archive](https://www.collegepollarchive.com). The website's About page has the full credits.

## How a trend gets picked
`.github/workflows/research.yml` runs all day on GitHub, for free:
- **9 AM to 7 PM:** six rounds of research, each in a different area (games, teams, players, shots, styles, big trends). What the bot likes goes in `trends/notebook.json`.
- **9 PM:** it checks its list again, picks a favorite for tomorrow, and starts over. Will has the final say: whatever he puts in `trends/picks.json` goes out instead. The ones it liked but didn't pick go into the next day's batch.
- **Morning:** the favorite is worked out again with last night's games. If it stopped being true, the runner-up goes instead.

How it picks: `taste.py` knows what Will tends to like (`TASTE.md` says it in words, `trends/reactions.json` is what it learned from). On top of that, every idea gets a score for how rare or surprising it is, plus up to 10 points for how many people will care (`interest` in `05_trend_of_the_day.py`: how many fans show up, how often the team finishes ranked, and how good it is now). `what_if` in `lab.py` changes one rule and replays the season, like ending every game at halftime. To add a new one, add a line to `WORLDS`.

Trends are about this season's teams and players. Past seasons are only used for trends (averages, odds, how rare something is), and nothing gets published if it names a team or player from one. Trends about the whole sport over the years run at most once a week.

## Look to aim for

- **Player graphs:** use players’ photos as the dots, with the name under each one. That’s the `faces` graph in `site/charts.js`. The top 3 and the big-conference players in the top 10 always get a photo, then names people know (`KNOWN` in `lab.py`), and everyone else is a dot. Shade the corners for the top and bottom 10%. Photos come from ESPN: add player numbers to `site/faces/players.txt`, then run the “Player photos” action.

## Daily website update
`.github/workflows/daily.yml` runs on GitHub every morning (out at 10 AM Eastern): it downloads new games, rebuilds the database, publishes the trend picked the night before, and updates the website (`site/` is the design, `trends/days/` is every trend so far) with GitHub Pages. It's free and needs nobody's computer.

To choose a day's trend by hand, put its date and id in `trends/picks.json`, like `{"2026-12-28": {"id": "the id"}}`, with `"graphs": 1` to skip any second graph, or `"tweet": 2` to post only the second graph on X (`python 05_trend_of_the_day.py --list` shows the ids). If that trend stops being true, the bot's own pick goes instead.

## Posts on X
`08_tweet.py` posts each new trend with its chart, through a free [Buffer](https://buffer.com) account connected to X. It needs one GitHub secret, `BUFFER_KEY`. The "Tweet draft" workflow is a safe test: it saves a draft in Buffer and posts nothing.

## Views on X
Each stat's page shows the views on its own post, and Past stats shows the total. `x-views.yml` gets the numbers from Buffer every couple of hours from 3 PM on, and saves them on the `tally` branch, which the site reads.

## Visitors
The numbers are at [hoopothesis.goatcounter.com](https://hoopothesis.goatcounter.com). `COUNTER` at the top of `site/app.js` is the account's name; empty turns counting off.

## Join the conversation
People talk about each stat on X, not on the site. A few minutes after the morning post goes up, `x-link.yml` runs `09_x_link.py`, which asks Buffer for the post's link and saves it in `trends/days/x.json`. Then the stat's page gets a button to that post. A day with no saved link just doesn't show that part.

Newsletter sign-ups wait in a small free Firebase database. `firebase.rules` is what's allowed in. Paste it into Firestore's Rules tab after changing it.

`editor.py` reads every stat before it can be picked: it adds one related fact, checks the words and the graph against a list of rules, and draws the graph at phone and laptop size to make sure nothing is cut off. Anything that fails waits for a better day.
