"""The trend scanner: test thousands of possible trends, keep the real ones, rank them by how cool they are.

    python 04_find_trends.py              scan, then write trends/ideas.csv and charts of the best ones
    python 04_find_trends.py --scramble   run on scrambled data, to see how many fake trends sneak through

How it avoids fooling itself. Test thousands of things and plenty look amazing by pure luck. So:
  1. FIND      a pattern has to be strong in the first set of seasons (up to 2016)
  2. CONFIRM   it has to show up again, in the same direction, in seasons it has never seen (2017 on)
  3. SCRAMBLE  mix up which team has which stat and rerun: anything it "finds" then is fake

Six kinds of question ("families"):
  drift    how has a group (champions, tournament teams, a conference...) changed over the years?
  lever    when a team changes X from one year to the next, does it get better?
  early    which numbers through mid-January tell you a team will be better or worse than it looks?
  next     which numbers tell you a team will improve or drop next season?
  player   which of a player's numbers predict something else about them next season?
  march    between equal teams, what helps in the NCAA tournament? (also catches popular beliefs that are wrong)
"""
import sys
from pathlib import Path
import duckdb
import numpy as np
import pandas as pd
from scipy.stats import norm, rankdata
from ratings import rate

ROOT = Path(__file__).parent
SPLIT = 2016            # find in seasons up to here, confirm in the ones after
SCRAMBLE = "--scramble" in sys.argv
rng = np.random.default_rng(7)

# column: (name people understand, topic, which way is good (0 = neither), can a team choose it?)
TEAM = {
    "net": ("overall rating", "result", 1, 0), "off": ("offensive rating", "result", 1, 0), "def": ("defensive rating (points allowed)", "result", -1, 0),
    "threes": ("share of shots that are threes", "shot choice", 0, 1), "mid": ("share of shots from midrange", "shot choice", 0, 1), "rim": ("share of shots at the rim", "shot choice", 0, 1),
    "ftr": ("free throws drawn per 100 shots", "shot choice", 1, 1), "fg3": ("three-point percentage", "shooting", 1, 0), "fg2": ("two-point percentage", "shooting", 1, 0),
    "ft": ("free throw percentage", "shooting", 1, 0), "tov": ("turnover rate", "ball control", -1, 1), "assisted": ("share of baskets assisted", "ball control", 1, 1),
    "orb": ("offensive rebound rate", "rebounding", 1, 1), "drb": ("defensive rebound rate", "rebounding", 1, 1), "forced": ("turnovers forced", "defense", 1, 1),
    "stl": ("steal rate", "defense", 1, 1), "blk": ("block rate", "defense", 1, 0), "ofg3": ("opponents' three-point percentage", "opponent shooting", -1, 0),
    "ofg2": ("opponents' two-point percentage", "opponent shooting", -1, 0), "oft": ("opponents' free throw percentage", "opponent shooting", -1, 0),
    "othrees": ("share of opponents' shots that are threes", "defense", -1, 1), "oftr": ("free throws given up per 100 shots", "defense", -1, 1),
    "omid": ("share of opponents' shots from midrange", "defense", 0, 1), "pace": ("pace", "style", 0, 1), "bench": ("bench share of minutes", "lineup", 0, 1),
    "star": ("top scorer's share of points", "lineup", 0, 1), "returning": ("minutes from returning players", "roster", 1, 1), "transfers": ("minutes from new transfers", "roster", 0, 1),
    "luck": ("wins above what its scores deserve", "luck", 1, 0), "swing": ("how up-and-down it is from game to game", "style", 0, 0),
    "form": ("how hot it is over the last 10 games", "form", 1, 0), "tilt": ("lean toward offense over defense", "style", 0, 1), "sos": ("schedule strength", "schedule", 0, 1)}
PLAYER = {
    "pts": ("points per 40 minutes", "scoring", 1), "usg": ("share of plays used", "scoring", 0), "fg3": ("three-point percentage", "shooting", 1), "fg2": ("two-point percentage", "finishing", 1),
    "ft": ("free throw percentage", "touch", 1), "threes": ("share of shots that are threes", "shot choice", 0), "ftr": ("free throws drawn per 100 shots", "contact", 1),
    "orb": ("offensive rebounds per 40", "rebounding", 1), "drb": ("defensive rebounds per 40", "rebounding", 1), "ast": ("assists per 40", "passing", 1),
    "tov": ("turnovers per 40", "ball control", -1), "stl": ("steals per 40", "defense", 1), "blk": ("blocks per 40", "defense", 1), "pf": ("fouls per 40", "fouls", -1), "mpg": ("minutes per game", "role", 1)}
