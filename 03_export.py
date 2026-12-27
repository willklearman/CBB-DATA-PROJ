"""Step 3: work out season stats and export files anyone can open.

browser/data/  season-by-season player and team stats for the website
download/      spreadsheets to keep (everything except the 33M-row plays table)
Add --site to also put the spreadsheets on the website as a download.

The website works out simple stats (per game, FG%...) itself from these totals. The
ones needing teammates' and opponents' numbers are worked out here:
  usage   share of the team's possessions a player ended while on the floor
  ast_p   share of teammates' baskets he assisted while on the floor
  orb_p   share of available offensive rebounds he grabbed while on the floor
          (same idea for drb_p, trb_p, stl_p, blk_p)
"""
import json
import shutil
import sys
import zipfile
from pathlib import Path
import duckdb
from ratings import rate

ROOT = Path(__file__).parent
DATA = ROOT / "browser" / "data"
con = duckdb.connect(str(ROOT / "cbb.duckdb"), read_only=True)
for d in (DATA, ROOT / "download" / "player_games"):
    d.mkdir(parents=True, exist_ok=True)
seasons = [s for (s,) in con.execute("SELECT DISTINCT season FROM team_games ORDER BY 1 DESC").fetchall()]

# --- shot zones (location data is only near-complete from 2025-26 on) ---
con.execute("""
CREATE TEMP TABLE zones AS
SELECT season, game_id, team_id, player_id, made::INT AS made, coalesce(is_assisted, false)::INT AS assisted,
       CASE WHEN shot_value = 3 THEN 'three'
            WHEN shot_distance <= 4 OR type IN ('LayUpShot', 'DunkShot', 'TipShot') THEN 'rim'
            ELSE 'mid' END AS zone
FROM shots WHERE season >= 2026""")
ZONE = """count(*) AS locs, count(*) FILTER (zone = 'rim') AS rim_a, sum(made) FILTER (zone = 'rim') AS rim_m,
  count(*) FILTER (zone = 'mid') AS mid_a, sum(made) FILTER (zone = 'mid') AS mid_m,
  sum(made) AS loc_m, sum(assisted * made) AS assisted_m"""

# --- players: one row per player, team and season ---
con.execute(f"""
CREATE TEMP TABLE player_seasons AS
WITH mins AS (SELECT game_id, team_id, sum(minutes) / 5 AS tm FROM player_games GROUP BY 1, 2),
z AS (SELECT season, team_id, player_id, {ZONE} FROM zones GROUP BY 1, 2, 3),
s AS (
  SELECT p.season, p.player_id, p.team_id, arg_max(p.player, p.game_date) AS player, mode(p.pos) AS pos,
         count(*) AS g, sum(p.starter::INT) AS gs, sum(p.minutes) AS min, sum(p.pts) AS pts,
         sum(p.fgm) AS fgm, sum(p.fga) AS fga, sum(p.fg3m) AS fg3m, sum(p.fg3a) AS fg3a,
         sum(p.ftm) AS ftm, sum(p.fta) AS fta, sum(p.orb) AS orb, sum(p.drb) AS drb, sum(p.ast) AS ast,
         sum(p.stl) AS stl, sum(p.blk) AS blk, sum(p.tov) AS tov, sum(p.fouls) AS pf,
         -- share of each game he played, times what the team did in that game
         sum(p.minutes / tm * (t.fga + 0.475 * t.fta + t.tov)) AS on_plays,
         sum(p.minutes / tm * t.fgm) AS on_fgm,
         sum(p.minutes / tm * (t.orb + t.opp_drb)) AS on_orb,
         sum(p.minutes / tm * (t.drb + t.opp_orb)) AS on_drb,
         sum(p.minutes / tm * t.poss) AS on_poss,
         sum(p.minutes / tm * (t.opp_fga - t.opp_fg3a)) AS on_opp2
  FROM player_games p LEFT JOIN mins USING (game_id, team_id) LEFT JOIN team_games t USING (game_id, team_id)
  GROUP BY 1, 2, 3)
SELECT s.season, s.player_id AS id, player AS name, s.team_id AS tid, teams.team, conference AS conf,
  CASE WHEN pos IN ('PG', 'SG') THEN 'G' WHEN pos IN ('SF', 'PF') THEN 'F' WHEN pos IN ('G', 'F', 'C', 'G-F', 'F-C') THEN pos END AS pos,
  g, CASE WHEN s.season >= 2014 THEN gs END AS gs,  -- starters weren't recorded reliably before
  min::INT AS min, pts, fgm, fga, fg3m, fg3a, ftm, fta, orb, drb, ast, stl, blk, tov, pf,
  round(100 * (fga + 0.475 * fta + tov) / nullif(on_plays, 0), 1) AS usage,
  round(100 * ast / nullif(on_fgm - fgm, 0), 1) AS ast_p,
  round(100 * orb / nullif(on_orb, 0), 1) AS orb_p, round(100 * drb / nullif(on_drb, 0), 1) AS drb_p,
  round(100 * (orb + drb) / nullif(on_orb + on_drb, 0), 1) AS trb_p,
  round(100 * stl / nullif(on_poss, 0), 1) AS stl_p, round(100 * blk / nullif(on_opp2, 0), 1) AS blk_p,
  locs, rim_a, rim_m, mid_a, mid_m, loc_m, assisted_m
FROM s JOIN teams USING (season, team_id) LEFT JOIN z USING (season, team_id, player_id)""")
# on_plays etc. count all five players' share, so usage of 20% is average

