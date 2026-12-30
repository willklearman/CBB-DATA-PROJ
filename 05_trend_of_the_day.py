"""Trend of the day: look for the coolest thing in the numbers this morning and save it for the website (06_build_site.py makes the pages).

    python 05_trend_of_the_day.py             publish today's trend (does nothing if today already has one)
    python 05_trend_of_the_day.py --redo      publish today's again
    python 05_trend_of_the_day.py --research  one round of research for tomorrow; from 9 PM on, pick tomorrow's trend
    python 05_trend_of_the_day.py --list      just show today's best candidates
    add --date 2026-02-01 to pretend it's another day, or --now "2026-12-29 21:05" with --research

No AI is used here, so it's free to run. editor.py reads every stat before it can be picked. Each "finder" below looks for one kind of story and gives every story
a score, and taste.py adds or takes away points for what Will likes. How a day goes (.github/workflows/research.yml and daily.yml run it):
    9 AM to 7 PM    a few rounds of research, each in a different area. What it likes goes in trends/notebook.json.
    9 PM            it checks its list again and picks a favorite. The ones it liked but didn't pick go into the
                    next day's batch, and the process starts over.
    morning         the favorite is worked out again with last night's games. If it stopped being true, the
                    runner-up goes instead.

Some days have a second graph (`more`), when the point takes two to make.
Stories are about THIS season's teams and players. Past seasons are only for trends: totals, averages and how
rare something is, never the name of an old team or player (`old_names` checks that before anything is published).
Trends about the whole sport over the years (BIG_PICTURE) run at most once a week.
Comparisons with past seasons use the SAME DATE in each season, so December is compared with December.
In the offseason, the finders cover the season that just ended.

trends/days/      one file per day, plus index.json (this is how it remembers what it has shown)
trends/library/   ready-made trends from the big scan (04_find_trends.py), mixed in for variety
"""
import datetime as dt
import json
import re
import sys
import zlib
from pathlib import Path
from zoneinfo import ZoneInfo
import duckdb
import numpy as np
import pandas as pd
from mathsteps import calc, many, step
from plain import known, labels as words
from ratings import rate
import editor
import lab
import taste

ROOT = Path(__file__).parent
DAYS, LIB = ROOT / "trends" / "days", ROOT / "trends" / "library"
NOTES = ROOT / "trends" / "notebook.json"  # what the bot has found so far: tomorrow's batch, and tonight's pick once it's made
PICKS = ROOT / "trends" / "picks.json"  # trends chosen by hand: {"2026-12-28": {"id": "the idea's id", "graphs": 1}}; --list shows the ids
def picked(): return (json.loads(PICKS.read_text()).get(str(TODAY)) if PICKS.exists() else None) or {}
con = duckdb.connect(str(ROOT / "cbb.duckdb"), read_only=True)
NOW = dt.datetime.fromisoformat(sys.argv[sys.argv.index("--now") + 1]) if "--now" in sys.argv else dt.datetime.now(ZoneInfo("America/New_York"))
RESEARCH = "--research" in sys.argv; NIGHT = RESEARCH and not 6 <= NOW.hour < 21  # a 9 PM run that starts late still counts as last night's
TODAY = dt.date.fromisoformat(sys.argv[sys.argv.index("--date") + 1]) if "--date" in sys.argv else (NOW - dt.timedelta(hours=6)).date() + dt.timedelta(1) if RESEARCH else NOW.date()  # research is for tomorrow
GRAY, STAR, OTHER = 0, 1, 2  # dot colors: background, today's subject, the comparison

yr = lambda s: f"{s - 1}-{s % 100:02d}"
nth = lambda n: f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"
def last_name(p):
    w = p.split(); return " ".join(w[-2:]) if w[-1] in ("Jr.", "Sr.", "II", "III", "IV", "V") and len(w) > 2 else w[-1]
best = lambda n: "best" if n == 1 else f"{nth(n)}-best"
f1 = lambda v: f"{v:.1f}"
poss = lambda name: name if name.endswith(("'s", "’s")) else name + ("’" if name.endswith("s") else "’s")
def listing(a): a = list(a); return a[0] if len(a) == 1 else f"{a[0]} and {a[1]}" if len(a) == 2 else ", ".join(a[:-1]) + " and " + a[-1]


class Data:
    """Every team and player in every season, using only games up to the same point in the season."""
    def __init__(self, season, cut=None):
        self.S, self.cut = season, cut
        w = "true" if cut is None else f"t.game_date <= DATE '{cut}' - to_years({season} - t.season)"
        self.when = f"in {yr(season)}" if cut is None else f"through {cut:%B} {cut.day}"
        self.live = cut is not None; self.early = self.live and cut.month in (11, 12, 1)  # after January it's no longer a "start"
        con.execute(f"CREATE OR REPLACE TEMP TABLE g AS SELECT t.* FROM team_games t JOIN games x USING (game_id) WHERE NOT x.ncaa_tourney AND {w}")
        T = con.execute("""SELECT season, team_id, any_value(team) team, count(*) g, sum(won::INT) w, avg(pts-opp_pts) margin, avg(won::INT)*100 win, avg(pts) ppg, avg(opp_pts) oppg, avg(poss) pace, 100.0*sum(fg3a)/sum(fga) threes, avg(fg3m) fg3m,
            100.0*sum(fg3m)/sum(fg3a) fg3, 100.0*sum(fgm-fg3m)/sum(fga-fg3a) fg2, 100.0*sum(ftm)/sum(fta) ft, 100.0*sum(fta)/sum(fga) ftr, 100.0*sum(tov)/sum(poss) tov, 100.0*sum(opp_tov)/sum(poss) forced, 100.0*sum(orb)/sum(orb+opp_drb) orb,
            100.0*sum(drb)/sum(drb+opp_orb) drb, 100.0*sum(ast)/sum(fgm) assisted, avg(ast) ast, avg(blk) blk, avg(stl) stl, 100.0*sum(opp_fgm-opp_fg3m)/sum(opp_fga-opp_fg3a) ofg2, 100.0*sum(pts)/sum(poss) ortg FROM g GROUP BY 1, 2""").df()
        n = T.groupby("season").g.mean(); self.games = n[season]
        ok = n.index[(n >= .6 * n[season])]  # skip seasons that had barely started by this date
        self.gap = " 2020-21 is left out because it started so late." if cut and 2021 not in ok else ""
        T = T[T.season.isin(ok) & (T.g >= .6 * n[season])]
        R = []; self.base = {}
        for s in ok:
            q = con.execute(f"SELECT team_id, opp_id, off_eff, CASE WHEN coalesce(neutral_site, false) THEN 0 WHEN home_away = 'home' THEN 1 ELSE -1 END h FROM g WHERE season = {s} AND d1_game").fetchnumpy()
            r, bonus = rate(q["team_id"], q["opp_id"], q["h"], q["off_eff"]); self.base[int(s)] = (float(q["off_eff"].mean()), float(bonus)); o = np.array([(i, a, b) for i, (a, b) in r.items()])
            R.append(pd.DataFrame({"season": s, "team_id": o[:, 0].astype(int), "off": o[:, 1] - self.base[int(s)][0], "dfn": self.base[int(s)][0] - o[:, 2]}))
        self.R = pd.concat(R); self.R["net"] = self.R.off + self.R.dfn; self.R = self.R.set_index(["season", "team_id"])  # every rated team, for the data page
        T = T.merge(pd.concat(R), on=["season", "team_id"]); T["net"] = T.off + T.dfn
        self.T = T.merge(con.execute("SELECT season, team_id, ncaa_finish finish, conference conf FROM teams LEFT JOIN results USING (season, team_id)").df(), on=["season", "team_id"], how="left").reset_index(drop=True)
        P = con.execute(f"""SELECT t.season, t.player_id, any_value(t.player) player, arg_max(t.team_id, t.game_date) team_id, count(*) g, sum(minutes) m, sum(pts) pts, sum(fgm) fgm, sum(fga) fga, sum(fg3m) f3m, sum(fg3a) f3a, sum(ftm) ftm, sum(fta) fta,
            sum(orb) orb, sum(drb) drb, sum(ast) ast, sum(tov) tov, sum(stl) stl, sum(blk) blk, sum(fouls) pf FROM player_games t JOIN games x USING (game_id) WHERE minutes > 0 AND NOT x.ncaa_tourney AND {w} GROUP BY 1, 2""").df()
        P = P[P.season.isin(ok) & (P.g >= .6 * n[season]) & (P.m >= 20 * P.g)]
        P = P.merge(T[["season", "team_id", "team"]], on=["season", "team_id"])
        for c in "pts orb drb ast tov stl blk f3m f3a fga fta".split(): P[c + "_g"] = P[c] / P.g
        P["reb_g"] = P.orb_g + P.drb_g; P["mpg"] = P.m / P.g; P["ts"] = 100 * P.pts / (2 * (P.fga + .475 * P.fta)).clip(lower=1); P["fg3"] = 100 * P.f3m / P.f3a.clip(lower=1); P["ft"] = 100 * P.ftm / P.fta.clip(lower=1)
        P["score"] = (P.pts + .4 * P.fgm - .7 * P.fga - .4 * (P.fta - P.ftm) + .7 * P.orb + .3 * P.drb + P.stl + .7 * P.ast + .7 * P.blk - .4 * P.pf - P.tov) / P.g
        self.P = P.reset_index(drop=True)


def lines(*parts):
    """The write-up. The first line is the main point. Every line after it is one full thought that makes sense by itself:
    say what a number means where it's used, and never lean on shorthand like "a gap like that" or "in our ratings"."""
    return "\n".join(" ".join(p.split()) for p in parts if p)
num = lambda n, word: many(n, word).format(n)
def per_game(v): return f"A real game is about 70 trips, so that’s around {num(round(abs(v) * .7), 'point')} a game."
RANKS = "We rank teams by how much each one would beat an average D1 team by."
SCORE_SAYS = "Game Score adds up the good things in a box score, like points, rebounds and assists, and takes away misses, turnovers and fouls. A 10 is a solid game and a 20 is star level."


def idea(kind, subject, key, cool, title, text, chart, how, tables, note="", math=None):
    """`how`, `math` and `tables` fill the data page, so anyone can check the claim. The last two are functions because only the winner needs them."""
    return dict(id=f"{kind}:{key}", kind=kind, subject=str(subject), cool=round(float(cool), 1), title=title, text=text, chart=chart, how=how, math=math, tables=tables, note=note)

# ---------- the data page ----------
CODE = "https://github.com/willklearman/CBB-DATA-PROJ/blob/main"
RATING = f"Ratings are points per 100 possessions compared with the D1 average that season, adjusted for opponents and home court. They come from solving every game of the season at once, so beating a good team counts for more. The code is public: {CODE}/ratings.py"
SAME = "Each past season is cut off at the same date, and NCAA tournament games are never counted."
box = lambda game_id: f"https://www.espn.com/mens-college-basketball/boxscore/_/gameId/{game_id}"
def table(title, cols, rows, note="", hi=()):
    rows = [[float(v) if type(v).__name__ == "Decimal" else v for v in r] for r in rows]  # the database's exact decimals
    clean = lambda v: None if v is None or v is pd.NaT or (isinstance(v, (float, np.floating)) and not np.isfinite(v)) else round(float(v), 1) if isinstance(v, (float, np.floating)) else int(v) if isinstance(v, np.integer) else v
    return dict(title=title, cols=list(cols), rows=[[clean(v) for v in r] for r in rows], note=note, hi=list(hi))