# popular beliefs about March: we report these even when the answer is "nope"
BELIEFS = {"form": "being hot going into March", "returning": "having your players back from last year", "tilt": "being built on offense instead of defense", "ft": "good free throw shooting",
           "threes": "relying on threes", "star": "having one go-to scorer", "bench": "having a deep bench", "tov": "taking care of the ball", "orb": "crashing the offensive boards",
           "swing": "being unpredictable from game to game", "pace": "playing fast", "luck": "winning close games all year", "sos": "a tough schedule"}

con = duckdb.connect(str(ROOT / "cbb.duckdb"), read_only=True)
con.execute("SET threads=4")
LAST = con.execute("SELECT max(season) FROM results WHERE ncaa_finish = 'Champion'").fetchone()[0]


def load():
    con.execute(f"""CREATE TEMP TABLE tg AS SELECT t.*, (month(t.game_date) BETWEEN 9 AND 12 OR (month(t.game_date) = 1 AND day(t.game_date) <= 15)) AS early
      FROM team_games t JOIN games g USING (game_id) WHERE NOT g.ncaa_tourney AND t.season <= {LAST}""")
    con.execute("""CREATE TEMP TABLE z AS SELECT game_id, team_id, count(*) n, sum(k = 'mid') mid, sum(k = 'rim') rim FROM (
        SELECT game_id, team_id, CASE WHEN type ILIKE '%three%' OR text ILIKE '%three point%' OR shot_value = 3 THEN 'three' WHEN type ILIKE '%layup%' OR type ILIKE '%dunk%' OR type ILIKE '%tip%' THEN 'rim' ELSE 'mid' END k
        FROM plays WHERE shooting_play AND NOT coalesce(is_free_throw, false) AND type NOT ILIKE '%free%' AND team_id IS NOT NULL) GROUP BY 1, 2 HAVING count(*) >= 30""")
    con.execute("""CREATE TEMP TABLE b AS SELECT game_id, team_id, sum(minutes) m, sum(minutes) FILTER (k > 5) b, max(pts) top, sum(pts) p
      FROM (SELECT *, row_number() OVER (PARTITION BY game_id, team_id ORDER BY minutes DESC) k FROM player_games) GROUP BY 1, 2""")
    con.execute("""CREATE TEMP TABLE ros AS WITH p AS (SELECT season, team_id, player_id, sum(minutes) m FROM player_games GROUP BY 1, 2, 3)
      SELECT season, team_id, 100 * sum(m * r::INT) / sum(m) AS returning, 100 * sum(m * (x AND NOT r)::INT) / sum(m) AS transfers FROM (
        SELECT a.*, EXISTS (SELECT 1 FROM p q WHERE q.player_id = a.player_id AND q.season = a.season - 1 AND q.team_id = a.team_id) r,
          EXISTS (SELECT 1 FROM p q WHERE q.player_id = a.player_id AND q.season = a.season - 1) x FROM p a) WHERE season > 2006 GROUP BY 1, 2""")


