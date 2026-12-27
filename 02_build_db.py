"""Step 2: turn 88 raw files into one tidy database, cbb.duckdb.

DuckDB is a database that lives in a single file, no server needed. You ask it
questions in SQL. The tables:

  games        one row per game        (who, where, score, neutral site?)
  team_games   one row per team per game, so 2 rows per game (+ possessions, efficiency)
  player_games one row per player per game
  plays        one row per play        (33 million of them)
  shots        one row per field goal attempt with a court location
  teams        one row per team per season
  results      how each team's season ended (March Madness finish, conference title, final AP rank)

Division I only. Games against smaller schools are kept, because they count in a D1
team's official record and averages, but they are marked d1_game = false.

Run:  python 02_build_db.py
"""
import duckdb
from pathlib import Path

ROOT = Path(__file__).parent
(ROOT / "cbb.duckdb").unlink(missing_ok=True)
con = duckdb.connect(str(ROOT / "cbb.duckdb"))


def raw(table):
    # union_by_name: columns changed over the years, so match on name, not position
    return f"read_parquet('{ROOT}/data/raw/{table}/*.parquet', union_by_name=true)"


print("teams...")
# Only Division I. The box scores also include small colleges that D1 teams schedule.
# How we tell them apart: ESPN gives D1 teams a conference, and D1 teams play a full
# schedule (at least half as many games as a typical busy team). Two exceptions:
#   2021: COVID cut some D1 seasons to as few as 5 games
#   2006-07: ESPN forgot to label Centenary and Birmingham-Southern
con.execute(f"""
CREATE TABLE teams AS
WITH sched AS (
  SELECT season, home_id AS team_id, home_conference_id AS conf FROM {raw('schedule')}
  UNION ALL SELECT season, away_id, away_conference_id FROM {raw('schedule')}),
labeled AS (SELECT season, team_id, max(conf) AS conf FROM sched WHERE conf IS NOT NULL GROUP BY 1, 2),
names AS (SELECT groups_id AS conf, mode(groups_short_name) AS conference FROM {raw('schedule')}
          WHERE groups_is_conference GROUP BY 1),
c AS (
  SELECT season, team_id, any_value(team_location) AS team, any_value(team_name) AS mascot,
         any_value(team_color) AS color, count(DISTINCT game_id) AS games
  FROM {raw('team_box')} GROUP BY 1, 2)
SELECT c.*, coalesce(conference, 'Independent') AS conference
FROM c LEFT JOIN labeled l USING (season, team_id) LEFT JOIN names n ON n.conf = l.conf
QUALIFY (l.team_id IS NOT NULL OR season <= 2007)
    AND games >= CASE WHEN season = 2021 THEN 5
                 ELSE 0.5 * quantile_cont(games, 0.9) OVER (PARTITION BY season) END
""")

# ESPN's older seasons sometimes show the conference a school joined LATER. Your real
# conference is whoever you play conference games against, so take a vote: if most of a
# team's conference opponents are in some other league, that's the team's league. Doing
# it a few times lets corrected teams vote correctly for each other.
for _ in range(4):
    con.execute(f"""
    UPDATE teams SET conference = v.conference FROM (
      SELECT m.season, m.team_id, o.conference
      FROM (SELECT season, home_id AS team_id, away_id AS opp FROM {raw('schedule')} WHERE conference_competition
            UNION ALL SELECT season, away_id, home_id FROM {raw('schedule')} WHERE conference_competition) m
      JOIN teams o ON o.season = m.season AND o.team_id = m.opp
      WHERE m.season <= 2014
      GROUP BY 1, 2, 3
      HAVING count(*) >= 5 QUALIFY count(*) > 0.5 * sum(count(*)) OVER (PARTITION BY m.season, m.team_id)) v
    WHERE teams.season = v.season AND teams.team_id = v.team_id AND teams.conference <> v.conference""")

# The Great West (2010-13) no longer exists, so ESPN has no label for it at all.
con.execute("""UPDATE teams SET conference = 'Great West'
WHERE conference = 'WAC' AND season BETWEEN 2010 AND 2013 AND team IN ('Chicago State', 'Houston Christian', 'NJIT',
  'North Dakota', 'South Dakota', 'Utah Valley', 'UT Rio Grande Valley')""")

print("games...")
con.execute(f"""
CREATE TABLE games AS
SELECT game_id, g.season, season_type, game_date,
       -- the source never marked neutral courts before 2008, so call those unknown
       CASE WHEN g.season >= 2008 THEN coalesce(neutral_site, false) END AS neutral_site,
       coalesce(conference_competition, false)  AS conference_game,
       home_id, home_location AS home, home_score,
       away_id, away_location AS away, away_score,
       home_score - away_score                  AS home_margin,
       h.team_id IS NOT NULL AND a.team_id IS NOT NULL AS d1_game,  -- both teams D1?
       venue_full_name AS venue, attendance, notes_headline AS notes, tournament_id,
       season_type = 3 AND (coalesce(tournament_id, 0) = 22
         OR coalesce(notes_headline ILIKE '%basketball championship%' OR notes_headline ILIKE '%regional play-in%', false)) AS ncaa_tourney
FROM {raw('schedule')} g
LEFT JOIN teams h ON h.season = g.season AND h.team_id = home_id
LEFT JOIN teams a ON a.season = g.season AND a.team_id = away_id
WHERE (h.team_id IS NOT NULL OR a.team_id IS NOT NULL) AND status_type_completed AND home_score + away_score > 0
QUALIFY row_number() OVER (PARTITION BY game_id ORDER BY g.season) = 1  -- drop duplicates
""")