def ranking(A, c, label, me, extra=(), n=100, who="Team"):
    """This season's top 100, with today's subject marked."""
    q = A[A.season == me.season].sort_values(c, ascending=False).reset_index(drop=True); at = q.index[q[me.key] == me[me.key]][0]; q = pd.concat([q.head(n), q.loc[[at]]]) if at >= n else q.head(n)
    return table(f"The top {n} in {yr(int(me.season))}", ["Rank", *(["Player"] if who == "Player" else []), "Team", "Games", *[l for _, l in extra], label], [[i + 1, *([r.player] if who == "Player" else []), r.team, int(r.g), *[r[e] for e, _ in extra], r[c]] for i, r in q.iterrows()], hi=[k for k, i in enumerate(q.index) if i == at])
def by_season(D, A, c, label, me, name, who="Teams", d=1):
    """Where today's number stands against every past season, without naming anyone from those years."""
    show = (lambda v: float(v)) if d == 1 else (lambda v: f"{v:.{d}f}")
    return table(f"Every season since {yr(int(A.season.min()))}{', on this date' if D.live else ''}", ["Season", who, f"Ahead of {name}", "Average", "Highest"], [[yr(int(s)), len(q), int((q[c] > me[c]).sum()), show(q[c].mean()), show(q[c].max())] for s, q in sorted(A.groupby("season"), key=lambda x: -x[0])], f"{label}. Add up the third column to see how many were ever ahead.", hi=[0])
STAT_COLS = {"net": [("poss", "Possessions"), ("off_eff", "Points per 100"), ("def_eff", "Allowed per 100")], "off": [("poss", "Possessions"), ("off_eff", "Points per 100")], "dfn": [("poss", "Possessions"), ("def_eff", "Allowed per 100")], "margin": [("pts - opp_pts", "Margin")],
    "fg3m": [("fg3m", "Threes made"), ("fg3a", "Threes tried")], "fg3": [("fg3m", "Threes made"), ("fg3a", "Threes tried")], "fg2": [("fgm - fg3m", "Twos made"), ("fga - fg3a", "Twos tried")], "orb": [("orb", "Own misses rebounded"), ("opp_drb", "Misses the opponent got")],
    "forced": [("opp_tov", "Turnovers forced"), ("poss", "Possessions")], "ast": [("ast", "Assists")], "blk": [("blk", "Blocks")]}
def team_games(D, season, team_id, stat="net"):
    """Game log. For ratings it also shows each game's adjusted score, so the rating can be redone by hand."""
    cols = STAT_COLS[stat]; name = D.T[(D.T.season == season) & (D.T.team_id == team_id)].team.iloc[0]; rated = stat in ("net", "off", "dfn")
    q = con.execute(f"SELECT game_date, opp, opp_id, CASE WHEN coalesce(neutral_site, false) THEN 'Neutral' WHEN home_away = 'home' THEN 'Home' ELSE 'Away' END, (CASE WHEN won THEN 'W ' ELSE 'L ' END) || pts || '-' || opp_pts, {', '.join(e for e, _ in cols)}, off_eff, def_eff, d1_game, game_id FROM g WHERE season = {season} AND team_id = {team_id} ORDER BY game_date, game_id").fetchall()
    rows, adj = [], []; avg, home = D.base[season]; R = D.R.loc[season]; faced = {"off": "dfn", "dfn": "off", "net": "net"}.get(stat)
    for x in q:
        extra = []
        if rated:
            o = float(R[faced][x[2]]) if x[-2] and x[2] in R.index else None; h = {"Home": home, "Away": -home}.get(x[3], 0); off, dfn = float(x[-4]), float(x[-3])
            v = None if o is None else o + {"off": off - avg - h, "dfn": avg - dfn - h, "net": off - dfn - 2 * h}[stat]
            extra = [o, v]; adj += [v] if v is not None else []
        rows.append([f"{x[0]:%b} {x[0].day}", x[1], x[3], x[4], *x[5:5 + len(cols)], *extra, box(x[-1])])
    note = ""
    if rated and adj:
        rule = {"off": f"points per 100, minus the D1 average ({avg:.1f}), plus the opponent’s defense rating, minus {home:.1f} at home or plus {home:.1f} away", "dfn": f"the D1 average ({avg:.1f}), minus points allowed per 100, plus the opponent’s offense rating, minus {home:.1f} at home or plus {home:.1f} away", "net": f"points per 100, minus points allowed per 100, plus the opponent’s rating, minus {2 * home:.1f} at home or plus {2 * home:.1f} away"}[stat]
        note = f"Check it yourself: the adjusted scores add up to {sum(adj):.1f}. Divide by {len(adj)} games plus 4 and you get {sum(adj) / (len(adj) + 4):.1f}. The extra 4 works like four average games, so a few hot nights don’t count too much. Adjusted score = {rule}." + (" Games against non-D1 teams are left blank and don’t count." if len(adj) < len(rows) else "")
    return table(f"{name} {yr(season)}, game by game", ["Date", "Opponent", "Where", "Result", *[l for _, l in cols], *([{"off": "Opponent’s defense rating", "dfn": "Opponent’s offense rating", "net": "Opponent’s rating"}[stat], "Adjusted score"] if rated else []), "Box score"], rows, note)
def player_games(D, r):
    q = con.execute(f"""SELECT p.game_date, t.opp, (CASE WHEN t.won THEN 'W ' ELSE 'L ' END) || t.pts || '-' || t.opp_pts, p.minutes, p.pts, p.fgm || '-' || p.fga, p.fg3m || '-' || p.fg3a, p.ftm || '-' || p.fta, p.orb + p.drb, p.ast, p.stl, p.blk, p.tov,
      p.pts + .4 * p.fgm - .7 * p.fga - .4 * (p.fta - p.ftm) + .7 * p.orb + .3 * p.drb + p.stl + .7 * p.ast + .7 * p.blk - .4 * p.fouls - p.tov, p.game_id FROM player_games p JOIN g t USING (game_id, team_id) WHERE p.season = {r.season} AND p.player_id = {r.player_id} AND p.minutes > 0 ORDER BY 1""").fetchall()
    return table(f"{r.player}, {r.team} {yr(r.season)}, game by game", ["Date", "Opponent", "Result", "Min", "Pts", "FG", "3P", "FT", "Reb", "Ast", "Stl", "Blk", "TO", "Game Score", "Box score"], [[f"{x[0]:%b} {x[0].day}", *x[1:-1], box(x[-1])] for x in q])
# the arithmetic behind each team stat: (how to write it, the totals it needs)
SUMS = {"fg3m": ("{} threes ÷ {} games", "sum(fg3m), count(*)"), "ast": ("{} assists ÷ {} games", "sum(ast), count(*)"), "blk": ("{} blocks ÷ {} games", "sum(blk), count(*)"), "stl": ("{} steals ÷ {} games", "sum(stl), count(*)"), "ppg": ("{} points ÷ {} games", "sum(pts), count(*)"),
    "margin": ("({} points scored − {} allowed) ÷ {} games", "sum(pts), sum(opp_pts), count(*)"), "pace": ("{} possessions ÷ {} games", "sum(poss), count(*)"), "ortg": ("{} points ÷ {} possessions × 100", "sum(pts), sum(poss)"), "fg3": ("{} threes made ÷ {} tried × 100", "sum(fg3m), sum(fg3a)"), "fg2": ("{} twos made ÷ {} tried × 100", "sum(fgm - fg3m), sum(fga - fg3a)"),
    "ft": ("{} free throws made ÷ {} tried × 100", "sum(ftm), sum(fta)"), "threes": ("{} threes tried ÷ {} total shots × 100", "sum(fg3a), sum(fga)"), "ftr": ("{} free throws ÷ {} shots × 100", "sum(fta), sum(fga)"), "tov": ("{} turnovers ÷ {} possessions × 100", "sum(tov), sum(poss)"), "forced": ("{} turnovers forced ÷ {} possessions × 100", "sum(opp_tov), sum(poss)"),
    "orb": ("{} offensive rebounds ÷ ({} + {} misses the other team got) × 100", "sum(orb), sum(orb), sum(opp_drb)"), "assisted": ("{} assists ÷ {} baskets × 100", "sum(ast), sum(fgm)")}
def stat_line(season, team_id, c, value, unit="", label=""):
    q = con.execute(f"SELECT {SUMS[c][1]} FROM g WHERE season = {season} AND team_id = {team_id}").fetchone()
    return calc(SUMS[c][0], *[int(v) if float(v).is_integer() else float(v) for v in q], to=value, unit=unit, label=label)
def adjusted(D, season, team_id, stat):
    """Each D1 game's adjusted score, the same numbers as in the game log."""
    avg, home = D.base[season]; R = D.R.loc[season]; faced = {"off": "dfn", "dfn": "off", "net": "net"}[stat]
    q = con.execute(f"""SELECT game_date, opp, opp_id, CASE WHEN coalesce(neutral_site, false) THEN 0 WHEN home_away = 'home' THEN 1 ELSE -1 END h, off_eff, def_eff, poss, pts, opp_pts, fga, orb, tov, fta, opp_fga, opp_orb, opp_tov, opp_fta
        FROM g WHERE season = {season} AND team_id = {team_id} AND d1_game ORDER BY game_date, game_id""").df()
    q["o"] = [float(R[faced][i]) for i in q.opp_id]; q["v"] = q.o + {"off": q.off_eff - avg - home * q.h, "dfn": avg - q.def_eff - home * q.h, "net": q.off_eff - q.def_eff - 2 * home * q.h}[stat]
    return q
def total_line(D, season, team_id, stat, label=""):
    q = adjusted(D, season, team_id, stat); return calc("{} ÷ ({} games + 4)", float(q.v.sum()), len(q), to=float(D.R.loc[season][stat][team_id]), label=label)