def team_stats(where="true"):
    d = con.execute(f"""SELECT season, team_id, any_value(team) team, count(*) g, 100.0*sum(fg3a)/sum(fga) threes, 100.0*sum(fta)/sum(fga) ftr, 100.0*sum(fg3m)/sum(fg3a) fg3, 100.0*sum(fgm-fg3m)/sum(fga-fg3a) fg2,
      100.0*sum(ftm)/sum(fta) ft, 100.0*sum(tov)/sum(poss) tov, 100.0*sum(ast)/sum(fgm) assisted, 100.0*sum(orb)/sum(orb+opp_drb) orb, 100.0*sum(drb)/sum(drb+opp_orb) drb, 100.0*sum(opp_tov)/sum(poss) forced,
      100.0*sum(stl)/sum(poss) stl, 100.0*sum(blk)/sum(opp_fga-opp_fg3a) blk, 100.0*sum(opp_fg3m)/sum(opp_fg3a) ofg3, 100.0*sum(opp_fgm-opp_fg3m)/sum(opp_fga-opp_fg3a) ofg2, 100.0*sum(opp_ftm)/sum(opp_fta) oft,
      100.0*sum(opp_fg3a)/sum(opp_fga) othrees, 100.0*sum(opp_fta)/sum(opp_fga) oftr, avg(poss) pace, 100*avg(won::INT) win, avg(pts-opp_pts) margin FROM tg WHERE {where} GROUP BY 1, 2 HAVING count(*) >= 8""").df()
    zone = con.execute(f"""SELECT tg.season, tg.team_id, count(*) zg, 100.0*sum(a.mid)/sum(a.n) mid, 100.0*sum(a.rim)/sum(a.n) rim, 100.0*sum(o.mid)/sum(o.n) omid FROM tg JOIN z a USING (game_id, team_id)
      JOIN z o ON o.game_id = tg.game_id AND o.team_id = tg.opp_id WHERE {where} GROUP BY 1, 2 HAVING count(*) >= 6""").df().drop(columns="zg")
    rot = con.execute(f"""SELECT tg.season, tg.team_id, 100.0*sum(b.b)/sum(b.m) bench, 100.0*sum(b.top)/sum(b.p) star FROM tg JOIN b USING (game_id, team_id)
      WHERE {where} AND abs(tg.pts-tg.opp_pts) <= 12 AND b.m BETWEEN 195 AND 260 GROUP BY 1, 2 HAVING count(*) >= 3""").df()  # close games: blowouts empty the bench
    k = ["season", "team_id"]
    d = d.merge(zone, on=k, how="left").merge(rot, on=k, how="left").merge(con.execute("SELECT * FROM ros").df(), on=k, how="left")
    rows, games = [], []
    for s in sorted(d.season.unique()):
        g = con.execute(f"""SELECT team_id, opp_id, off_eff, def_eff, game_date, CASE WHEN coalesce(neutral_site, false) THEN 0 WHEN home_away = 'home' THEN 1 ELSE -1 END home
          FROM tg WHERE season = {s} AND d1_game AND {where} ORDER BY game_date, game_id""").df()
        r, _ = rate(g.team_id.values, g.opp_id.values, g.home.values, g.off_eff.values)
        o = {i: v[0] for i, v in r.items()}; f = {i: v[1] for i, v in r.items()}
        g["opp_net"] = g.opp_id.map(o) - g.opp_id.map(f); g["me"] = g.team_id.map(o) - g.team_id.map(f)
        g["over"] = g.off_eff - g.def_eff - (g.me - g.opp_net) - 6 * g.home; g["season"] = s; games.append(g)
        mo, mf = np.mean(list(o.values())), np.mean(list(f.values()))
        rows += [(s, i, o[i] - f[i], o[i], f[i], (o[i] - mo) - (mf - f[i])) for i in o]
    G = pd.concat(games); q = G.groupby(k)
    extra = pd.concat([q.over.std().rename("swing"), q.over.apply(lambda v: v.tail(10).mean()).rename("form"), q.opp_net.mean().rename("sos")], axis=1).reset_index()
    d = d.merge(pd.DataFrame(rows, columns=k + ["net", "off", "def", "tilt"]), on=k).merge(extra, on=k, how="left")
    slope = np.polyfit(d.margin, d.win, 1); d["luck"] = d.win - np.polyval(slope, d.margin)
    return d


def player_stats():
    d = con.execute(f"""SELECT p.season, p.player_id, any_value(p.player) player, arg_max(p.team_id, p.game_date) team_id, count(*) FILTER (minutes > 0) g, sum(minutes) m, sum(p.pts) p, sum(fgm) fgm, sum(fga) fga, sum(fg3m) f3m, sum(fg3a) f3a, sum(ftm) ftm, sum(fta) fta,
      sum(orb) o, sum(drb) d, sum(ast) a, sum(tov) t, sum(stl) s, sum(blk) b, sum(fouls) f FROM player_games p WHERE season <= {LAST} GROUP BY 1, 2 HAVING sum(minutes) >= 300 AND count(*) FILTER (minutes > 0) >= 15""").df()
    per = lambda c: 40 * d[c] / d.m
    x = d[["season", "player_id", "player", "team_id"]].copy()
    x["pts"], x["orb"], x["drb"], x["ast"], x["tov"], x["stl"], x["blk"], x["pf"] = (per(c) for c in "p o d a t s b f".split())
    x["usg"] = 40 * (d.fga + .475 * d.fta + d.t) / d.m; x["mpg"] = d.m / d.g; x["threes"] = 100 * d.f3a / d.fga; x["ftr"] = 100 * d.fta / d.fga
    x["fg3"] = (100 * d.f3m / d.f3a).where(d.f3a >= 50); x["fg2"] = (100 * (d.fgm - d.f3m) / (d.fga - d.f3a)).where(d.fga - d.f3a >= 60); x["ft"] = (100 * d.ftm / d.fta).where(d.fta >= 40)
    return x


