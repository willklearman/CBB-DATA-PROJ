"""Which things that teams can control go along with getting better?

Test 1 (year to year): when a team changes X from one season to the next, does its rating move?
  Comparing a team with itself cancels out what stays fixed (money, fame, conference, building).
  X comes from half of the team's games and the rating from the OTHER half, so one hot night
  can't push both. Last year's rating is held equal, because very good and very bad teams
  tend to drift back toward average anyway.
Test 2 (March): in NCAA tournament games, does having more X than the opponent win more games
  than the two teams' ratings say it should?

This is still a pattern in past data, not an experiment.
"""
import sys
from pathlib import Path
import duckdb
import numpy as np
import pandas as pd

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
from ratings import rate

con = duckdb.connect(str(ROOT / "cbb.duckdb"), read_only=True)
con.execute("SET threads=4")
# every pre-tournament game, split into odd and even games for each team
con.execute("""CREATE TEMP TABLE tg AS
SELECT t.*, row_number() OVER (PARTITION BY t.season, t.team_id ORDER BY t.game_date, t.game_id) % 2 AS half
FROM team_games t JOIN games g USING (game_id) WHERE NOT g.ncaa_tourney AND t.season <> 2027""")
# shots by zone from play-by-play: at the rim (layup, dunk, tip), three, or midrange (everything else)
con.execute("""CREATE TEMP TABLE zones AS
SELECT game_id, team_id, count(*) AS n, sum(z = 'rim') AS rim, sum(z = 'mid') AS mid, sum(z = 'three') AS three,
  sum(made AND z = 'rim') AS rim_m, sum(made AND z = 'mid') AS mid_m, sum(made AND z = 'three') AS three_m
FROM (SELECT game_id, team_id, is_made_shot AS made, CASE WHEN type ILIKE '%three%' OR text ILIKE '%three point%' OR shot_value = 3 THEN 'three'
        WHEN type ILIKE '%layup%' OR type ILIKE '%dunk%' OR type ILIKE '%tip%' THEN 'rim' ELSE 'mid' END AS z
      FROM plays WHERE shooting_play AND NOT coalesce(is_free_throw, false) AND type NOT ILIKE '%free%' AND team_id IS NOT NULL)
GROUP BY 1, 2 HAVING count(*) >= 30""")
if __name__ == "__main__":
    print(con.execute("""SELECT CASE WHEN season < 2016 THEN '2006-15' ELSE '2016-26' END era, round(sum(rim_m)*2/sum(rim),2) rim, round(sum(mid_m)*2/sum(mid),2) mid, round(sum(three_m)*3/sum(three),2) three
      FROM zones JOIN games USING (game_id) GROUP BY 1 ORDER BY 1""").df().to_string(index=False))
con.execute("""CREATE TEMP TABLE bench AS
SELECT p.game_id, p.team_id, sum(minutes) AS m, sum(minutes) FILTER (k > 5) AS b, sum(minutes) FILTER (k > 7) AS deep, max(pts) AS top, sum(pts) AS pts
FROM (SELECT *, row_number() OVER (PARTITION BY game_id, team_id ORDER BY minutes DESC) AS k FROM player_games) p GROUP BY 1, 2""")
con.execute("""CREATE TEMP TABLE prior AS
WITH p AS (SELECT season, team_id, player_id, sum(minutes) m FROM player_games GROUP BY 1, 2, 3)
SELECT a.season, a.team_id, 100 * sum(a.m * (EXISTS (SELECT 1 FROM p b WHERE b.player_id = a.player_id AND b.team_id = a.team_id AND b.season = a.season - 1))::INT) / sum(a.m) AS returning_min,
  100 * sum(a.m * (EXISTS (SELECT 1 FROM p b WHERE b.player_id = a.player_id AND b.team_id <> a.team_id AND b.season = a.season - 1))::INT) / sum(a.m) AS new_transfer_min
FROM p a GROUP BY 1, 2""")