print("team_games...")
# A possession ends in a shot, a turnover or free throws; an offensive rebound keeps
# it alive. Not every free throw ends one (and-ones, 1st of 2), hence the 0.475.
con.execute(f"""
CREATE TABLE team_games AS
WITH b AS (
  SELECT game_id, season, game_date, team_id, team_location AS team, team_home_away AS home_away,
         opponent_team_id AS opp_id, opponent_team_location AS opp,
         team_score AS pts, opponent_team_score AS opp_pts,
         field_goals_made AS fgm, field_goals_attempted AS fga,
         three_point_field_goals_made AS fg3m, three_point_field_goals_attempted AS fg3a,
         free_throws_made AS ftm, free_throws_attempted AS fta,
         offensive_rebounds AS orb, defensive_rebounds AS drb,
         assists AS ast, steals AS stl, blocks AS blk, turnovers AS tov, fouls
  FROM {raw('team_box')}
  WHERE field_goals_attempted > 20          -- a handful of box scores are blank
  QUALIFY row_number() OVER (PARTITION BY game_id, team_id ORDER BY season) = 1),
p AS (SELECT *, fga - orb + tov + 0.475 * fta AS poss1 FROM b)
SELECT a.* EXCLUDE poss1, g.neutral_site, g.conference_game, g.season_type,
       a.pts > a.opp_pts                  AS won,
       o.fgm AS opp_fgm, o.fga AS opp_fga, o.fg3m AS opp_fg3m, o.fg3a AS opp_fg3a,
       o.ftm AS opp_ftm, o.fta AS opp_fta, o.orb AS opp_orb, o.drb AS opp_drb,
       o.ast AS opp_ast, o.stl AS opp_stl, o.blk AS opp_blk, o.tov AS opp_tov, o.fouls AS opp_fouls,
       (a.poss1 + o.poss1) / 2            AS poss,     -- both teams get ~equal possessions
       100 * a.pts / ((a.poss1 + o.poss1) / 2)  AS off_eff,  -- points per 100 possessions
       100 * a.opp_pts / ((a.poss1 + o.poss1) / 2) AS def_eff,
       tb.team_id IS NOT NULL             AS d1_game  -- was the opponent D1 too?
FROM p a
JOIN p o     ON a.game_id = o.game_id AND a.team_id <> o.team_id
JOIN games g ON a.game_id = g.game_id
JOIN teams ta ON ta.season = a.season AND ta.team_id = a.team_id
LEFT JOIN teams tb ON tb.season = a.season AND tb.team_id = a.opp_id
""")