def center(d, cols, by="season"):
    """Compare with the same season's average, because the whole sport drifts."""
    d = d.copy(); d[cols] = d[cols] - d.groupby(by)[cols].transform("mean"); return d


def scramble(d, col, by="season"):
    """Hand each team someone else's number from the same season."""
    return d.groupby(by)[col].transform(lambda v: rng.permutation(v.values)) if SCRAMBLE else d[col]


def link(x, y, control, season):
    """Does x go with y once `control` is held equal? Returns the partial correlation in each set of seasons."""
    out = []
    control = np.asarray(control, float).reshape(len(x), -1)
    ok = np.isfinite(x) & np.isfinite(y) & np.isfinite(control).all(axis=1)
    x, y, c, s = x[ok], y[ok], control[ok], season[ok]
    def r(m):
        if m.sum() < 60: return np.nan, 0
        A = np.column_stack([np.ones(m.sum()), c[m]]); H = lambda v: v - A @ np.linalg.lstsq(A, v, rcond=None)[0]
        return np.corrcoef(H(x[m]), H(y[m]))[0, 1], int(m.sum())
    a, na = r(s <= SPLIT); b, nb = r(s > SPLIT)
    blocks = [r((s >= lo) & (s < lo + 4))[0] for lo in range(2007, LAST + 1, 4)]
    blocks = [v for v in blocks if np.isfinite(v)]
    steady = np.mean([np.sign(v) == np.sign(a) for v in blocks]) if blocks else 0
    p = lambda v, n: 2 * norm.sf(abs(np.arctanh(v)) * np.sqrt(max(n - 4, 1))) if n else 1
    return dict(find=a, confirm=b, n=na + nb, p_find=p(a, na), p_confirm=p(b, nb), steady=steady)