def levers(where):
    """Every lever for each team-season, using only the games in `where`."""
    d = con.execute(f"""SELECT season, team_id, count(*) g, 100.0*sum(fg3a)/sum(fga) threes, 100.0*sum(orb)/sum(orb+opp_drb) orb, 100.0*sum(drb)/sum(drb+opp_orb) drb,
      100.0*sum(tov)/sum(poss) tov, 100.0*sum(opp_tov)/sum(poss) forced, 100.0*sum(fta)/sum(fga) ftr, 100.0*sum(opp_fta)/sum(opp_fga) opp_ftr, 100.0*sum(ftm)/sum(fta) ft_pct,
      100.0*sum(opp_fg3a)/sum(opp_fga) opp_threes, avg(poss) pace, 100.0*sum(ast)/sum(fgm) assisted FROM tg WHERE {where} GROUP BY 1, 2""").df()
    z = con.execute(f"""SELECT tg.season, tg.team_id, count(*) zg, 100.0*sum(a.mid)/sum(a.n) mid, 100.0*sum(a.rim)/sum(a.n) rim, 100.0*sum(b.mid)/sum(b.n) opp_mid, 100.0*sum(b.rim)/sum(b.n) opp_rim
      FROM tg JOIN zones a ON a.game_id = tg.game_id AND a.team_id = tg.team_id JOIN zones b ON b.game_id = tg.game_id AND b.team_id = tg.opp_id WHERE {where} GROUP BY 1, 2""").df()
    # rotation: close games only, because blowouts empty the bench
    r = con.execute(f"""SELECT tg.season, tg.team_id, 100.0*sum(b.b)/sum(b.m) bench, 100.0*sum(b.top)/sum(b.pts) top_scorer FROM tg JOIN bench b USING (game_id, team_id)
      WHERE {where} AND abs(tg.pts - tg.opp_pts) <= 12 AND b.m BETWEEN 195 AND 260 GROUP BY 1, 2 HAVING count(*) >= 4""").df()
    k = ["season", "team_id"]
    d = d.merge(z[z.zg >= 6], on=k, how="left").merge(r, on=k, how="left").merge(con.execute("SELECT * FROM prior").df(), on=k, how="left")
    d["experienced"] = d.returning_min + d.new_transfer_min  # played D1 last season, here or elsewhere
    d.loc[d.season == 2006, ["returning_min", "new_transfer_min", "experienced"]] = np.nan
    return d.drop(columns=["g", "zg"])


def net(where):
    out = []
    for s in con.execute("SELECT DISTINCT season FROM tg ORDER BY 1").fetchall():
        g = con.execute(f"""SELECT team_id, opp_id, off_eff, CASE WHEN coalesce(neutral_site, false) THEN 0 WHEN home_away = 'home' THEN 1 ELSE -1 END AS home
          FROM tg WHERE season = {s[0]} AND d1_game AND {where}""").fetchnumpy()
        r, _ = rate(g["team_id"], g["opp_id"], g["home"], g["off_eff"])
        out += [(s[0], i, o - d, o, d) for i, (o, d) in r.items()]
    return pd.DataFrame(out, columns=["season", "team_id", "net", "off", "def"])


NAMES = {"mid": "Midrange share of shots", "rim": "Rim share of shots", "threes": "Three-point share of shots", "orb": "Offensive rebound rate", "drb": "Defensive rebound rate",
         "tov": "Turnover rate", "forced": "Turnovers forced", "ftr": "Free throws drawn", "opp_ftr": "Free throws given up", "ft_pct": "Free throw %", "opp_threes": "Threes allowed (share)",
         "opp_mid": "Midrange forced (share)", "opp_rim": "Rim shots allowed (share)", "pace": "Pace", "assisted": "Share of baskets assisted", "bench": "Bench minutes (close games)",
         "experienced": "Minutes from players with D1 experience",
         "top_scorer": "Reliance on top scorer", "returning_min": "Returning players' minutes", "new_transfer_min": "New transfers' minutes"}


