"""What do national champions have in common, and what has changed about them?

Uses only games BEFORE the NCAA tournament. A champion wins 6 straight in March, so
including those games would make its stats look good because it won.

For every stat we ask three questions:
  level   where did the champ rank among all D1 teams that year?
  trend   does the champ's number move steadily with time? (Spearman correlation: +1 means
          it went up every single year, -1 down every year, 0 no pattern)
  gap     is that just the whole sport changing? So also test champ minus D1 average.
"""
import sys
from pathlib import Path
import duckdb
import numpy as np
import pandas as pd
from scipy.stats import spearmanr

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
from ratings import rate

con = duckdb.connect(str(ROOT / "cbb.duckdb"), read_only=True)
SUM = "pts fgm fga fg3m fg3a ftm fta orb drb ast stl blk tov fouls".split()
sums = ", ".join(f"sum({c}) AS {c}, sum(opp_{c}) AS o_{c}" for c in SUM)
t = con.execute(f"""
SELECT t.season, t.team_id, any_value(t.team) AS team, count(*) AS g, avg(t.won::INT) * 100 AS win_pct, {sums}, sum(poss) AS poss
FROM team_games t JOIN games g USING (game_id) WHERE NOT g.ncaa_tourney AND t.season NOT IN (2020, 2027)
GROUP BY 1, 2""").df()

adj = []
for s in sorted(t.season.unique()):
    g = con.execute("""SELECT t.team_id, opp_id, off_eff, CASE WHEN coalesce(t.neutral_site, false) THEN 0 WHEN home_away = 'home' THEN 1 ELSE -1 END AS home
        FROM team_games t JOIN games g USING (game_id) WHERE t.season = ? AND t.d1_game AND NOT g.ncaa_tourney""", [int(s)]).fetchnumpy()
    r, _ = rate(g["team_id"], g["opp_id"], g["home"], g["off_eff"])
    adj += [(s, i, o, d) for i, (o, d) in r.items()]
t = t.merge(pd.DataFrame(adj, columns=["season", "team_id", "adj_o", "adj_d"]), on=["season", "team_id"])

# Roster make-up, weighted by minutes. "Prior seasons" = D1 seasons played before this one.
# Our data starts in 2006, so earlier careers are invisible: only trust this from 2010 on.
ros = con.execute("""
WITH p AS (SELECT p.season, p.team_id, p.player_id, sum(p.minutes) AS min, sum(p.pts) AS pts, sum(p.fga + 0.475 * p.fta + p.tov) AS plays
           FROM player_games p JOIN games g USING (game_id) WHERE NOT g.ncaa_tourney GROUP BY 1, 2, 3),
h AS (SELECT a.season, a.team_id, a.player_id, count(DISTINCT b.season) AS prior,
        coalesce(bool_or(b.team_id <> a.team_id), false) AS transfer,
        coalesce(bool_or(b.team_id = a.team_id AND b.season = a.season - 1), false) AS returned
      FROM p a LEFT JOIN p b ON b.player_id = a.player_id AND b.season < a.season GROUP BY 1, 2, 3),
r AS (SELECT *, row_number() OVER (PARTITION BY season, team_id ORDER BY min DESC) AS k,
        row_number() OVER (PARTITION BY season, team_id ORDER BY pts DESC) AS kp FROM p JOIN h USING (season, team_id, player_id))
SELECT season, team_id, sum(min * prior) / sum(min) AS experience, 100 * sum(min * transfer::INT) / sum(min) AS transfer_min,
  100 * sum(min * (prior = 0)::INT) / sum(min) AS newcomer_min, 100 * sum(min * returned::INT) / sum(min) AS returning_min,
  100 * sum(min) FILTER (k > 5) / sum(min) AS bench_min, 100 * max(pts) / sum(pts) AS top_scorer_share,
  100 * sum(pts) FILTER (kp <= 3) / sum(pts) AS top3_share
FROM r GROUP BY 1, 2""").df()
t = t.merge(ros, on=["season", "team_id"], how="left")