def rating_math(D, season, team_id, stat):
    """From one box score to a season rating."""
    name = D.T[(D.T.season == season) & (D.T.team_id == team_id)].team.iloc[0]; q = adjusted(D, season, team_id, stat); x = q.iloc[-1]; avg, home = D.base[season]; h = int(x.h); what = {"off": "defense", "dfn": "offense", "net": ""}[stat]
    count = "{} shots − {} offensive rebounds + {} turnovers + 0.475 × {} free throws"
    out = [step(f"Start with one game: {name} vs. {x.opp} on {x.game_date:%B} {x.game_date.day}. First we count possessions, meaning each team’s chances to score. ESPN doesn’t list them, so we estimate them from the box score, then average the two teams. (Only about half of free throws end a possession, so each counts as 0.475.)",
                calc(count, x.fga, x.orb, x.tov, x.fta, label=name), calc(count, x.opp_fga, x.opp_orb, x.opp_tov, x.opp_fta, label=x.opp), calc("({} + {}) ÷ 2", x.fga - x.orb + x.tov + .475 * x.fta, x.opp_fga - x.opp_orb + x.opp_tov + .475 * x.opp_fta, to=x.poss, label="Average")),
           step("Next, points per 100 possessions, so fast teams and slow teams are compared fairly.", *([calc("{} points ÷ {} × 100", x.pts, x.poss, to=x.off_eff, label="Scored")] if stat != "dfn" else []), *([calc("{} points ÷ {} × 100", x.opp_pts, x.poss, to=x.def_eff, label="Allowed")] if stat != "off" else []))]
    gym = "It was a neutral court, so nothing changes for that." if h == 0 else f"{'Playing at home' if h > 0 else 'The home team'} gets a boost worth {f1(2 * home if stat == 'net' else home)} points, so we {'take that off' if h > 0 else 'add that back'}."
    base = "" if stat == "net" else f"The D1 average is {f1(avg)}. "; tail = "" if h == 0 else " − {} home boost" if h > 0 else " + {} home boost"; boost = [] if h == 0 else [2 * home if stat == "net" else home]
    front, vals = {"off": ("{} − {} average + {} opponent", [x.off_eff, avg]), "dfn": ("{} average − {} allowed + {} opponent", [avg, x.def_eff]), "net": ("{} scored − {} allowed + {} opponent", [x.off_eff, x.def_eff])}[stat]
    out.append(step(f"Then we adjust for who they played and where. {base}{poss(x.opp)} {what + ' ' if what else ''}rating is {x.o:+.1f}, so a good night against them counts for {'more' if x.o > 0 else 'less'}. {gym} An adjusted score of 0 would be an average D1 night.".replace("-", "−"),
        calc(front + tail, *map(float, vals), float(x.o), *boost, to=float(x.v), plus=True, label="Adjusted score")))
    out.append(step(f"Do that for all {len(q)} D1 games and add them up. The total is {q.v.sum():,.1f}. Then divide by the number of games plus 4. The extra 4 act like four average games, so a few hot nights don’t count too much.", total_line(D, season, team_id, stat, f"{poss(name)} rating")))
    return out
def closing(me, top, a, b, first, high=True, unit=""):
    """Last step: how far apart today's number and the comparison are, using the rounded numbers people see."""
    a, b = round(float(a), 1), round(float(b), 1); return step(f"Last, compare. {'The best before this was' if first else 'The best is'} {top}.", calc("{} − {}", max(a, b), min(a, b), unit=unit, label=f"{me} is {'ahead' if a >= b else 'behind'} by"), end=True)
ALL_YEARS = lambda D, who: step(f"Do that for every {who} in every season since 2006{', always stopping at the same date' if D.live else ''}. The table by season shows how many were ahead.")
record = lambda r: f"{int(r.w)}-{int(r.g - r.w)}"
def axis(label, vals, unit="", pad=.06, zero=False, plus=False):
    """plus: this is above or below something, so write +5 and −5."""
    lo, hi = float(np.nanmin(vals)), float(np.nanmax(vals)); d = (hi - lo) * pad or 1
    return dict(label=label, lo=round(0 if zero else lo - d, 2), hi=round(hi + d, 2), unit=unit, **({"plus": True} if plus else {}))
def labeled(chart):
    """Every graph has to say what its numbers are, in words plain.py can explain, or it doesn't get published."""
    if not all(map(known, words(chart))): print("No plain words yet for:", [w for w in words(chart) if not known(w)])
    return chart["type"] == "court" or bool(chart.get("xlabel") if chart["type"] in ("bars", "pairs", "strips", "rings") else chart["x"].get("label") and chart["y"].get("label"))
def old_names(i, S, names):
    """Finds text that puts a past season next to a team or player, like "Duke 2009-10". Past seasons are for trends, not for people."""
    def walk(x):
        if isinstance(x, str): yield x
        elif isinstance(x, dict) and "rows" in x and "cols" in x: yield x["title"]; yield from (" | ".join(map(str, r)) for r in x["rows"])
        elif isinstance(x, (dict, list, tuple)):
            for v in x.values() if isinstance(x, dict) else x: yield from walk(v)
    for s in walk([i.get(k) for k in ("title", "text", "note", "how", "chart", "more", "proof", "math", "tables")]):
        if not any(int(b) == (int(a) + 1) % 100 and int(a) + 1 != S for a, b in re.findall(r"\b((?:19|20)\d\d)-(\d\d)\b(?!-)", s)): continue
        w = [x.strip(".,:;") for x in s.split()]
        for a in range(len(w)):
            for b in range(a + 1, min(a + 5, len(w)) + 1):
                n = " ".join(w[a:b])
                if n in names or n.removesuffix("’s").removesuffix("’") in names: return f"{n}: {s[:80]}"
SEASONS = dict(label="Season", season=True)
FINISH = ["Missed", "First Four", "Round of 64", "Round of 32", "Sweet 16", "Elite 8", "Final Four", "Runner-up", "Champion"]
def after(finish):
    """In words: how did these past teams end up in March?"""
    f = [x for x in finish if isinstance(x, str)]; c = f.count("Champion"); ff = sum(x in FINISH[6:] for x in f)
    return f"Of the {len(f)} best starts like this in past seasons, " + (f"{ff} made the Final Four and {c} won it all" if ff and c else f"{ff} made the Final Four, but none won it all" if ff else "none made the Final Four")
def finish_words(f): return {"Champion": "won the national title", "Runner-up": "lost in the title game", "Final Four": "made the Final Four", "Elite 8": "reached the Elite 8", "Sweet 16": "reached the Sweet 16", "Round of 32": "won a round in March Madness", "Round of 64": "lost in the first round of March Madness", "First Four": "went out in the First Four", "Missed": "missed March Madness"}.get(f)


# ---------- the finders ----------
TEAM_STATS = {  # column: (superlative phrase, value phrase, axis label, high is the story?, base score)
    "net": ("", "{v} points better than an average team per 100 possessions, adjusted for schedule", "Points better than an average team, per 100 possessions", 1, 12), "off": ("offensive", "scoring {v} more points per 100 possessions than an average team, adjusted for schedule", "Offense: points better than average per 100 possessions", 1, 10),
    "dfn": ("defensive", "allowing {v} fewer points per 100 possessions than an average team, adjusted for schedule", "Defense: points better than average per 100 possessions", 1, 10), "margin": ("blowout", "winning by {v} points a game", "Average scoring margin, in points per game", 1, 4),
    "fg3m": ("three-point", "making {v} threes a game", "Threes made per game", 1, 4), "orb": ("offensive rebounding", "grabbing {v}% of its own misses", "Share of its own misses a team rebounds", 1, 4), "forced": ("turnover-forcing", "forcing turnovers on {v}% of possessions", "Turnovers forced per 100 possessions", 1, 3),
    "fg2": ("two-point shooting", "making {v}% of its twos", "Two-point percentage", 1, 3), "fg3": ("three-point shooting", "making {v}% of its threes", "Three-point percentage", 1, 3), "ast": ("passing", "piling up {v} assists a game", "Assists per game", 1, 3), "blk": ("shot-blocking", "blocking {v} shots a game", "Blocks per game", 1, 3)}
TEAM_SAYS = {  # column: the main point in words, this season and once it's over
    "net": ("Over 100 trips down the court, {t} would beat an average D1 team by {v} points.",) * 2,
    "off": ("Over 100 trips down the court, {t} scores {v} more points than an average team would against the same defenses.", "Over 100 trips down the court, {t} scored {v} more points than an average team would have against the same defenses."),
    "dfn": ("Over 100 trips down the court, {t} gives up {v} fewer points than an average team would against the same offenses.", "Over 100 trips down the court, {t} gave up {v} fewer points than an average team would have against the same offenses."),
    "margin": ("{t} is winning by {v} points a game.", "{t} won by {v} points a game."), "fg3m": ("{t} is making {v} threes a game.", "{t} made {v} threes a game."),
    "orb": ("When {t} misses a shot, it gets its own rebound {v}% of the time.", "When {t} missed a shot, it got its own rebound {v}% of the time."), "forced": ("{t} forces a turnover on {v}% of the other team’s trips down the court.", "{t} forced a turnover on {v}% of the other team’s trips down the court."),
    "fg2": ("{t} is making {v}% of its two-pointers.", "{t} made {v}% of its two-pointers."), "fg3": ("{t} is making {v}% of its threes.", "{t} made {v}% of its threes."), "ast": ("{t} is averaging {v} assists a game.", "{t} averaged {v} assists a game."), "blk": ("{t} is blocking {v} shots a game.", "{t} blocked {v} shots a game.")}
def team_records(D):
    for c, (name, phrase, lab, _, base) in TEAM_STATS.items():
        A = D.T.sort_values(c, ascending=False).reset_index(drop=True); i = A.index[A.season == D.S][0]; me, rank = A.loc[i], i + 1
        if rank > 12: continue
        past = A[A.season != D.S]; top = past.iloc[0]; nxt = A[(A.season == D.S) & (A.index != i)].iloc[0]
        gap = (me[c] - top[c]) / A[c].std() if rank == 1 else 0
        adj = name + " " if name else ""
        title = f"{me.team} is off to the {best(rank)} {adj}start since 2006" if D.early else f"{me.team} {'is having' if D.live else 'had'} the {best(rank)} {adj}season since 2006"
        if c == "margin":
            if rank > 1: continue
            title = f"Nobody since 2006 has blown teams out like {me.team}"
        then = "at this point in a season" if D.live else "in a full season"
        u = "%" if c in ("orb", "fg2", "fg3", "forced") else ""
        text = lines(TEAM_SAYS[c][not D.live].format(t=me.team, v=f1(me[c])), per_game(me[c]) if c in ("net", "off", "dfn") else "",
            (f"Nobody had done better {then} since at least 2006, which is as far back as our data goes. The old best was {f1(top[c])}{u}. " if rank == 1 else f"Since 2006, only {num(rank - 1, 'team')} did better {then}. The best number was {f1(top[c])}{u}. ")
            + (f"The next-best team this season {'is' if D.live else 'was'} {nxt.team}, at {f1(nxt[c])}{u}." if nxt[c] <= me[c] else f"{nxt.team} {'is' if D.live else 'was'} the best this season, at {f1(nxt[c])}{u}."),
            f"What usually happens next? {after(past[past.finish.notna()].head(10).finish)}." if D.live else f"In the end, {me.team} {finish_words(me.finish)}." if finish_words(me.finish) else "")
        pts = [[int(r.season), round(r[c], 1), f"{r.team if r.season == D.S else yr(r.season)}: {f1(r[c])}", STAR if j == i else GRAY, int(j == i)] + ([r.team, int(r.team_id)] if j == i else []) for j, r in A.groupby("season").head(12).iterrows()]
        yield idea("team record", me.team_id, f"{D.S}:{c}:{me.team_id}", 72 - 2.2 * (rank - 1) + base + min(gap * 12, 14), title, text, dict(type="dots", x=SEASONS, y=axis(lab, [p[1] for p in pts], "%" if c in ("orb", "fg2", "fg3") else ""), points=pts, legend=["Each season’s top 12 teams", me.team]), [f"We took every D1 team in every season since 2006 {D.when if D.live else 'before the NCAA tournament'} and worked out this number for each: “{lab}.”", *([SAME + D.gap] if D.live else []), "Then we ranked them all to see where this one stands.", *([RATING] if c in ("net", "off", "dfn") else [])],
                   lambda A=A, c=c, me=me, lab=lab: (lambda now: [ranking(now.assign(rec=now.apply(record, axis=1), fin=now.finish), c, lab, pd.concat([me, pd.Series({"key": "team_id"})]), [("rec", "Record"), *([("ortg", "Points per 100, not adjusted")] if c == "off" else []), *([] if D.live else [("fin", "March Madness")])]), by_season(D, A, c, lab, me, me.team), team_games(D, me.season, me.team_id, c)])(A[A.season == D.S]),
                   math=lambda c=c, me=me, top=top, rank=rank: [*(rating_math(D, me.season, me.team_id, c) if c in ("net", "off", "dfn") else [step(f"Add up all of {poss(me.team)} games {D.when if D.live else 'before the NCAA tournament'}. The totals come from the game log below.", stat_line(me.season, me.team_id, c, me[c], label=me.team))]), ALL_YEARS(D, "team"), closing(me.team, f1(top[c]), me[c], top[c], rank == 1)]) | (dict(more=lambda c=c, me=me: LAB.season_so_far(D, me, c)) if D.live and c in ("net", "margin", "off", "fg3m") else {})