def scan():
    T = team_stats(); E, L = team_stats("early"), team_stats("NOT early"); P = player_stats(); ideas, data = [], {}
    fin = con.execute("SELECT season, team_id, ncaa_finish, conference FROM results JOIN teams USING (season, team_id)").df(); T = T.merge(fin, on=["season", "team_id"], how="left")
    def add(family, x, y, d, xv, yv, cv, **kw):
        ideas.append(dict(family=family, x=x, y=y, **link(xv, yv, cv, d.season.values), **kw)); data[(family, x, y)] = (d, xv, yv, cv)
    k = ["season", "team_id"]; X = [c for c in TEAM if c not in ("net", "off", "def")]
    # lever: X from early games and the rating from late ones (and the reverse), so one hot night can't create both
    parts = []
    for a, b in ((E, L), (L, E)):
        m = center(a[k + X].merge(b[k + ["net"]], on=k), X + ["net"]); parts.append(m.merge(m.assign(season=m.season + 1), on=k, suffixes=("", "_p")))
    m = pd.concat(parts, ignore_index=True)
    for x in X:
        if TEAM[x][3] and x not in ("sos", "tilt"):
            dx = m[x] - m[x + "_p"]; dx = scramble(m.assign(v=dx), "v") if SCRAMBLE else dx
            add("lever", x, "net", m, dx.values, m.net.values - m.net_p.values, m.net_p.values)
    # early: mid-January numbers vs. the rest of the season, for teams rated the same so far
    m = center(E[k + ["team", "net"] + X].merge(L[k + ["net"]], on=k, suffixes=("", "_late")), X + ["net", "net_late"])
    hold = lambda m, x: m[["net"] + (["sos"] if x != "sos" else [])].values  # equal rating AND equal schedule
    for x in X: add("early", x, "net", m, scramble(m, x).values, m.net_late.values, hold(m, x))
    # next: this year's numbers vs. next year's rating
    m = center(T[k + ["team", "net"] + X], X + ["net"]); m = m.merge(m[k + ["net"]].assign(season=m.season - 1), on=k, suffixes=("", "_next"))
    for x in X: add("next", x, "net", m, scramble(m, x).values, m.net_next.values, hold(m, x))
    # player: every stat this year vs. every OTHER stat next year, for players equal in that second stat now
    C = list(PLAYER); m = center(P, C); m = m.merge(m[["season", "player_id"] + C].assign(season=m.season - 1), on=["season", "player_id"], suffixes=("", "_next"))
    for x in C:
        xv = scramble(m, x).values
        for y in C:
            # also hold size and role equal, or every finding is just "big men play like big men"
            if x != y: add("player", x, y, m, xv, m[y + "_next"].values, m[[y] + [c for c in ("orb", "blk", "ast", "usg") if c not in (x, y)]].values)
    # march: NCAA tournament games between two teams, compared with what their ratings say
    g = con.execute(f"SELECT season, home_id a, away_id b, (home_margin > 0)::INT won FROM games WHERE ncaa_tourney AND season <= {LAST}").df()
    f = rng.random(len(g)) < .5; g.loc[f, ["a", "b"]] = g.loc[f, ["b", "a"]].values; g.loc[f, "won"] = 1 - g.won[f]
    U = T[k + ["net"] + X].copy(); U[X] = U[X].apply(lambda c: scramble(U.assign(v=c), "v")) if SCRAMBLE else U[X]
    m = g.merge(U.add_suffix("_a"), left_on=["season", "a"], right_on=["season_a", "team_id_a"]).merge(U.add_suffix("_b"), left_on=["season", "b"], right_on=["season_b", "team_id_b"])
    gap = m.net_a - m.net_b; b = 0.1
    for _ in range(25): q = 1 / (1 + np.exp(-b * gap)); b += (gap * (m.won - q)).sum() / (gap ** 2 * q * (1 - q)).sum()
    over = (m.won - 1 / (1 + np.exp(-b * gap))).values
    for x in X:
        v = (m[x + "_a"] - m[x + "_b"]).values; ok = np.isfinite(v); s = v[ok] / v[ok].std(); w = m.won.values[ok]; z = gap.values[ok]
        A = np.column_stack([z, s]); c = np.zeros(2)
        for _ in range(25): pr = 1 / (1 + np.exp(-A @ c)); H = A.T @ (A * (pr * (1 - pr))[:, None]); c += np.linalg.solve(H, A.T @ (w - pr))
        se = np.sqrt(np.linalg.inv(H)[1, 1]); pts = lambda t: 100 * (1 / (1 + np.exp(-t)) - .5)
        add("march", x, "won", m, v, over, gap.values, bonus=pts(c[1]), bonus_lo=pts(c[1] - 1.96 * se), bonus_hi=pts(c[1] + 1.96 * se))
    # drift: find in odd seasons, confirm in even ones (a trend over time needs both ends of the timeline)
    fin4 = ["Final Four", "Runner-up", "Champion"]; good = T.net.groupby(T.season).rank(ascending=False) <= 25
    groups = {"champions": T.ncaa_finish == "Champion", "Final Four teams": T.ncaa_finish.isin(fin4), "NCAA tournament teams": T.ncaa_finish.notna() & (T.ncaa_finish != "Missed") & (T.season != 2020), "the average D1 team": T.season > 0}
    big = T[T.season >= LAST - 1].conference.dropna().value_counts().index
    groups |= {f"the {c}": T.conference == c for c in big if T[T.conference == c].season.nunique() >= 19}
    for name, mask in groups.items():
        for x in list(TEAM):
            if x in ("luck", "form", "tilt") or (x in ("net", "off", "def", "sos") and name == "the average D1 team"): continue
            v = T[mask].groupby("season")[x].mean().dropna(); alone = name == "the average D1 team"
            if len(v) < 17: continue
            u = v if alone else v - T.groupby("season")[x].mean()[v.index]  # a group's own drift = its gap from everyone else
            if SCRAMBLE: u = pd.Series(rng.permutation(u.values), u.index)
            yr = u.index.values.astype(float); rho = lambda m: np.corrcoef(rankdata(yr[m]), rankdata(u.values[m]))[0, 1]; odd = yr % 2 == 1
            a, c = rho(odd), rho(~odd); pv = lambda r, n: 2 * norm.sf(abs(np.arctanh(np.clip(r, -.999, .999))) * np.sqrt(n - 3) / 1.03)
            fit = np.polyfit(yr, u.values, 1); r2 = 1 - ((u - np.polyval(fit, yr)) ** 2).sum() / ((u - u.mean()) ** 2).sum()
            ideas.append(dict(family="drift", x=x, y=name, find=a, confirm=c, n=len(u), p_find=pv(a, odd.sum()), p_confirm=pv(c, (~odd).sum()), steady=max(r2, 0), change=fit[0] * (yr[-1] - yr[0]), typical=T.groupby("season")[x].std().mean()))
            data[("drift", x, name)] = (v, T.groupby("season")[x].mean()[v.index])
    return pd.DataFrame(ideas), data