p = lambda a, b, m=100: m * a / b
M = {  # name: (values, is lower better)
 "Win %": (t.win_pct, 0), "Adj. offense": (t.adj_o, 0), "Adj. defense": (t.adj_d, 1), "Adj. net": (t.adj_o - t.adj_d, 0),
 "Pace": (p(t.poss, t.g, 1), 0), "Points per game": (p(t.pts, t.g, 1), 0), "Opp points per game": (p(t.o_pts, t.g, 1), 1),
 "FG%": (p(t.fgm, t.fga), 0), "2P%": (p(t.fgm - t.fg3m, t.fga - t.fg3a), 0), "3P%": (p(t.fg3m, t.fg3a), 0), "FT%": (p(t.ftm, t.fta), 0),
 "eFG%": (p(t.fgm + .5 * t.fg3m, t.fga), 0), "TS%": (p(t.pts, 2 * (t.fga + .475 * t.fta)), 0), "3PA rate": (p(t.fg3a, t.fga), 0), "FT rate": (p(t.fta, t.fga), 0),
 "TOV%": (p(t.tov, t.poss), 1), "ORB%": (p(t.orb, t.orb + t.o_drb), 0), "AST rate": (p(t.ast, t.fgm), 0),
 "Opp FG%": (p(t.o_fgm, t.o_fga), 1), "Opp 2P%": (p(t.o_fgm - t.o_fg3m, t.o_fga - t.o_fg3a), 1), "Opp 3P%": (p(t.o_fg3m, t.o_fg3a), 1), "Opp eFG%": (p(t.o_fgm + .5 * t.o_fg3m, t.o_fga), 1),
 "Opp 3PA rate": (p(t.o_fg3a, t.o_fga), 1), "Opp FT rate": (p(t.o_fta, t.o_fga), 1), "Opp TOV%": (p(t.o_tov, t.poss), 0), "DRB%": (p(t.drb, t.drb + t.o_orb), 0),
 "STL%": (p(t.stl, t.poss), 0), "BLK%": (p(t.blk, t.o_fga - t.o_fg3a), 0), "Fouls per game": (p(t.fouls, t.g, 1), 1),
 "Bench minutes %": (t.bench_min, 0), "Top scorer's share of points": (t.top_scorer_share, 0), "Top 3 scorers' share": (t.top3_share, 0),
 "Experience (prior D1 seasons)": (t.experience, 0), "Minutes from transfers %": (t.transfer_min, 0), "Minutes from first-year players %": (t.newcomer_min, 0), "Returning minutes %": (t.returning_min, 0)}
ROSTER = {"Experience (prior D1 seasons)", "Minutes from transfers %", "Minutes from first-year players %", "Returning minutes %"}
X = pd.DataFrame({k: v for k, (v, _) in M.items()}); ID = t[["season", "team_id", "team"]]
fin = con.execute("SELECT season, team_id, ncaa_finish FROM results").df()
ID = ID.merge(fin, on=["season", "team_id"], how="left")
champ = (ID.ncaa_finish == "Champion").values
if __name__ == "__main__":
    rows = []
    for k, (v, low) in M.items():
        d = pd.DataFrame({"season": ID.season, "v": v, "c": champ})
        d["rank"] = d.groupby("season").v.rank(ascending=bool(low), method="min")
        c = d[d.c].set_index("season").sort_index()
        if k in ROSTER: c = c[c.index >= 2010]
        avg = d.groupby("season").v.mean().loc[c.index]
        r1, p1 = spearmanr(c.index, c.v); r2, p2 = spearmanr(c.index, c.v - avg); r3, _ = spearmanr(c.index, avg)
        slope = np.polyfit(c.index, c.v, 1)[0] * 10
        rows.append((k, len(c), c["rank"].median(), c["rank"].max(), r1, p1, slope, r3, r2, p2, c.v.iloc[:5].mean(), c.v.iloc[-5:].mean()))
    R = pd.DataFrame(rows, columns="stat n med_rank worst_rank trend p per_decade d1_trend gap_trend gap_p first5 last5".split())
    pd.set_option("display.width", 220)
    print(R.sort_values("trend", key=abs, ascending=False).round(3).to_string(index=False))
    print(R.sort_values("med_rank").head(14)[["stat", "med_rank", "worst_rank"]].to_string(index=False))
    show = ["Adj. net", "Adj. offense", "Adj. defense", "2P%", "eFG%", "3PA rate", "TOV%", "ORB%", "Opp 2P%", "Minutes from transfers %", "Experience (prior D1 seasons)", "Returning minutes %", "Minutes from first-year players %"]
    print(pd.concat([ID.loc[champ, ["season", "team"]], X.loc[champ, show]], axis=1).sort_values("season").round(1).to_string(index=False))