print("results...")
# How each team's season ended: what we'd eventually like the stats to explain.
#
# NCAA tournament: every round is played on its own days (final 1, Final Four 1, all
# others 2). So counting back from the last day tells us each game's round, which
# works even in the older seasons where games weren't labeled.
#
# Conference tournament: the final is the last game two teams from the same conference
# play before the NCAA tournament, so its winner is the champ. (Exceptions: the Ivy had
# no tournament before 2017, and in 2020 COVID cancelled most, so there we need a label.)
con.execute("""
CREATE TABLE results AS
WITH d AS (
  SELECT *, dense_rank() OVER (PARTITION BY season ORDER BY game_date DESC) AS days_back
  FROM games WHERE ncaa_tourney),
r AS (
  SELECT season, home_id, away_id, home_margin,
         CASE WHEN regexp_matches(lower(coalesce(notes, '')), 'first four|play-in|opening round') THEN 0
              WHEN days_back = 1 THEN 6 WHEN days_back = 2 THEN 5 WHEN days_back <= 4 THEN 4
              WHEN days_back <= 6 THEN 3 WHEN days_back <= 8 THEN 2 WHEN days_back <= 10 THEN 1 ELSE 0 END AS rnd
  FROM d),
n AS (
  SELECT season, team_id, max(rnd) AS rnd, bool_or(rnd = 6 AND won) AS title
  FROM (SELECT season, home_id AS team_id, rnd, home_margin > 0 AS won FROM r
        UNION ALL SELECT season, away_id, rnd, home_margin < 0 FROM r) GROUP BY 1, 2),
f AS (
  SELECT g.season, h.conference, g.home_id, g.away_id, g.home_margin > 0 AS home_won
  FROM games g
  JOIN teams h ON h.season = g.season AND h.team_id = g.home_id
  JOIN teams a ON a.season = g.season AND a.team_id = g.away_id AND a.conference = h.conference
  WHERE g.season_type = 2 AND month(g.game_date) = 3 AND h.conference <> 'Independent'
    AND NOT (h.conference = 'Ivy' AND g.season < 2017)
    AND g.season IN (SELECT season FROM d UNION SELECT 2020)
    AND (g.season <> 2020 OR regexp_matches(lower(g.notes), '(^|[^a-z])final( at .*)?$'))
  QUALIFY row_number() OVER (PARTITION BY g.season, h.conference ORDER BY g.game_date DESC, g.game_id DESC) = 1),
cc AS (
  SELECT season, home_id AS team_id, home_won AS champ FROM f UNION ALL SELECT season, away_id, NOT home_won FROM f)
SELECT teams.season, teams.team_id,
  CASE WHEN teams.season NOT IN (SELECT season FROM d) THEN NULL       -- 2020 was cancelled; this year isn't over
       WHEN teams.season = 2021 AND teams.team = 'VCU' THEN 'Round of 64'  -- sent home by COVID, never played
       -- three First Four games are missing from ESPN's data
       WHEN (teams.season, teams.team) IN ((2007, 'Florida A&M'), (2017, 'New Orleans'), (2017, 'Wake Forest'),
            (2017, 'Providence'), (2017, 'North Carolina Central')) AND n.team_id IS NULL THEN 'First Four'
       WHEN n.team_id IS NULL THEN 'Missed' WHEN title THEN 'Champion'
       ELSE ['First Four', 'Round of 64', 'Round of 32', 'Sweet 16', 'Elite 8', 'Final Four', 'Runner-up'][(rnd + 1)::INT]
  END AS ncaa_finish,
  CASE WHEN teams.season IN (SELECT season FROM f) THEN coalesce(champ, false) END AS conf_tourney_champ,
  CASE WHEN teams.season IN (SELECT season FROM f) THEN cc.team_id IS NOT NULL END AS conf_tourney_final,
  ap.ap_rank  -- final AP Top 25; empty means unranked
FROM teams LEFT JOIN n USING (season, team_id) LEFT JOIN cc USING (season, team_id)
LEFT JOIN AP_CSV ap ON ap.season = teams.season AND ap.team = teams.team
""".replace("AP_CSV", f"read_csv('{ROOT}/extra/ap_final.csv')"))

print("player_games...")
con.execute(f"""
CREATE TABLE player_games AS
SELECT game_id, season, game_date, athlete_id AS player_id, athlete_display_name AS player,
       athlete_position_abbreviation AS pos, team_id, team_location AS team,
       opponent_team_location AS opp, starter, minutes, points AS pts,
       field_goals_made AS fgm, field_goals_attempted AS fga,
       three_point_field_goals_made AS fg3m, three_point_field_goals_attempted AS fg3a,
       free_throws_made AS ftm, free_throws_attempted AS fta,
       offensive_rebounds AS orb, defensive_rebounds AS drb, rebounds AS reb,
       assists AS ast, steals AS stl, blocks AS blk, turnovers AS tov, fouls
FROM {raw('player_box')}
WHERE NOT coalesce(did_not_play, false) AND minutes > 0
  AND (season, team_id) IN (SELECT (season, team_id) FROM teams)
QUALIFY row_number() OVER (PARTITION BY game_id, athlete_id ORDER BY season) = 1
""")

print("plays (the big one)...")
con.execute(f"""
CREATE TABLE plays AS
SELECT season, game_id, game_play_number AS play_no, period_number AS period,
       end_game_seconds_remaining AS secs_left, clock_display_value AS clock,
       home_team_id AS home_id, away_team_id AS away_id, home_score, away_score,
       team_id, athlete_id_1 AS player_id, athlete_name_1 AS player,
       type_text AS type, text, shooting_play, scoring_play, score_value,
       coordinate_x AS x, coordinate_y AS y,
       is_field_goal, is_made_shot, is_free_throw, ft_number, ft_attempts,
       -- the raw shot_value column is blank for 2025-26, so work it out instead
       CASE WHEN NOT is_field_goal THEN NULL
            WHEN text ILIKE '%three point%' OR score_value = 3 THEN 3 ELSE 2 END AS shot_value,
       shot_distance, is_assisted, is_transition, is_garbage_time, seconds_into_possession
FROM {raw('pbp')}
WHERE game_id IN (SELECT game_id FROM games)
""")
con.execute("""
CREATE TABLE shots AS
SELECT season, game_id, period, secs_left, team_id, player_id, player, type, x, y,
       shot_distance, shot_value, is_made_shot AS made, is_assisted, is_transition
FROM plays WHERE is_field_goal AND x IS NOT NULL
""")

for (t,) in con.execute("SELECT table_name FROM duckdb_tables() ORDER BY 1").fetchall():
    print(f"  {t:13s}{con.execute(f'SELECT count(*) FROM {t}').fetchall()[0][0]:>12,} rows")