def judge(I):
    """Keep what's real, then score how cool it is (0 to 100)."""
    I = I.sort_values("p_find").reset_index(drop=True)
    I["passed_find"] = I.p_find <= 0.01 * (np.arange(len(I)) + 1) / len(I)  # at most ~1% of these should be flukes
    I["passed_find"] = I.passed_find[::-1].cummax()[::-1]
    strong = np.where(I.family == "drift", .6, .06)
    I["real"] = I.passed_find & (np.sign(I.find) == np.sign(I.confirm)) & (I.p_confirm < .01) & (I[["find", "confirm"]].abs().min(axis=1) >= strong) & (I.steady >= np.where(I.family == "drift", .5, .8))
    def cool(r):
        weak = min(abs(r.find), abs(r.confirm))
        if r.family == "drift":
            strength, useful = r.steady, .5 + .3 * (r.y == "champions" or "Four" in r.y) + .2 * TEAM[r.x][3]
            size = min(abs(r.change) / r.typical / 2, 1); return 100 * (.35 * strength + .30 * size + .20 * useful + .15 * (r.y != "the average D1 team"))
        strength = min(weak / .30, 1)
        if r.family == "player":
            same = PLAYER[r.x][1] == PLAYER[r.y][1]; against = PLAYER[r.x][2] * PLAYER[r.y][2] * np.sign(r.find) < 0
            surprise, useful = 0 if same else 1 if against else .6, .7
        else:
            against = TEAM[r.x][2] * np.sign(r.find) < 0; useful = 1 if TEAM[r.x][3] else .6
            surprise = 1 if against else .4 if TEAM[r.x][2] else .7
        return 100 * (.35 * strength + .30 * surprise + .20 * useful + .15 * r.steady)
    I["cool"] = [cool(r) if r.real else 0 for r in I.itertuples()]
    # a popular March belief that clearly does NOT matter is worth knowing too
    I["myth"] = (I.family == "march") & I.x.isin(BELIEFS) & ~I.real & (I.bonus_lo > -6) & (I.bonus_hi < 6)
    return I.sort_values("cool", ascending=False).reset_index(drop=True)


def say(r):
    up = r.find > 0
    if r.family == "drift":
        n = TEAM[r.x][0]; d = "up" if r.find > 0 else "down"
        return f"{n[0].upper() + n[1:]} has gone steadily {d} for {r.y}" + ("" if r.y == "the average D1 team" else ", compared with the rest of D1")
    if r.family == "player": return f"Players with high {PLAYER[r.x][0]} tend to have {'more' if up else 'less'} {PLAYER[r.y][0]} next year than others who are equal now"
    n = TEAM[r.x][0]
    if r.family == "lever": return f"Teams that raise their {n} from one year to the next tend to get {'better' if up else 'worse'}"
    if r.family == "early": return f"Through mid-January, teams high in {n} go on to be {'better' if up else 'worse'} than they look"
    if r.family == "next": return f"Teams high in {n} tend to be {'better' if up else 'worse'} next season than equally rated teams"
    return f"In March, teams higher in {n} win {'more' if up else 'less'} than their rating says"


if __name__ == "__main__":
    load(); I, data = scan(); I = judge(I); I.insert(0, "idea", [say(r) for r in I.itertuples()])
    print(f"{'SCRAMBLED DATA: ' if SCRAMBLE else ''}tested {len(I):,} | looked good at first {(I.p_find < .05).sum():,} | passed find {I.passed_find.sum():,} | confirmed {I.real.sum():,}")
    print(I.groupby("family").agg(tested=("real", "size"), found=("passed_find", "sum"), confirmed=("real", "sum"), myths=("myth", "sum")).to_string())
    if not SCRAMBLE:
        out = ROOT / "trends"; out.mkdir(exist_ok=True)
        I[I.real | I.myth].drop(columns=["passed_find"]).round(4).to_csv(out / "ideas.csv", index=False)
        pd.set_option("display.width", 250, "display.max_colwidth", 150)
        for f in ("lever", "early", "next", "player", "march", "drift"):
            q = I[I.real & (I.family == f)].head(16); print("\n" + f); print(q[["idea", "find", "confirm", "steady", "cool"]].round(2).to_string(index=False, header=False))
        print("\nmyths"); print(I[I.myth][["x", "bonus", "bonus_lo", "bonus_hi"]].round(1).to_string(index=False)); print(I[(I.family == "march") & ~I.myth][["x", "bonus", "bonus_lo", "bonus_hi", "p_find", "p_confirm"]].round(3).to_string(index=False))
