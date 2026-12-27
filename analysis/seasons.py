"""How has the game changed? One row per season.

Points per shot = make % x what the shot is worth. It lets you compare a 34%
three (1.02) with a 50% two (1.00) fairly.
"""
from common import ask, save

save("seasons", ask("""
SELECT season,
       100.0 * sum(fg3a) / sum(fga)                          AS three_rate,
       3.0 * sum(fg3m) / sum(fg3a)                           AS pps_three,
       2.0 * sum(fgm - fg3m) / sum(fga - fg3a)               AS pps_two,
       avg(off_eff)                                          AS efficiency,
       -- Home edge: conference regular season only. Those opponents play each other
       -- home AND away, so good teams buying easy home games can't skew it.
       CASE WHEN season BETWEEN 2008 AND 2026 THEN
         avg(pts - opp_pts) FILTER (home_away = 'home' AND conference_game
                                    AND NOT neutral_site AND season_type = 2) END AS home_edge,
       count(*) // 2                                         AS games
FROM team_games WHERE d1_game
GROUP BY season ORDER BY season"""))
