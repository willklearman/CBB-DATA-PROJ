"""How safe is a lead? And does trailing at halftime fire teams up?

We only trust games where the play-by-play's last score matches the official final.
"""
from common import ask, save

GOOD = """
good AS (
  SELECT g.game_id, g.season, g.home_id, g.home, g.away, g.home_margin
  FROM (SELECT game_id, max(home_score) h, max(away_score) a FROM plays GROUP BY 1) p
  JOIN games g USING (game_id)
  JOIN teams t1 ON t1.season = g.season AND t1.team_id = g.home_id
  JOIN teams t2 ON t2.season = g.season AND t2.team_id = g.away_id
  WHERE p.h = g.home_score AND p.a = g.away_score AND g.home_margin <> 0)"""

# For every game, the score at each minute mark. max() works because scores only go
# up: the biggest score seen by then IS the current score.
marks = ask(f"""
WITH {GOOD},
m AS (
  SELECT game_id, ceil(secs_left / 60.0)::INT AS mins_left,
         max(home_score) AS h, max(away_score) AS a
  FROM plays WHERE period <= 2 GROUP BY 1, 2),
run AS (
  SELECT game_id, mins_left, max(h) OVER w - max(a) OVER w AS lead
  FROM (SELECT game_id, unnest(range(1, 40)) AS mins_left FROM good) grid
  LEFT JOIN (SELECT game_id, mins_left - 1 AS mins_left, h, a FROM m) USING (game_id, mins_left)
  WINDOW w AS (PARTITION BY game_id ORDER BY mins_left DESC))
SELECT mins_left, least(abs(lead), 30) AS lead, count(*) AS games,
       100 * avg((sign(lead) = sign(home_margin))::INT) AS win_pct
FROM run JOIN good USING (game_id) WHERE lead <> 0
GROUP BY 1, 2 HAVING count(*) >= 30 ORDER BY 1, 2""")
save("leads", marks)

save("halftime", ask(f"""
WITH {GOOD},
h AS (SELECT game_id, max(home_score) - max(away_score) AS lead FROM plays WHERE period = 1 GROUP BY 1),
r AS (SELECT lead, (home_margin > 0)::INT AS won FROM h JOIN good USING (game_id))
SELECT lead, count(*) AS games, 100 * avg(won) AS home_win_pct,
       -- margin of error (95%): how far off could luck alone put us?
       100 * 1.96 * sqrt(avg(won) * (1 - avg(won)) / count(*)) AS moe
FROM r WHERE abs(lead) <= 10 GROUP BY 1 ORDER BY 1"""))

save("comebacks", ask(f"""
WITH {GOOD},
low AS (SELECT game_id, max(home_score - away_score) AS home_up, max(away_score - home_score) AS away_up
        FROM plays GROUP BY 1)
SELECT season, CASE WHEN home_margin > 0 THEN home ELSE away END AS winner,
       CASE WHEN home_margin > 0 THEN away ELSE home END AS loser,
       CASE WHEN home_margin > 0 THEN away_up ELSE home_up END AS deficit
FROM low JOIN good USING (game_id) ORDER BY deficit DESC LIMIT 15"""))