PLAYER_STATS = {"pts_g": ("points", "scoring", 0), "reb_g": ("rebounds", "rebounding", 0), "ast_g": ("assists", "passing", 0), "stl_g": ("steals", "steals", -4), "blk_g": ("blocks", "shot-blocking", -2), "f3m_g": ("threes", "three-point", 0), "score": ("", "all-around", 6)}
def player_line(c, r, label):
    if c == "reb_g": return calc("({} offensive + {} defensive rebounds) ÷ {} games", int(r.orb), int(r.drb), int(r.g), to=r[c], label=label)
    if c == "score": return calc("{} total ÷ {} games", float(r.score * r.g), int(r.g), to=r[c], label=label)
    return calc("{} " + PLAYER_STATS[c][0] + " ÷ {} games", int(r[c[:-2]]), int(r.g), to=r[c], label=label)
def score_line(x):
    """Game Score for one game, leaving out whatever is zero."""
    form, vals = many(x.pts, "point"), [int(x.pts)]
    for sign, w, n, *word in (("+", .4, x.fgm, "made shot"), ("−", .7, x.fga, "shot"), ("−", .4, x.fta - x.ftm, "missed free throw"), ("+", .7, x.orb, "offensive rebound"), ("+", .3, x.drb, "defensive rebound"), ("+", 1, x.stl, "steal"), ("+", .7, x.ast, "assist"), ("+", .7, x.blk, "block"), ("−", .4, x.fouls, "foul"), ("−", 1, x.tov, "turnover")):
        if n: form += f" {sign} " + (f"{w} × " if w != 1 else "") + many(n, *word); vals.append(int(n))
    return calc(form, *vals, label="Game Score")
def player_math(D, c, me, top, rank):
    out = []
    if c == "score":
        x = con.execute(f"SELECT p.*, t.opp FROM player_games p JOIN g t USING (game_id, team_id) WHERE p.season = {me.season} AND p.player_id = {me.player_id} AND p.minutes > 0 ORDER BY p.game_date DESC LIMIT 1").df().iloc[0]
        out.append(step(f"Game Score turns a whole box score into one number. Here’s {poss(me.player)} latest game in this data, vs. {x.opp} on {x.game_date:%B} {x.game_date.day}. Good things add, bad things subtract.",
            score_line(x)))
        out.append(step(f"Do that for all {int(me.g)} games, add them up and divide by the number of games.", player_line(c, me, me.player)))
    else: out.append(step(f"Add up all {int(me.g)} of {poss(me.player)} games {D.when if D.live else 'before the NCAA tournament'} and divide. Every game is in the log below.", player_line(c, me, me.player)))
    return out + [ALL_YEARS(D, "player"), closing(me.player, f1(top[c]), me[c], top[c], rank == 1)]
def player_records(D):
    for c, (unit, name, base) in PLAYER_STATS.items():
        A = D.P.sort_values(c, ascending=False).reset_index(drop=True)
        for i in A.index[A.season == D.S][:3]:
            me, rank = A.loc[i], i + 1
            if rank > 40: break
            top = A[A.season != D.S].iloc[0]; now = A[(A.season == D.S) & (A.index != i)]; ahead = int((now[c] > me[c]).sum()); lead = now.iloc[0]
            v = f"{f1(me[c])} {unit} a game" if unit else f"a {f1(me[c])} Game Score"
            title = f"{poss(me.player)} {f1(me[c])} {unit} a game {'is' if D.live else 'was'} the {best(rank)} {'start' if D.early else 'mark by this date' if D.live else 'season'} since 2006" if unit else f"{me.player} {'is having' if D.live else 'had'} the {best(rank)} all-around {'start' if D.early else 'season'} since 2006"
            then = "at this point in a season" if D.live else "in a full season"
            text = lines(f"{me.player} of {me.team} {'is averaging' if D.live else 'averaged'} {v}." if unit else f"{me.player} of {me.team} {'is putting' if D.live else 'put'} up one of the best all-around {'starts to a season' if D.early else 'seasons'} we’ve seen since 2006.",
                "" if unit else f"{SCORE_SAYS} He {'is averaging' if D.live else 'averaged'} {f1(me[c])}.",
                f"No D1 player had averaged that many {then} since at least 2006. The old high was {f1(top[c])}." if rank == 1 and unit else f"No D1 player had averaged a score that high {then} since at least 2006. The old high was {f1(top[c])}." if rank == 1 else f"That’s the {best(rank)} average by any D1 player {then} since 2006. The highest was {f1(top[c])}.",
                f"Second place this season {'is' if D.live else 'was'} {lead.player} of {lead.team}, at {f1(lead[c])}." if ahead == 0 else f"This season, {'only ' if ahead == 1 else ''}{listing(f'{r.player} ({r.team}, {f1(r[c])})' for _, r in now.head(ahead).iterrows())} {'is' if ahead == 1 else 'are'} ahead of him.")
            bg = pd.concat([A.groupby("season").head(12), A.loc[[i]]]).drop_duplicates(["season", "player_id"])
            pts = [[int(r.season), round(r[c], 1), f"{r.player + ', ' + r.team if r.season == D.S else yr(r.season)}: {f1(r[c])}", STAR if j == i else GRAY, int(j == i)] + ([r.team, int(r.team_id)] if j == i else []) for j, r in bg.iterrows()]
            yield idea("player record", me.player_id, f"{D.S}:{c}:{me.player_id}", 76 - .8 * (rank - 1) + base, title, text, dict(type="dots", x=SEASONS, y=axis((unit[0].upper() + unit[1:] if unit else "Game Score: the whole box score in one number (10 is solid, 20 is star level)") + (" per game" if unit else ""), [p[1] for p in pts]), points=pts, legend=["Each season’s top 12", me.player]), [f"We took every player averaging 20 or more minutes a game in every season since 2006 {D.when if D.live else 'before the NCAA tournament'}.", *([SAME + D.gap] if D.live else []), "Then we ranked them all to see where this one stands.", *(["Game Score = points + 0.4 × field goals made − 0.7 × field goals tried − 0.4 × free throws missed + 0.7 × offensive rebounds + 0.3 × defensive rebounds + steals + 0.7 × assists + 0.7 × blocks − 0.4 × fouls − turnovers."] if c == "score" else [])],
                       lambda A=A, c=c, me=me, name=(unit[0].upper() + unit[1:] if unit else "Game Score") + " per game": [ranking(A, c, name, pd.concat([me, pd.Series({"key": "player_id"})]), [("mpg", "Minutes per game")], who="Player"), by_season(D, A, c, name, me, me.player, "Players"), player_games(D, me)],
                       math=lambda c=c, me=me, top=top, rank=rank: player_math(D, c, me, top, rank)) | (dict(more=lambda c=c, me=me, unit=unit: [lab.his_games(D, me, c, unit, f"{poss(last_name(me.player))} games this season")]) if D.live else {})


