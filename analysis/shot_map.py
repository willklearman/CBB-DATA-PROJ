"""Where do shots come from, and which spots pay? (2025-26 and 2026-27)

Both baskets are folded onto one: shots at the far end are rotated 180 degrees.
Then we chop the floor into 1-foot squares and count.
"""
from common import ask, save

cells = ask("""
WITH s AS (
  SELECT 47 - abs(x) AS from_baseline,
         CASE WHEN x < 0 THEN -y ELSE y END AS side,
         made, shot_value
  FROM shots WHERE season >= 2026)
SELECT floor(from_baseline)::INT AS depth, side::INT AS side,
       count(*) AS shots,
       100 * avg(made::INT) AS make_pct,
       avg(made::INT * shot_value) AS pps
FROM s WHERE from_baseline < 34
GROUP BY 1, 2 HAVING count(*) >= 40 ORDER BY 1, 2""")
save("shot_map", cells)

save("shot_distance", ask("""
SELECT CASE WHEN shot_value = 3 THEN 'Three' WHEN shot_distance <= 4 THEN 'At the rim'
            WHEN shot_distance <= 10 THEN 'Short (5-10 ft)' ELSE 'Mid-range (11+ ft)' END AS zone,
       count(*) AS shots, 100.0 * count(*) / sum(count(*)) OVER () AS share,
       100 * avg(made::INT) AS make_pct, avg(made::INT * shot_value) AS pps
FROM shots WHERE season >= 2026 GROUP BY 1 ORDER BY pps DESC"""))