def ols(y, A, cl):
    A = np.column_stack([np.ones(len(y)), A]); inv = np.linalg.inv(A.T @ A); b = inv @ A.T @ y; e = (y - A @ b)[:, None] * A
    S = pd.DataFrame(e).groupby(cl).sum().values
    return b, np.sqrt(np.diag(inv @ S.T @ S @ inv))


def changes(d, cols):
    """Center on the season's average (the whole sport drifts), then take year-over-year change."""
    d = d.copy(); d[cols] = d[cols] - d.groupby("season")[cols].transform("mean")
    p = d.assign(season=d.season + 1 + (d.season == 2019).astype(int) * 0)
    return d.merge(p, on=["season", "team_id"], suffixes=("", "_p"))


if __name__ == "__main__":
    K = list(NAMES); L = [levers("half = 0"), levers("half = 1")]; N = [net("half = 0"), net("half = 1")]; F = levers("true")
    full = changes(F, K); size = {k: (full[k] - full[k + "_p"]).std() for k in K}
    rows = []
    for k in K:
        est = []
        for tgt in ("net", "off", "def"):
            ys, As, cs = [], [], []
            for h in (0, 1):
                m = changes(L[h].merge(N[1 - h], on=["season", "team_id"]), K + ["net", "off", "def"]).dropna(subset=[k, k + "_p"])
                ys.append((m[tgt] - m[tgt + "_p"]).values); As.append(np.column_stack([m[k] - m[k + "_p"], m[tgt + "_p"]])); cs.append(m.team_id.values)
            b, se = ols(np.concatenate(ys), np.vstack(As), np.concatenate(cs)); est += [b[1] * size[k], se[1] * size[k]]
        rows.append((NAMES[k], len(ys[0]), size[k], est[0], est[0] / est[1], est[2], est[4]))
    R = pd.DataFrame(rows, columns=["lever", "n", "typical change", "net effect", "t", "offense", "defense (- is good)"]).sort_values("net effect", key=abs, ascending=False)
    pd.set_option("display.width", 200); print(R.round(2).to_string(index=False))

    # Test 2: NCAA tournament games
    A = net("true"); T = F.merge(A, on=["season", "team_id"])
    g = con.execute("SELECT season, home_id a, away_id b, (home_margin > 0)::INT won FROM games WHERE ncaa_tourney AND season <> 2027").df()
    rng = np.random.default_rng(0); f = rng.random(len(g)) < .5  # random order so 'home' means nothing
    g.loc[f, ["a", "b"]] = g.loc[f, ["b", "a"]].values; g.loc[f, "won"] = 1 - g.won[f]
    g = g.merge(T.add_suffix("_a"), left_on=["season", "a"], right_on=["season_a", "team_id_a"]).merge(T.add_suffix("_b"), left_on=["season", "b"], right_on=["season_b", "team_id_b"])
    def logit(X, y):
        b = np.zeros(X.shape[1])
        for _ in range(30):
            p = 1 / (1 + np.exp(-X @ b)); H = X.T @ (X * (p * (1 - p))[:, None]); b += np.linalg.solve(H, X.T @ (y - p))
        return b, np.sqrt(np.diag(np.linalg.inv(H)))
    rows = []
    for k in K:
        q = g.dropna(subset=[k + "_a", k + "_b"]); sd = (q[k + "_a"] - q[k + "_b"]).std()
        b, se = logit(np.column_stack([q.net_a - q.net_b, (q[k + "_a"] - q[k + "_b"]) / sd]), q.won.values)
        rows.append((NAMES[k], len(q), sd, b[1], b[1] / se[1], 100 * (1 / (1 + np.exp(-b[1])) - .5)))
    print(pd.DataFrame(rows, columns=["lever", "games", "typical gap", "coef", "z", "win% bonus in an even game"]).sort_values("z", key=abs, ascending=False).round(2).to_string(index=False))