# --- teams: one row per team and season ---
con.execute("CREATE TEMP TABLE adjusted (season INT, team_id INT, adj_o DOUBLE, adj_d DOUBLE)")
for s in seasons:
    g = con.execute("""SELECT team_id, opp_id, off_eff, CASE WHEN coalesce(neutral_site, false) THEN 0
                       WHEN home_away = 'home' THEN 1 ELSE -1 END AS home
                       FROM team_games WHERE season = ? AND d1_game""", [s]).fetchnumpy()
    if len(g["team_id"]):
        r, _ = rate(g["team_id"], g["opp_id"], g["home"], g["off_eff"])
        con.executemany("INSERT INTO adjusted VALUES (?, ?, ?, ?)", [(s, i, float(o), float(d)) for i, (o, d) in r.items()])
STATS = ["pts", "fgm", "fga", "fg3m", "fg3a", "ftm", "fta", "orb", "drb", "ast", "stl", "blk", "tov", "fouls"]
sums = ", ".join(f"sum({c}) AS {c}, sum(opp_{c}) AS o_{c}" for c in STATS)
con.execute(f"""
CREATE TEMP TABLE team_seasons AS
WITH mins AS (SELECT game_id, team_id, sum(minutes) AS m FROM player_games GROUP BY 1, 2),
t AS (SELECT season, team_id, count(*) AS g, sum(won::INT) AS w,
        sum(won::INT) FILTER (conference_game) AS cw, count(*) FILTER (conference_game) AS cg,
        {sums}, round(sum(poss), 1) AS poss,
        sum(coalesce(greatest(40, 5 * round(m / 25)), 40)) AS mins  -- 40 a game, plus overtimes
      FROM team_games LEFT JOIN mins USING (game_id, team_id) GROUP BY 1, 2),
sos AS (SELECT t.season, t.team_id, avg(a.adj_o - a.adj_d) AS sos FROM team_games t
        JOIN adjusted a ON a.season = t.season AND a.team_id = t.opp_id WHERE d1_game GROUP BY 1, 2),
z AS (SELECT season, team_id, {ZONE} FROM zones GROUP BY 1, 2),
oz AS (SELECT t.season, t.team_id, count(*) AS o_locs, count(*) FILTER (zone = 'rim') AS o_rim_a,
         sum(made) FILTER (zone = 'rim') AS o_rim_m, count(*) FILTER (zone = 'mid') AS o_mid_a,
         sum(made) FILTER (zone = 'mid') AS o_mid_m
       FROM team_games t JOIN zones z ON z.game_id = t.game_id AND z.team_id = t.opp_id GROUP BY 1, 2)
SELECT teams.season, teams.team_id AS tid, teams.team, teams.mascot, conference AS conf, t.* EXCLUDE (season, team_id),
  ap_rank, ncaa_finish, conf_tourney_champ::INT AS conf_champ, conf_tourney_final::INT AS conf_final,
  round(adj_o, 1) AS adj_o, round(adj_d, 1) AS adj_d, round(sos, 1) AS sos,
  z.* EXCLUDE (season, team_id), oz.* EXCLUDE (season, team_id)
FROM t JOIN teams USING (season, team_id) JOIN results USING (season, team_id) LEFT JOIN adjusted USING (season, team_id)
LEFT JOIN sos USING (season, team_id) LEFT JOIN z USING (season, team_id) LEFT JOIN oz USING (season, team_id)
ORDER BY teams.season DESC, teams.team""")


def export(q, path):
    con.execute(f"COPY ({q}) TO '{path}' (HEADER)")


for s in seasons:
    export(f"SELECT * FROM player_seasons WHERE season = {s} ORDER BY pts DESC, id", DATA / f"players_{s}.csv")
    export(f"SELECT * FROM player_games WHERE season = {s} ORDER BY game_date, game_id, team, pts DESC",
           ROOT / "download" / "player_games" / f"player_games_{s}.csv")
export("SELECT * FROM team_seasons", DATA / "teams.csv")
# everyone who ever played, for the search box
export("""SELECT id, arg_max(name, season) AS name, arg_max(team, season) AS team, min(season) AS first, max(season) AS last
          FROM player_seasons GROUP BY id ORDER BY sum(pts) DESC""", DATA / "index.csv")
for t in ("player_seasons", "team_seasons", "games", "team_games"):
    export(f"SELECT * FROM {t}", ROOT / "download" / f"{t}.csv")
with zipfile.ZipFile(ROOT / "download" / "cbb_spreadsheets.zip", "w", zipfile.ZIP_DEFLATED, compresslevel=5) as z:
    for f in sorted((ROOT / "download").rglob("*.csv")):
        z.write(f, f.relative_to(ROOT / "download"))

info = {"seasons": seasons, "through": str(con.execute("SELECT max(game_date) FROM games").fetchall()[0][0])}
if "--site" in sys.argv:
    shutil.copy(ROOT / "download" / "cbb_spreadsheets.zip", DATA)
    info["zip"] = "data/cbb_spreadsheets.zip"
(DATA / "info.json").write_text(json.dumps(info))
print("Exported through", info["through"])