def champ_math(D, C, hot, mid):
    top = hot.iloc[0]; v = C.net.sort_values().tolist(); n = len(v)
    bar = step(f"Next, the bar. Line up all {n} champions by their rating on this date. With {n}, the middle is halfway between numbers {n // 2} and {n // 2 + 1}.", calc("({} + {}) ÷ 2", v[n // 2 - 1], v[n // 2], to=mid, label="The bar")) if n % 2 == 0 else step(f"Next, the bar. Line up all {n} champions by their rating on this date. The one in the middle was at {f1(mid)}.")
    return [*rating_math(D, top.season, top.team_id, "net"), bar, step(f"Last, compare every team this year with {f1(mid)}. {top.team} clears it by the most. {len(hot)} team{'s are' if len(hot) > 1 else ' is'} at or above it.", calc("{} − {}", round(top.net, 1), round(mid, 1), label=f"{top.team} clears it by"), end=True)]
def champion_starts(D):
    if not D.live: return
    now, C = D.T[D.T.season == D.S], D.T[D.T.finish == "Champion"]; mid = C.net.median(); hot = now[now.net >= mid].sort_values("net", ascending=False)
    if len(hot) < 1: return
    names = hot.team.head(6).tolist(); n = len(hot); low = C.sort_values("net").iloc[0]
    text = lines(f"{'One team is' if n == 1 else f'{n} teams are'} as good right now as a typical national champion was at this point in its season.",
        f"To compare them, we look at how much each team would beat an average D1 team by over 100 trips down the court. For the typical champion, it was already {f1(mid)} points by this date.",
        f"{'The one team' if n == 1 else 'The teams'} at or above that this year: {listing(names)}{f', plus {n - 6} more' if n > 6 else ''}.",
        f"You don’t have to be there yet, though. One champion was only {f1(low.net)} points better than average at this point and still won it all.")
    pts = [[round(r.off, 1), round(r.dfn, 1), f"{r.team}: {f1(r.net)} better than average", GRAY, 0] for r in now[now.net < mid].itertuples()] + [[round(r.off, 1), round(r.dfn, 1), f"A past champion on this date: {f1(r.net)}", OTHER, 0] for r in C.itertuples()] + [[round(r.off, 1), round(r.dfn, 1), f"{r.team} now: {f1(r.net)}", STAR, int(k < 5)] for k, r in enumerate(hot.itertuples())]
    for p, k in zip(pts[-n:], hot.team_id): p += [p[2].split(" now")[0], int(k)]
    yield idea("champion check", "champions", f"{D.S}:{D.cut:%m}", 80, f"{n} team{'s' if n > 1 else ''} " + (f"{'have' if n > 1 else 'has'} started like a national champion" if D.early else f"{'look' if n > 1 else 'looks'} like a national champion"), text, dict(type="dots", x=axis("Offense: points better than average per 100 possessions", [p[0] for p in pts], plus=True), y=axis("Defense: points better than average per 100 possessions", [p[1] for p in pts], plus=True), points=pts, legend=["Everyone else this year", "Started like a champ" if D.early else "Looks like a champ", "Past champions, same date"]), [f"We rated every team in every season using only games {D.when}.", SAME + D.gap, f"The bar is the middle champion: half of past title teams were better than {f1(mid)} on this date and half were worse.", RATING],
               lambda: [table("Every past champion on this date", ["Season", "Record", "Offense", "Defense", "Rating", "National rank"], [[yr(r.season), record(r), r.off, r.dfn, r.net, int((D.T[D.T.season == r.season].net > r.net).sum()) + 1] for r in C.sort_values("season", ascending=False).itertuples()]),
                        table("This year’s top 40", ["Rank", "Team", "Record", "Offense", "Defense", "Rating", "Above the bar?"], [[i + 1, r.team, record(r), r.off, r.dfn, r.net, "Yes" if r.net >= mid else ""] for i, r in enumerate(now.sort_values("net", ascending=False).head(40).itertuples())], hi=range(n))], "Up and to the right is better at both.", math=lambda: champ_math(D, C, hot, mid))


def lucky(D):
    if not D.live or D.games < 9: return
    A = D.T.copy(); b = np.polyfit(A.margin, A.win, 1); A["luck"] = A.win - np.polyval(b, A.margin)
    full = con.execute("SELECT t.season, t.team_id, sum(t.won::INT) fw, count(*) fg FROM team_games t JOIN games x USING (game_id) WHERE NOT x.ncaa_tourney GROUP BY 1, 2").df()
    A = A.merge(full, on=["season", "team_id"]); A["rest"] = 100 * (A.fw - A.w) / (A.fg - A.g).clip(lower=1); now = A[A.season == D.S]
    for sign, word in ((1, "lucky"), (-1, "unlucky")):
        q = now[(now.margin > 3) if sign > 0 else (now.margin > 5)]
        if q.empty: continue
        me = q.loc[(q.luck * sign).idxmax()]; past = A[(A.season != D.S) & (A.luck * sign >= me.luck * sign * .8) & ((A.win - me.win).abs() < 12) & (A.fg - A.g >= 8)]
        same = A[(A.season != D.S) & ((A.win - me.win).abs() < 4) & (A.fg - A.g >= 8)]
        if len(past) < 12 or abs(me.luck) < 12 or (past.rest.mean() - same.rest.mean()) * sign > -3: continue
        rec = f"{int(me.w)}-{int(me.g - me.w)}"; cw, cl = con.execute(f"SELECT coalesce(sum(won::INT), 0), coalesce(sum((NOT won)::INT), 0) FROM g WHERE season = {D.S} AND team_id = {me.team_id} AND abs(pts - opp_pts) <= 5").fetchone()
        close = f"The reason is close games. {me.team} is {cw}-{cl} in games decided by 5 or less, and winning {'those all the time' if sign > 0 else 'so few of those'} usually comes down to luck." if (cw - cl) * sign >= 3 else ""
        title = f"Don’t trust {poss(me.team)} {rec} record" if sign > 0 else f"{me.team} is way better than {rec}"
        text = lines(f"{me.team} is {rec}, but it hasn’t really played like a {rec} team." if sign > 0 else f"{me.team} is {rec}, but it has played a lot better than that.",
            f"It wins by {f1(abs(me.margin))} points a game on average. Teams that win by that much usually win about {np.polyval(b, me.margin):.0f}% of their games. {me.team} has won {me.win:.0f}%.", close,
            f"We found {len(past)} past teams that were in this same spot at this point in a season. They won {past.rest.mean():.0f}% of their games the rest of the way. All teams with about this record won {same.rest.mean():.0f}%, so {'expect a few more losses than the record says' if sign > 0 else 'expect more wins than the record says'}.")
        best = set(now.nlargest(25, "net").team_id)
        pts = [[round(r.margin, 1), round(r.win, 1), f"{r.team}: {int(r.w)}-{int(r.g - r.w)}, {r.margin:+.1f} a game", STAR if r.team_id == me.team_id else GRAY, int(r.team_id == me.team_id), *([r.team, int(r.team_id)] if r.team_id in best or r.team_id == me.team_id else [])] for r in now.itertuples()]
        for p in pts:
            if p[4]: p.append(me.team)
        yield idea("luck", me.team_id, f"{D.S}:{word}:{me.team_id}", 70 + min(abs(me.luck) - 12, 12) * .6, title, text, dict(type="dots", x=axis("Average scoring margin, in points per game", now.margin, plus=True), y=axis("Share of games won", now.win, "%"), points=pts, trend=[round(b[0], 4), round(b[1], 2)], linename="What’s normal", gap=f"{abs(round(me.win) - round(float(np.polyval(b, me.margin)))):.0f}", gapword="%", corners=["Lucky so far", "", "", "Unlucky so far"], legend=["Every D1 team", me.team]), ["For every team, we compared its record with its average scoring margin. Good teams win by a lot, so margin tells you what a record should be.", f"Then we found every past team in a similar spot on this date: about the same record, and at least 80% as far from what its margin says. There are {len(past)}.", "Last, we checked how those teams did the rest of the season, before the NCAA tournament.", SAME + D.gap],
                   lambda me=me, past=past, sign=sign: [team_games(D, me.season, me.team_id, "margin"), table(f"The {len(past)} similar past teams, by season", ["Season", "Teams", "Average margin", "Win % then", "Win % the rest of the way"], [[yr(int(s)), len(q), q.margin.mean(), q.win.mean(), q.rest.mean()] for s, q in sorted(past.groupby("season"), key=lambda x: -x[0])]),
                            table(f"This year’s {'luckiest' if sign > 0 else 'unluckiest'} teams", ["Team", "Record", "Margin", "Win %", "Win % you’d expect"], [[r.team, record(r), r.margin, r.win, r.win - r.luck] for r in now.sort_values("luck", ascending=sign < 0).head(25).itertuples()], "Includes teams with losing margins, which we skip when picking the headline.")], "The line shows the record you’d expect from the scoring margin.",
                   math=lambda me=me, past=past, same=same: [step(f"First, how much does {me.team} win or lose by on average?", stat_line(me.season, me.team_id, "margin", me.margin, label="Margin")),
                       step(f"Next, what record goes with that? We drew the line that best fits all {len(D.T):,} team seasons in our data: each point of margin is worth {b[0]:.1f}% more wins, starting from {b[1]:.1f}%.", calc("{} × {} + {}", float(b[0]), float(me.margin), float(b[1]), to=float(np.polyval(b, me.margin)), d=0, unit="%", label="Expected")),
                       step("Now the real record.", calc("{} wins ÷ {} games × 100", int(me.w), int(me.g), to=me.win, d=0, unit="%", label="Actual")),
                       step(f"Then we took the {len(past)} past teams in a similar spot and averaged how often each one won the rest of the way.", calc("{} ÷ {} teams", float(past.rest.sum()), len(past), to=past.rest.mean(), d=0, unit="%", label="Similar teams")),
                       step(f"And the {len(same)} past teams with about the same record, no matter their margin.", calc("{} ÷ {} teams", float(same.rest.sum()), len(same), to=same.rest.mean(), d=0, unit="%", label="Same record"), end=True)]) | (dict(more=lambda me=me: [lab.margins(D, me, f"{poss(me.team)} close games are in orange", lambda r: abs(r.pts - r.opp_pts) <= 5)]) if (cw - cl) * sign >= 3 else {})


def twin_math(A, cols, w, me, o, i, j, gap):
    sd = A[list(cols)].std(); part = {c: abs(me[c] - o[c]) / sd[c] * k for c, k in zip(cols, w)}
    lines = [calc(f"({{}} − {{}}) ÷ {{}} × {k:g}", max(me[c], o[c]), min(me[c], o[c]), float(sd[c]), d=3, to=part[c], label=n, places=2) for (c, n), k in zip(cols.items(), w)]
    return [step(f"For each stat, take the difference between {me.player} and {o.player}. Divide by how much that stat usually varies from player to player, so blocks and points can be compared. Then multiply by how much we count it.", *lines),
            step("Square the eight gaps, add them up and take the square root. It’s the same way you’d measure the distance between two points on a map.", calc("√(" + " + ".join(["{}²"] * len(cols)) + ")", *part.values(), d=2, to=gap, places=3, label="Total gap")),
            step(f"We did that for all {len(A) - 1:,} other rotation players in D1. The smallest gap wins, and that was {o.player} at {gap:.2f}.", end=True)]
def twins(D):
    cols = {"pts_g": "Points", "reb_g": "Rebounds", "ast_g": "Assists", "stl_g": "Steals", "blk_g": "Blocks", "f3m_g": "Threes made", "tov_g": "Turnovers", "ts": "True shooting %"}; w = np.array([1.5, 1.2, 1.2, .8, .9, 1, .5, 1])
    A = D.P[D.P.season == D.S].reset_index(drop=True); Z = ((A[list(cols)] - A[list(cols)].mean()) / A[list(cols)].std()).values * w; pct = A[list(cols)].rank(pct=True) * 100; seen = set()
    star = A.sort_values("score", ascending=False).head(40)
    for k, i in enumerate(star.index):
        me = A.loc[i]; d = np.sqrt(((Z - Z[i]) ** 2).sum(1)); d[i] = 99; j = int(np.argmin(d)); o = A.loc[j]; pair = tuple(sorted((int(me.player_id), int(o.player_id))))
        if d[j] > 1.6 or pair in seen: continue
        seen.add(pair); line = lambda r: f"{f1(r.pts_g)} points, {f1(r.reb_g)} rebounds and {f1(r.ast_g)} assists"
        text = lines(f"Cover up the names and it’s hard to tell {me.player} of {me.team} from {o.player} of {o.team}.",
            f"{me.player} {'is averaging' if D.live else 'averaged'} {line(me)} a game.", f"{o.player} {'is averaging' if D.live else 'averaged'} {line(o)}.",
            f"We compared {last_name(me.player)} with all {len(A) - 1:,} other D1 players who get at least 20 minutes a game. We looked at eight stats at once, including steals, blocks, threes, turnovers and shooting. {o.player} was the closest match.")
        rows = [dict(label=n, a=round(pct.loc[i, c]), b=round(pct.loc[j, c]), ta=f1(me[c]), tb=f1(o[c])) for c, n in cols.items()]
        yield idea("twin", me.player_id, f"{D.S}:{pair[0]}-{pair[1]}", 74 - 6 * d[j] - .35 * k + (o.score - 15) * .8, f"{me.player} and {o.player} {'are having' if D.live else 'had'} the same season", text, dict(type="pairs", names=[f"{me.player}, {me.team}", f"{o.player}, {o.team}"], rows=rows, lo=0, hi=100, xlabel=f"Percentile among D1 rotation players {'this season' if D.live else 'that season'} (100 is the most)"), ["We compared eight stats per game: points, rebounds, assists, steals, blocks, threes made, turnovers and true shooting (scoring efficiency on all shots).", "Each stat is measured by how unusual it is, so one extra block counts for more than one extra point. Points, rebounds and assists count a bit more.", "The gap is the total distance between two players. Smaller means more alike.", "A rotation player is anyone averaging 20 or more minutes a game."],
                   lambda me=me, o=o, d=d: [table("The closest matches", ["Gap", "Player", "Team", "Pts", "Reb", "Ast", "Stl", "Blk", "3PM", "TO", "TS%"], [[f"{g:.2f}" if g else "", r.player, r.team, r.pts_g, r.reb_g, r.ast_g, r.stl_g, r.blk_g, r.f3m_g, r.tov_g, r.ts] for g, r in [(0, me)] + [(d[x], A.loc[x]) for x in np.argsort(d)[:15]]], hi=[0]), player_games(D, me), player_games(D, o)], "Actual per-game numbers are at the right.", math=lambda i=i, j=j, me=me, o=o, d=d: twin_math(A, cols, w, me, o, i, j, d[j]))


def hot_shooters(D):
    if not D.live or D.games < 8: return
    A = D.P[D.P.f3a >= 3.5 * D.games].copy(); full = con.execute("SELECT season, player_id, sum(fg3m) m3, sum(fg3a) a3 FROM player_games GROUP BY 1, 2").df(); A = A.merge(full, on=["season", "player_id"]); A["rest_a"] = A.a3 - A.f3a; A["rest"] = 100 * (A.m3 - A.f3m) / A.rest_a.clip(lower=1)
    now = A[A.season == D.S].sort_values("fg3", ascending=False)
    if now.empty: return
    me = now.iloc[0]; past = A[(A.season != D.S) & (A.fg3 >= max(me.fg3 - 5, 44)) & (A.rest_a >= 50)]
    if me.fg3 < 47 or len(past) < 15: return
    keep = (past.rest >= me.fg3).sum()
    usual = D.T[D.T.season == D.S].fg3.mean()
    text = lines(f"{me.player} of {me.team} has made {int(me.f3m)} of his {int(me.f3a)} threes this season. That’s {me.fg3:.1f}%.",
        f"History says he’ll cool off. Since 2006, {len(past)} other players were about this hot at this point in a season, making {past.fg3.mean():.1f}% of their threes on average. The rest of the season, they made {past.rest.mean():.1f}%.",
        f"{'Not one of them' if keep == 0 else 'Only one of them' if keep == 1 else f'Just {keep} of them'} kept making {me.fg3:.1f}% or more. But {past.rest.mean():.1f}% would still be great. The average team makes {usual:.1f}%.")
    pts = [[round(r.fg3, 1), round(r.rest, 1), f"{r.fg3:.0f}%, then {r.rest:.0f}%", GRAY, 0] for r in past.itertuples()]
    yield idea("hot shooter", me.player_id, f"{D.S}:{me.player_id}", 75, f"{me.player} is hitting {me.fg3:.0f}% from three. It probably won’t last", text, dict(type="dots", x=axis(f"Three-point % {D.when}", [p[0] for p in pts] + [me.fg3], "%"), y=axis("Three-point % the rest of the season", [p[1] for p in pts] + [me.fg3], "%"), points=pts, trend=[1, 0], linename="Same as before", corners=["Got even hotter", "", "", "Cooled off"], mark=dict(x=round(me.fg3, 1), text=me.player), legend=["Past hot starts"]), [f"We found every player since 2006 who was making at least {max(me.fg3 - 5, 44):.0f}% of their threes on this date, on 3.5 or more tries per team game, with at least 50 more tries after it.", "Then we looked up what they shot the rest of that season, including the postseason.", "Each player’s season is cut off at the same date." + D.gap],
               lambda: [table("The hottest shooters this season", ["Player", "Team", "Threes", "Three-point %"], [[r.player, r.team, f"{int(r.f3m)}-{int(r.f3a)}", r.fg3] for r in now.head(25).itertuples()], hi=[0]), table(f"The {len(past)} past hot starts, by season", ["Season", "Players", "Three-point % then", "Three-point % after"], [[yr(int(s)), len(q), q.fg3.mean(), q.rest.mean()] for s, q in sorted(past.groupby("season"), key=lambda x: -x[0])]), player_games(D, me)], "Dots below the line cooled off. Dots above it got even hotter.",
               math=lambda: [step(f"First, {poss(me.player)} percentage {D.when}.", calc("{} made ÷ {} tried × 100", int(me.f3m), int(me.f3a), to=me.fg3, unit="%", label=me.player)),
                   step(f"Next, average the {len(past)} past players who were about that hot on this date.", calc("{} ÷ {} players", float(past.fg3.sum()), len(past), to=past.fg3.mean(), d=0, unit="%", label="At this point")),
                   step("Then do the same with what each of them shot the rest of the season.", calc("{} ÷ {} players", float(past.rest.sum()), len(past), to=past.rest.mean(), d=0, unit="%", label="The rest of the way")),
                   step(f"Last, count how many shot {me.fg3:.1f}% or better after this date.", calc("{} ÷ {} players × 100", int(keep), len(past), unit="%", label="Kept it up"), end=True)]) | dict(more=lambda: [lab.his_games(D, me, "f3m_g", "threes", f"{poss(last_name(me.player))} threes, game by game")])


def conf_math(D, me, h, rank, low):
    q = D.T[(D.T.season == D.S) & (D.T.conf == me.conf)].sort_values("net", ascending=False); top = q.iloc[0]; old = h[h.season != D.S].sort_values("net"); old = old.iloc[0] if low == 1 else old.iloc[-1]; a, b = round(me.net, 1), round(old.net, 1)
    return [*rating_math(D, D.S, top.team_id, "net"), step(f"Do that for every team in the {me.conf}, add up the {len(q)} ratings and divide by {len(q)}.", calc("(" + " + ".join(["{}"] * len(q)) + ") ÷ {} teams", *map(float, q.net), len(q), to=me.net, label=f"{me.conf} average")),
            step(f"Last, compare it with the {me.conf}’s {'next highest' if rank == 1 else 'next lowest' if low == 1 else 'best'} season, {yr(int(old.season))}.", calc("{} − {}", max(a, b), min(a, b), label=f"{'Higher' if a >= b else 'Lower'} by"), end=True)]
def conferences(D):
    A = D.T[D.T.conf.notna()].groupby(["season", "conf"]).agg(net=("net", "mean"), n=("net", "size")).reset_index(); A = A[A.n >= 6]; now = A[A.season == D.S].sort_values("net", ascending=False)
    top = D.T[D.T.season == D.S].nlargest(25, "net").conf.value_counts()
    def in_top(c): n = int(top.get(c, 0)); return f"The {c} has {n} of our top 25 teams{', more than anyone else' if n == top.max() and (top == n).sum() == 1 else ''}." if n else ""
    for k, me in enumerate(now.head(8).itertuples()):
        h = A[A.conf == me.conf]; rank = int((h.net > me.net).sum()) + 1; low = int((h.net < me.net).sum()) + 1; overall = int((A.net > me.net).sum()) + 1
        if len(h) < 12 or not (rank == 1 or low == 1 or (k == 0 and overall <= 3)): continue
        others = now[now.conf != me.conf].conf.head(4).tolist(); verb = "is" if D.live else "was"
        title = f"The {me.conf} {verb} the strongest {'conference anyone has been' if overall == 1 else 'it has been'} since 2006" if rank == 1 else f"The {me.conf} {verb} the weakest it has been since 2006" if low == 1 else f"The {me.conf} is on top again"
        old = h[h.season != D.S].sort_values("net"); old = old.iloc[0] if low == 1 else old.iloc[-1]; then = "at this point in a season" if D.live else "in a full season"
        text = lines(f"Over 100 trips down the court, the average {me.conf} team would {'beat' if me.net > 0 else 'lose to'} an average D1 team by {f1(abs(me.net))} points.", in_top(me.conf),
            f"That {'makes' if D.live else 'made'} it {'the best' if k == 0 else 'the ' + nth(k + 1) + '-best'} conference this season" + (f", and the {best(overall)} we’ve seen from any conference {then} since 2006." if overall <= 10 else "."),
            f"The {me.conf} had never been this good {then} in our data. Its old high was {f1(old.net)}, in {yr(int(old.season))}." if rank == 1 else f"The {me.conf} had never been this weak {then} in our data. Its old low was {f1(old.net)}, in {yr(int(old.season))}." if low == 1 else f"The best the {me.conf} has ever been {then} is {f1(old.net)}, in {yr(int(old.season))}.")
        series = [dict(name=c, color=GRAY, pts=[[int(r.season), round(r.net, 1)] for r in A[A.conf == c].itertuples()]) for c in others] + [dict(name=me.conf, color=STAR, pts=[[int(r.season), round(r.net, 1)] for r in h.itertuples()])]
        yield idea("conference", me.conf, f"{D.S}:{me.conf}", 66 + 8 * (overall <= 3) + 4 * (rank == 1) - 2 * k, title, text, dict(type="lines", x=SEASONS, y=axis("Points better than an average D1 team, per 100 possessions", [p[1] for s in series for p in s["pts"]], plus=True), series=series), [f"We rated every D1 team {D.when}, then averaged the teams in each conference.", RATING, *([SAME + D.gap] if D.live else []), "Conferences change members over the years, so this compares the league as it was each season."],
                   lambda me=me: [table(f"{me.conf} teams in {yr(D.S)}", ["Team", "Record", "Offense", "Defense", "Rating"], [[r.team, record(r), r.off, r.dfn, r.net] for r in D.T[(D.T.season == D.S) & (D.T.conf == me.conf)].sort_values("net", ascending=False).itertuples()]),
                            table(f"Every conference in {yr(D.S)}", ["Rank", "Conference", "Teams", "Average rating"], [[i + 1, r.conf, r.n, r.net] for i, r in enumerate(now.itertuples())], hi=[now.conf.tolist().index(me.conf)]), table("The strongest conferences in any season", ["Rank", "Conference", "Season", "Teams", "Average rating"], [[i + 1, r.conf, yr(r.season), r.n, r.net] for i, r in enumerate(A.sort_values("net", ascending=False).head(30).itertuples())]),
                            table(f"The {me.conf} every season", ["Season", "Teams", "Average rating"], [[yr(r.season), r.n, r.net] for r in A[A.conf == me.conf].sort_values("season", ascending=False).itertuples()])], "Conferences change members over the years.", math=lambda me=me, low=low, rank=rank, h=h: conf_math(D, me, h, rank, low))


def movers(D):
    F = LAST_YEAR(D); A = D.T[D.T.season == D.S].merge(F, on="team_id"); A["jump"] = A.net - A.before
    for sign in (1, -1):
        me = A.loc[(A.jump * sign).idxmax()]; r = int((A.net > me.net).sum()) + 1; rb = int((A.before > me.before).sum()) + 1
        if sign > 0 and r > 120 or sign < 0 and rb > 120: continue
        title = f"{me.team} {'has made' if D.live else 'made'} the biggest leap in the country" if sign > 0 else f"Nobody {'has fallen' if D.live else 'fell'} harder than {me.team}"
        champ = con.execute(f"SELECT count(*) FROM results WHERE season = {D.S - 1} AND team_id = {me.team_id} AND ncaa_finish = 'Champion'").fetchone()[0]
        side = lambda v: f"{f1(abs(v))} points {'better' if v >= 0 else 'worse'} than average"; now_is = "Now it’s" if D.live else "This season it was"
        text = lines(f"{me.team} won the national title last season and went into that tournament as the {best(rb)} team in the country by our numbers. {now_is} {nth(r)}." if champ and sign < 0 else f"By our numbers, {me.team} was the {best(rb)} team in the country at the end of last season. {now_is} {nth(r)}.",
            f"{RANKS} Over 100 trips down the court, {me.team} went from {side(me.before)} to {side(me.net)}.", f"No other D1 team {'has ' if D.live else ''}{'improved' if sign > 0 else 'dropped'} that much since last season.")
        top25 = set(A.nlargest(25, "net").team_id)
        pts = [[round(q.before, 1), round(q.net, 1), f"{q.team}: {q.before:+.1f} to {q.net:+.1f}", STAR if q.team_id == me.team_id else GRAY, int(q.team_id == me.team_id), *([q.team, int(q.team_id)] if q.team_id in top25 or q.team_id == me.team_id else [])] for q in A.itertuples()]
        for p in pts:
            if p[4]: p.append(me.team)
        yield idea("mover", me.team_id, f"{D.S}:{sign}:{me.team_id}", (71 if sign > 0 else 68) + 8 * champ, title, text, dict(type="dots", x=axis(f"End of {yr(D.S - 1)}: points better than an average team, per 100 possessions", A.before, plus=True), y=axis(f"{D.when[0].upper() + D.when[1:]}: points better than an average team, per 100 possessions", A.net, plus=True), points=pts, trend=[1, 0], linename="Same as last season", gap=f"{abs(round(me.net, 1) - round(me.before, 1)):.1f}", corners=["Better than last season", "", "", "Worse than last season"], legend=["Every D1 team", me.team]), [f"We rated every D1 team at the end of {yr(D.S - 1)} (before the NCAA tournament) and again {D.when}, then ranked the change.", RATING], lambda me=me, A=A, sign=sign: [table("Every team’s change", ["Team", f"Rating {yr(D.S - 1)}", f"Rating {'now' if D.live else yr(D.S)}", "Change"], [[q.team, q.before, q.net, q.jump] for q in A.sort_values("jump", ascending=sign < 0).itertuples()], hi=[0]), team_games(D, D.S, me.team_id)], "Rating is points better than an average team per 100 possessions. Above the line means better than last year.",
                   math=lambda me=me: [*rating_math(D, D.S, me.team_id, "net"), step(f"Last season’s rating is worked out the same way, using every game before the NCAA tournament. {me.team} finished at {me.before:+.1f}.".replace("-", "−")), step("Now subtract last season from this one.", calc("{} − {}", float(me.net), float(me.before), to=me.jump, plus=True, label="Change"), end=True)]) | dict(more=lambda me=me: [lab.both_ends(D, me)])
def LAST_YEAR(D):
    q = con.execute(f"SELECT t.team_id, opp_id, off_eff, CASE WHEN coalesce(t.neutral_site, false) THEN 0 WHEN home_away = 'home' THEN 1 ELSE -1 END h FROM team_games t JOIN games x USING (game_id) WHERE t.season = {D.S - 1} AND t.d1_game AND NOT x.ncaa_tourney").fetchnumpy()
    r, _ = rate(q["team_id"], q["opp_id"], q["h"], q["off_eff"]); avg = q["off_eff"].mean(); return pd.DataFrame([(i, a - b, a - avg, avg - b) for i, (a, b) in r.items()], columns=["team_id", "before", "off0", "dfn0"])


SPORT = {"threes": ("Teams have never shot this many threes", "Teams have never shot so few threes", "{v}% of all shots are threes", "Share of shots that are threes", "%"), "fg3": ("Three-point shooting is the best it’s been", "Three-point shooting is the worst it’s been", "teams are making {v}% of their threes", "Three-point percentage", "%"),
         "fg2": ("Nobody has ever finished inside like this", "Two-point shooting is the worst it’s been", "teams are making {v}% of their twos", "Two-point percentage", "%"), "ft": ("The best free throw shooting on record", "The worst free throw shooting on record", "teams are making {v}% of their free throws", "Free throw percentage", "%"),
         "tov": ("Turnovers are at a 20-year high", "Nobody turns it over anymore", "teams turn it over on {v}% of their trips down the court", "Turnovers per 100 possessions", ""), "orb": ("Crashing the boards is back in a big way", "Offensive rebounding is dying", "teams get back {v}% of their own misses", "Share of its own misses a team rebounds", "%"),
         "ftr": ("Everyone is living at the foul line", "Trips to the foul line are drying up", "teams shoot {v} free throws for every 100 shots", "Free throws per 100 shots", ""), "ppg": ("Scoring is the highest it’s been", "Scoring is the lowest it’s been", "the average team scores {v} points a game", "Points per game", ""),
         "pace": ("The fastest college basketball in 20 years", "The slowest college basketball in 20 years", "each team gets the ball {v} times a game", "Possessions per game", ""), "ortg": ("Offenses have never been this good", "Offenses are the worst they’ve been", "teams score {v} points for every 100 trips down the court", "Points per 100 possessions", ""),
         "assisted": ("The most team ball in 20 years", "Basketball has never been this one-on-one", "{v}% of baskets are assisted", "Share of baskets that are assisted", "%"), "stl": ("Pickpockets are everywhere", "Steals are disappearing", "the average team gets {v} steals a game", "Steals per game", "")}
def sport_math(D, c, unit, me, ref, when):
    now, old = D.T[D.T.season == D.S], D.T[D.T.season == when]; t = now.sort_values("net", ascending=False).iloc[0]; a, b = round(me, 1), round(ref, 1)
    return [step(f"Start with one team. Here’s {t.team} {D.when}.", stat_line(D.S, t.team_id, c, t[c], unit, t.team)), step(f"Do that for all {len(now)} teams this season, add them up and divide.", calc("{} ÷ {} teams", float(now[c].sum()), len(now), to=me, unit=unit, label=yr(D.S))),
            step(f"Now the same thing for {yr(when)}, the old {'high' if me > ref else 'low'}.", calc("{} ÷ {} teams", float(old[c].sum()), len(old), to=ref, unit=unit, label=yr(when))), step("Last, compare.", calc("{} − {}", max(a, b), min(a, b), label="Up by" if me > ref else "Down by"), end=True)]
def sport_wide(D):
    A = D.T.groupby("season")[list(SPORT)].mean()
    for c, (hi, lo, phrase, lab, unit) in SPORT.items():
        v = A[c]; me = v[D.S]; past = v.drop(D.S); up = me > past.max()
        if not (up or me < past.min()) or not D.live or f1(me) == f1(past.max() if up else past.min()): continue
        ref = past.max() if up else past.min(); when = past.idxmax() if up else past.idxmin(); far = past.min() if up else past.max(); fw = past.idxmin() if up else past.idxmax()
        say = phrase.format(v=f1(me))
        text = lines(f"{say[0].upper() + say[1:]} this season.", f"That’s the {'highest' if up else 'lowest'} we’ve seen at this point in any season since 2006. The old {'high' if up else 'low'} was {f1(ref)}{unit}, in {yr(when)}. " + f"For comparison, it was {f1(far)}{unit} at this point in {yr(fw)}, the {'lowest' if up else 'highest'} we’ve seen.")
        if c == "threes": half = lambda s: int((D.T[D.T.season == s].threes > 50).sum()); now3, then3 = D.T[D.T.season == D.S].fg3.mean(), D.T[D.T.season == fw].fg3.mean(); text += f"\nTeams aren’t any better at making them. They hit {f1(now3)}% now and {f1(then3)}% back then." * bool(now3 < then3 + .5) + f"\n{num(half(D.S), 'team')} take more than half their shots from three. At this point in {yr(fw)}, {half(fw) or 'nobody'} did."
        yield idea("whole sport", c, f"{D.S}:{c}", 67 + min(abs(me - ref) / past.std() * 6, 8), hi if up else lo, text, dict(type="lines", x=SEASONS, y=axis(lab, v, unit, pad=.15), series=[dict(name="D1 average", color=STAR, pts=[[int(s), round(q, 1)] for s, q in v.items()])], callouts=[[int(D.S), f1(me) + unit], [int(fw), f1(far) + unit]]), [f"We worked out this number for every D1 team {D.when} in each season: “{lab}.”", "Then we averaged all the teams, so each one counts the same.", SAME + D.gap], lambda c=c, lab=lab, unit=unit: [table("Every season on this date", ["Season", "Teams", "Games per team", lab], [[yr(s), len(q), q.g.mean(), f"{q[c].mean():.2f}{unit}"] for s, q in sorted(D.T.groupby("season"), key=lambda t: -t[0])], hi=[0]),
                    table(f"Every team this season", ["Team", "Games", lab], [[q.team, q.g, q[c]] for _, q in D.T[D.T.season == D.S].sort_values(c, ascending=False).iterrows()])], "All D1 teams, every season measured on the same date.", math=lambda c=c, lab=lab, unit=unit, ref=ref, when=when, me=me: sport_math(D, c, unit, me, ref, when))


BIG_PICTURE = {"big picture", "coaching", "whole sport"}  # about the sport over the years, not this season's teams and players
LAB = lab  # team_records uses "lab" for something else
AREAS = {  # one research round each
    "games": [lab.comeback, lab.big_night, lab.upset, lab.chain, lab.wild_game, lab.dry_spell, lab.deep_holes], "teams": [team_records, movers, lucky, conferences, lab.three_luck, lab.no_star, lab.in_front, lab.then_and_now],
    "players": [player_records, twins, hot_shooters, lab.heavy_load, lab.rare_mix, lab.connection, lab.sixth_man, lab.point_guards], "shots": [lab.shot_quality, lab.shot_map, lab.shot_clock],
    "styles": [lab.rule_breakers, lab.one_of_a_kind, lab.kill_shots, lab.two_ways, lab.what_if], "big trends": [champion_starts, lab.short_list, sport_wide]}
editor.use(con=con, f1=f1, nth=nth)
lab.use(**{k: v for k, v in globals().items() if k in "con idea table axis SEASONS SAME RATING yr nth last_name f1 poss listing record box rating_math player_games ranking by_season stat_line player_line score_line poss last_name lines num per_game best RANKS SCORE_SAYS".split()})


# ---------- who cares? ----------
def interest(D):
    """How many people care about each team, 0 to 10: how many fans show up, how often it finishes ranked, and how good it is right now.
    Attendance alone sells Duke short, because Cameron only holds about 9,300."""
    crowd = con.execute(f"SELECT home_id, avg(attendance) a FROM games WHERE season IN ({D.S}, {D.S - 1}) AND game_date <= DATE '{D.cut or TODAY}' AND NOT neutral_site AND attendance > 0 GROUP BY 1 HAVING count(*) >= 5").df().set_index("home_id").a.rank(ascending=False)
    ranked = dict(con.execute(f"SELECT team_id, count(*) FROM results WHERE ap_rank IS NOT NULL AND season BETWEEN {D.S - 10} AND {D.S - 1} GROUP BY 1").fetchall()); now = D.T[D.T.season == D.S].set_index("team_id").net.rank(ascending=False)
    fans = {t: max(0, 1 - (crowd.get(t, 999) - 1) / 120) for t in now.index}
    return {int(t): round(float(6 * min(1, .65 * fans[t] + .65 * min(1, ranked.get(t, 0) / 5)) + 4 * max(0, 1 - max(0, now[t] - 10) / 90)), 1) for t in now.index}
def buzz(i, D):
    """How much people will care about this one: its team, or a bigger team in the title. Stats about the whole sport land in the middle."""
    if not D: return 5
    who = {t: k for k, t in D.T[D.T.season == D.S].set_index("team_id").team.items()}; found, title = [], i["title"]
    for t in sorted(who, key=len, reverse=True):  # Texas Tech before Texas
        if re.search(rf"(?<!\w){re.escape(t)}(?!\w)", title): found.append(D.buzz.get(who[t], 0)); title = title.replace(t, " ")
    s = i["subject"]
    if s.isdigit():
        s = int(s); team = s if s in D.buzz else next(iter(D.P[(D.P.season == D.S) & (D.P.player_id == s)].team_id), None); found.append(D.buzz.get(team, 0))
    return max(found) if found else 5


def look_into(D, areas):
    """Run the finders for these areas. The ready-made trends belong to "big trends"."""
    found, broken = [], []
    for area in areas:
        for f in AREAS[area] if D else []:  # one broken finder shouldn't cost us the day
            try: found += [{**editor.support(i, D), "area": area} for i in f(D)]
            except Exception as e: broken.append(f"{f.__name__}: {e!r}")
        if area == "big trends": found += [{**json.loads(p.read_text()), "area": area} for p in sorted(LIB.glob("*.json"))]
    if broken: print("Skipped:", *broken, sep="\n  ")
    for i in found:
        if D and not D.live and not i["id"].startswith("library:"):  # the title has to say which season
            i["title"] = f"In {yr(D.S)}, " + (i["title"][0].lower() + i["title"][1:] if i["title"].startswith(("The ", "Nobody ")) else i["title"])
    return found


def second(i):
    """The other graphs, for the days when one isn't enough to get the point across. A problem here never costs us the stat."""
    try: return [m for m in (i["more"]() if callable(i.get("more")) else i.get("more", [])) if labeled(m["chart"])][:1]
    except Exception as e: print("Left out the second graph:", repr(e)); return []
def by_hand(i):
    """Wording written by hand for a picked stat, in trends/picks.json: a "title", a "title2" for the second graph, a "hook" to open the tweet,
    and "lines" to swap in for the bot's, by number (0 is the main one). Everything else keeps updating with the newest games."""
    p = picked()
    if same(i["id"]) != same(p.get("id", "")): return i
    i["title"] = p.get("title", i["title"]); said = i["text"].split("\n")
    for n, line in p.get("lines", {}).items(): said[int(n):int(n) + 1] = [line]
    i["text"] = "\n".join(said)
    if p.get("title2") and i.get("more"): i["more"][0]["title"] = p["title2"]
    if p.get("hook"): i["tweet"] = "\n\n".join([p["hook"], *(i.get("tweet") or i["text"].split("\n")[0]).split("\n\n")[1 if i.get("tweet") else 0:]])
    return i
same = lambda key: re.sub(r"(:(?:\d{4}|short)):\d\d(?=:|$)", r"\1", key)  # some ids have the month in them; a pick made on the 31st still counts on the 1st
def research(I, score, notes, names, season, days):
    """Add what looks good to tomorrow's batch. At night, pick a favorite and keep the rest for the next one."""
    fresh = {i["id"]: i for i in I}; before = {n["id"]: n for n in notes["liked"]}; areas = {i["area"] for i in I}
    shown = {d["id"] for d in days if (TODAY - dt.date.fromisoformat(d["date"])).days < 300}
    good = [i for a in areas for n, i in enumerate(sorted((i for i in I if i["area"] == a and i["id"] not in shown), key=lambda i: -i["cool"] - taste.points(i))[:8]) if n < 2 or i["cool"] + taste.points(i) >= 72]  # up to 8 it really likes, and always a couple of backups
    # Ones it already liked stay only while they're still true, with today's numbers. Areas it isn't looking at now are left alone.
    keep = {k: n for k, n in before.items() if k not in shown and (n["area"] not in areas or k in fresh)} | {i["id"]: before.get(i["id"], {}) for i in good}
    liked = [dict(id=k, area=fresh[k]["area"], title=fresh[k]["title"], cool=fresh[k]["cool"], taste=round(taste.points(fresh[k]), 1), since=n.get("since", str(NOW.date()))) if k in fresh else n for k, n in keep.items()]
    if not NIGHT: notes.update(looked=[*notes["looked"], *[a for a in AREAS if a in areas]], liked=sorted(liked, key=lambda n: -n["cool"] - n.get("taste", 0))); print(f"Looked into {', '.join(sorted(areas))}. Batch for {TODAY}: {len(liked)}")
    else:
        order = sorted((fresh[n["id"]] for n in liked), key=lambda i: -score(i)); hand = picked().get("id")
        rough = {}
        for i in order[:]:  # the favorite has to pass every check now, not in the morning
            if len(rough) >= 15: break
            try: ok = not old_names({**i, "more": second(i), "tables": i["tables"]() if callable(i["tables"]) else i["tables"], "math": i["math"]() if callable(i.get("math")) else i.get("math", [])}, season, names)
            except Exception as e: ok = False; print("Left out:", i["title"], repr(e))
            if ok and not (wrong := editor.review({**i, "more": second(i)})): break
            order.remove(i)
            if ok: rough[i["id"]] = (len(wrong), i); print("Not good enough:", i["title"], "|", "; ".join(wrong[:3]))
        order += [i for _, i in sorted(rough.values(), key=lambda x: x[0])]  # these go only if nothing cleaner is left
        order.sort(key=lambda i: same(i["id"]) != same(hand or "")); ids = [i["id"] for i in order]
        if hand and same(hand) not in map(same, ids): ids.insert(0, hand)
        notes.update(next=dict(date=str(TODAY), ids=ids[:10]), looked=[], liked=sorted((n for n in liked if n["id"] in ids[1:]), key=lambda n: ids.index(n["id"]))[:20])
        print(f"For {TODAY}: {fresh[ids[0]]['title'] if ids and ids[0] in fresh else ids[:1]}. {len(notes['liked'])} more go into the next batch.")
    NOTES.write_text(json.dumps(notes, ensure_ascii=False, indent=1))


def main():
    season = con.execute(f"SELECT max(season) FROM team_games WHERE game_date <= DATE '{TODAY}'").fetchone()[0]
    until = picked().get("through") or TODAY  # a pick can stop at a certain night, so what goes out is what was approved
    last, n = con.execute(f"SELECT max(game_date), count(*) / count(DISTINCT team_id) FROM team_games WHERE season = {season} AND game_date <= DATE '{until}'").fetchone()
    live = n >= 6 and (TODAY - last).days <= 14 and last.month != 4
    if live: D = Data(season, last)
    elif last.month == 4 or (TODAY - last).days > 14: D = Data(season)  # offseason: the season that just ended
    else: D = None  # the first couple of weeks: too early to say much about this season, so big trends only
    if D: D.buzz = interest(D)
    notes = json.loads(NOTES.read_text()) if NOTES.exists() else dict(next={}, looked=[], liked=[])
    left = [a for a in AREAS if a not in notes["looked"]]  # GitHub sometimes skips a run, so each round takes the next area nobody has looked at
    if RESEARCH and not NIGHT and not left: print("Looked into everything already. Next stop is the 9 PM pick."); return
    names = {n for q in ("SELECT DISTINCT team FROM teams", "SELECT DISTINCT player FROM player_games WHERE player LIKE '% %'") for n, in con.execute(q).fetchall()} - {c for c, in con.execute("SELECT DISTINCT conference FROM teams").fetchall()}
    I = [i for i in look_into(D, left[:1] if RESEARCH and not NIGHT and D else AREAS) if labeled(i["chart"]) and not old_names({**i, "tables": [], "math": []}, season, names)]
    index = json.loads((DAYS / "index.json").read_text()) if (DAYS / "index.json").exists() else []
    old = [d for d in index if d["date"] < str(TODAY)]
    look = lambda i: i.get("look") or i["chart"]["type"]
    def score(i):
        s = i["cool"] + taste.points(i) + buzz(i, D) + (zlib.crc32(f"{TODAY}{i['id']}".encode()) % 100) / 40  # tiny shuffle to break ties
        for d in old:
            ago = (TODAY - dt.date.fromisoformat(d["date"])).days
            if same(d["id"]) == same(i["id"]) and ago < 300: s -= 1000 if ago < 90 else 300  # a repeat only if there's nothing else, and never within 90 days
            if d["kind"] == i["kind"]: s -= {1: 40, 2: 28, 3: 18, 4: 10, 5: 5}.get(ago, 0)
            if d["subject"] == i["subject"] and ago <= 21: s -= 25 if ago <= 7 else 12
            if live and d["kind"] in BIG_PICTURE and i["kind"] in BIG_PICTURE and ago < 7: s -= 200  # mostly this season
            if d.get("look") == look(i): s -= {1: 16, 2: 9, 3: 4}.get(ago, 0)  # every day should look different
        if live and i["kind"] not in {d["kind"] for d in old if (TODAY - dt.date.fromisoformat(d["date"])).days <= 45}: s += 6  # something nobody has seen from us yet
        return s
    if RESEARCH: return research(I, score, notes, names, season, old)
    # A trend picked by hand goes first, then last night's favorite and its runners-up, all with fresh numbers.
    # If none of them are true anymore, or there was no pick, the best one this morning goes.
    line = [picked().get("id", ""), *(notes["next"]["ids"] if notes["next"].get("date") == str(TODAY) else [])]; line = [same(k) for k in line if k]
    I = sorted(((score(i), i) for i in I), key=lambda x: (line.index(same(x[1]["id"])) if same(x[1]["id"]) in line else len(line), -x[0]))
    if "--list" in sys.argv:
        for s, i in I[:45]: print(f"{s:6.1f}  {i['kind']:<14} {i['title']}\n{'':24}{i['text']}\n{'':24}{taste.why(i)}\n{'':24}id: {i['id']}")
        print(len(I), "ideas"); return
    today = DAYS / f"{TODAY}.json"
    if today.exists() and "--redo" not in sys.argv: print("Today already has a trend."); return
    # Changing the site at night also runs this, and that must not put tomorrow's stat out early
    if "--date" not in sys.argv and (NOW.hour, NOW.minute) < (9, 55): print("Too early. Today’s stat comes out around 10."); return
    rough = []; hand = same(picked().get("id", ""))
    for s, i in I + [(0, None)]:  # the best one that passes the last check, now that its tables and math are filled in
        if i is None or len(rough) >= 15:  # nothing was clean, so take whatever had the least wrong with it
            if not rough: sys.exit("Nothing new to show today.")
            _, i, wrong = min(rough, key=lambda x: x[0]); break
        if s < -500: continue
        i["tables"] = i["tables"]() if callable(i["tables"]) else i["tables"]
        try: i["math"], wrong = i["math"]() if callable(i.get("math")) else i.get("math", []), None
        except Exception as e: i["math"], wrong = [], e  # still publish the trend, just without the math
        i["more"] = [] if picked().get("graphs") == 1 and same(i["id"]) == line[0] else second(i)
        i = by_hand(i)
        bad = old_names(i, season, names)
        if bad: print("Skipped, it names someone from a past season:", i["title"], "|", bad); continue
        notes_ = editor.review(i)  # one picked by hand goes out either way
        if not notes_ or same(i["id"]) == hand: break
        print("Not good enough:", i["title"], "|", "; ".join(notes_[:3])); rough.append((len(notes_), i, wrong))
    i.pop("area"); i["date"], i["through"] = str(TODAY), str(last); today.write_text(json.dumps(i, ensure_ascii=False, separators=(",", ":")))
    for end in ("", "-graph", "-graph2", "-both", "-mail", "-mail2"): (DAYS / f"{TODAY}{end}.png").unlink(missing_ok=True)  # the pictures get redrawn
    index = old + [dict(date=str(TODAY), id=i["id"], kind=i["kind"], subject=i["subject"], title=i["title"], look=look(i))]
    (DAYS / "index.json").write_text(json.dumps(index, ensure_ascii=False, indent=0)); print("Today’s trend:", i["title"])
    if wrong: sys.exit(f"Published, but the math section was left out: {wrong!r}")  # GitHub emails about this


if __name__ == "__main__":
    main()
