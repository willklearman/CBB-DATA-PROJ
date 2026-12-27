"""Build the ready-made trends in trends/library/.

The big scan (04_find_trends.py) says which patterns are real. The best ones are written up here by
hand, with the numbers filled in from the data. Needs play-by-play for all seasons, so run it on a
computer after a full `python 01_download.py`, about once a year. The daily robot only reads the results.
"""
import importlib
import json
import sys
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).parent.parent; sys.path[:0] = [str(ROOT), str(ROOT / "analysis")]
scan = importlib.import_module("04_find_trends"); con = scan.con; LIB = ROOT / "trends" / "library"; LAST = scan.LAST
SEASONS = dict(label="Season", season=True); yr = lambda s: f"{s - 1}-{s % 100:02d}"
def axis(label, vals, unit="", pad=.12): lo, hi = min(vals), max(vals); d = (hi - lo) * pad; return dict(label=label, lo=round(lo - d, 2), hi=round(hi + d, 2), unit=unit)
def save(key, cool, title, text, chart, note=""):
    (LIB / f"{key}.json").write_text(json.dumps(dict(id=f"library:{key}", kind="big picture", subject=key, cool=cool, title=title, text=text, chart=chart, links=[], note=note), ensure_ascii=False, separators=(",", ":"))); print(f"{key}: {title}\n   {text}")
def line(name, s, color=1): return dict(name=name, color=color, pts=[[int(k), round(float(v), 1)] for k, v in s.items()])
def halves(x, y, control, season):  # the link has to hold in both halves of the data
    r = scan.link(x, y, control, season); assert np.sign(r["find"]) == np.sign(r["confirm"]) and max(r["p_find"], r["p_confirm"]) < .01, r; return r

scan.load(); T = scan.team_stats(); E, L = scan.team_stats("early"), scan.team_stats("NOT early"); P = scan.player_stats(); k = ["season", "team_id"]
fin = con.execute("SELECT season, team_id, ncaa_finish FROM results").df(); T = T.merge(fin, on=k, how="left"); D1 = T.groupby("season").mean(numeric_only=True)

# free throws predict threes
m = P.merge(P[["season", "player_id", "fg3"]].assign(season=P.season - 1), on=["season", "player_id"], suffixes=("", "_next")).dropna(subset=["ft", "fg3", "fg3_next"])
halves(m.ft.values, m.fg3_next.values, m.fg3.values, m.season.values); ser = []; txt = []
for name, q, c in (("Hot from three this year (38%+)", m[m.fg3 >= 38], 1), ("Cold from three this year (under 33%)", m[m.fg3 < 33], 2)):
    b = pd.cut(q.ft, [0, 65, 70, 75, 80, 85, 100]); a = q.groupby(b, observed=True).agg(x=("ft", "mean"), y=("fg3_next", "mean"), n=("ft", "size")); a = a[a.n >= 60]; txt.append(a.y); ser.append(dict(name=name, color=c, pts=[[round(r.x, 1), round(r.y, 1), f"{r.n:,} players"] for r in a.itertuples()]))
v = [p[1] for s in ser for p in s["pts"]]; xs = [p[0] for s in ser for p in s["pts"]]
save("ft_predicts_threes", 78, "Want to know who can really shoot? Check the free throw line", f"Take players who were cold from three this year. The ones who are bad at free throws hit {txt[1].iloc[0]:.0f}% of their threes next year. The ones who are great at free throws hit {txt[1].iloc[-1]:.0f}%. Same story for players who were hot. Threes are streaky, but free throws show the real shooting touch.",
     dict(type="lines", x=axis("Free throw % this year", xs, "%"), y=axis("Three-point % next year", v, "%"), series=ser), f"{len(m):,} player seasons with enough attempts in back-to-back years. True in the older half of the data and the newer half.")

# opponents' threes are luck
m = E[k + ["net", "ofg3", "sos"]].merge(L[k + ["net"]], on=k, suffixes=("", "_late")).dropna(); m = scan.center(m, ["net", "ofg3", "net_late", "sos"]); halves(m.ofg3.values, m.net_late.values, m[["net", "sos"]].values, m.season.values)
A = np.column_stack([np.ones(len(m)), m.net, m.sos]); m["extra"] = m.net_late - A @ np.linalg.lstsq(A, m.net_late, rcond=None)[0]; g = m.groupby(pd.qcut(m.ofg3, 5, labels=False)).extra.mean()
save("opponent_threes_luck", 73, "Bad three-point defense in December is mostly bad luck", f"Some teams get torched from three early in the season. It looks like bad defense, but it mostly goes away. Teams whose opponents shot the best from three through mid-January went on to be {g.iloc[-1]:.1f} points better than their rating said. Teams whose opponents were ice cold ended up {abs(g.iloc[0]):.1f} points worse.",
     dict(type="bars", rows=[dict(label=n, v=round(float(x), 2), hi=int(i in (0, 4))) for i, (n, x) in enumerate(zip(["Opponents ice cold from three", "Cool", "Average", "Warm", "Opponents on fire from three"], g))], mid=0, unit="", plus=True, d=1, xlabel="How much better or worse they were later (points per 100 possessions)"), "All D1 teams since 2006, compared with equally rated teams that played similar schedules.")

# March beliefs
g = scan.scan()[0]; g = scan.judge(g); g = g[g.myth].copy(); g["b"] = g.bonus.where(~g.x.isin(["tov"]), -g.bonus); g = g.sort_values("b", ascending=False)
save("march_myths", 80, "Eleven things people say win in March. None clearly do", "We took every NCAA tournament game since 2006 and asked: when two teams are rated the same, does having more of this help? For all eleven, the answer was too close to a coin flip to call. Even being hot going in. What wins in March is just being good.",
     dict(type="bars", rows=[dict(label=scan.BELIEFS[r.x][0].upper() + scan.BELIEFS[r.x][1:], v=round(50 + r.b, 1), hi=int(r.x == "form")) for r in g.itertuples()], mid=50, unit="%", d=0, lo=40, hi=60, xlabel="Chance of winning an even matchup with a typical edge in this"), "The margin of error is about 3 points either way, so all of these could be a true 50%."); assert len(g) == 11

# offensive rebounds came back
s = D1.orb; lo = int(s.idxmin())
save("orb_comeback", 71, "Offensive rebounding died, then came back", f"In {yr(2006)}, teams grabbed {s.iloc[0]:.0f}% of their own misses. Coaches kept sending more players back on defense instead, and by {yr(lo)} it was down to {s[lo]:.0f}%. Now it’s back up to {s.iloc[-1]:.0f}%. The coaches coming back around may be right: teams that crash the boards more from one year to the next usually get better, and their defense doesn’t suffer.",
     dict(type="lines", x=SEASONS, y=axis("Share of own misses rebounded", s, "%"), series=[line("D1 average", s)], callouts=[[2006, f"{s.iloc[0]:.0f}%"], [lo, f"{s[lo]:.0f}%"], [LAST, f"{s.iloc[-1]:.0f}%"]]))

# midrange
z = con.execute("""SELECT season, sum(k='mid')*100.0/count(*) mid, sum(k='rim')*100.0/count(*) rim, sum(k='three')*100.0/count(*) three, avg(CASE WHEN k='mid' THEN 2.0*made::INT END) pm, avg(CASE WHEN k='rim' THEN 2.0*made::INT END) pr, avg(CASE WHEN k='three' THEN 3.0*made::INT END) pt FROM (
  SELECT season, is_made_shot made, CASE WHEN type ILIKE '%three%' OR text ILIKE '%three point%' OR shot_value = 3 THEN 'three' WHEN type ILIKE '%layup%' OR type ILIKE '%dunk%' OR type ILIKE '%tip%' THEN 'rim' ELSE 'mid' END k
  FROM plays WHERE shooting_play AND NOT coalesce(is_free_throw, false) AND type NOT ILIKE '%free%') WHERE season <= """ + str(LAST) + " GROUP BY 1 ORDER BY 1").df().set_index("season")
save("midrange", 74, "The midrange shot is disappearing", f"A midrange shot was worth {z.pm[LAST]:.2f} points in {yr(LAST)}. A three was worth {z.pt[LAST]:.2f}, and a shot at the rim {z.pr[LAST]:.2f}. Teams did the math: midrange went from {z.mid.loc[2009]:.0f}% of shots in {yr(2009)} to {z.mid[LAST]:.0f}%.",
     dict(type="lines", x=SEASONS, y=axis("Share of all shots", list(z.mid) + list(z.rim) + list(z.three), "%"), series=[line("At the rim", z.rim, 0), line("Threes", z.three, 2), line("Midrange", z["mid"], 1)]), "From play-by-play. Rim means layups, dunks and tip-ins. Coverage was thinner in the early years.")

# champions: threes vs free throws, transfers
g = con.execute(f"SELECT t.season, any_value(t.team) team, avg(t.fg3a) a, avg(t.fta) b FROM team_games t JOIN games x USING (game_id) JOIN results r ON r.season = t.season AND r.team_id = t.team_id WHERE NOT x.ncaa_tourney AND r.ncaa_finish = 'Champion' GROUP BY 1 ORDER BY 1").df(); old = g[g.season <= 2015]; new = g[g.season > 2015]
save("champs_threes_fts", 72, "Champions used to take more free throws than threes. Then it flipped", f"From 2006 to 2015, {(old.b > old.a).sum()} of {len(old)} national champions took more free throws than threes. Since then, {(new.a > new.b).sum()} of {len(new)} took more threes. The whole sport went the same way, just a year later.",
     dict(type="pairs", names=["Three-point attempts per game", "Free throw attempts per game"], rows=[dict(label=f"{r.team} {yr(r.season)}", a=round(r.a, 1), b=round(r.b, 1), ta=f"{r.a:.0f}", tb=f"{r.b:.0f}") for r in g.itertuples()], lo=14, hi=30, xlabel="Attempts per game"), "Games before the NCAA tournament. The 2020 tournament was canceled.")
c = T[T.ncaa_finish == "Champion"].set_index("season"); W = scan.team_stats; tr = con.execute(f"""WITH p AS (SELECT y.season, y.team_id, y.player_id, sum(y.minutes) m FROM player_games y JOIN games x USING (game_id) WHERE y.season <= {LAST} AND NOT x.ncaa_tourney GROUP BY 1, 2, 3)
  SELECT season, team_id, 100 * sum(m * (EXISTS (SELECT 1 FROM p q WHERE q.player_id = p.player_id AND q.team_id <> p.team_id AND q.season < p.season))::INT) / sum(m) t FROM p GROUP BY 1, 2""").df(); tr = tr[tr.season >= 2010]; a = tr.groupby("season").t.mean(); ch = tr.merge(fin[fin.ncaa_finish == "Champion"], on=k).set_index("season").t.sort_index()
save("transfers", 70, "The transfer portal changed what a champion looks like", f"Duke won the {2010} title with no minutes from players who came from another D1 school. {'Michigan'} won in {LAST} with {ch[LAST]:.0f}% of its minutes from transfers. The average team went from {a.iloc[0]:.0f}% to {a.iloc[-1]:.0f}%.",
     dict(type="lines", x=SEASONS, y=dict(label="Share of minutes from transfers", lo=0, hi=80, unit="%"), series=[line("D1 average", a, 0), line("Champion", ch, 1)]), "Starts in 2009-10 because the data can’t see where players were before 2006.")

# levers
import levers_chart as lc
Lv, N = [lc.levers("half = 0"), lc.levers("half = 1")], [lc.net("half = 0"), lc.net("half = 1")]; cols = [r[0] for r in lc.ROWS]; parts = []
for h in (0, 1):
    q = lc.changes(Lv[h].merge(N[1 - h], on=k), cols + ["net"]); q["beat"] = (q.net - np.polyval(np.polyfit(q.net_p, q.net, 1), q.net_p)) > 0; parts.append(q)
q = pd.concat(parts, ignore_index=True); rows = []
for col, sign, lab in lc.ROWS:
    x = (q[col] - q[col + "_p"]) * sign; ok = x.notna(); lo, hi = np.quantile(x[ok], [.2, .8]); a, b = 100 * q.beat[ok & (x >= hi)].mean(), 100 * q.beat[ok & (x <= lo)].mean(); rows.append(dict(label=lab, a=round(a, 1), b=round(b, 1), ta=f"{a:.0f}%", tb=f"{b:.0f}%"))
rows.sort(key=lambda r: r["b"] - r["a"]); R = {r["label"]: r for r in rows}
save("levers", 79, "What teams change when they get better", f"We looked at teams that made a big change from one year to the next, then checked how often they beat expectations. Cutting turnovers came out on top ({R['Turn the ball over less']['ta']}). Shooting more threes did nothing ({R['Shoot more threes']['ta']}). A coin flip is 50%.",
     dict(type="pairs", names=["Made the change", "Went the opposite way"], rows=rows, lo=35, hi=65, unit="%", mid=50, xlabel="How often they beat expectations"), "D1 teams since 2007. Expectations are based on last year’s rating. A pattern, not proof: better players also cause fewer turnovers.")

# what sticks
C = {"blk": "Blocks", "orb": "Offensive rebounds", "ast": "Assists", "threes": "How many threes they take", "drb": "Defensive rebounds", "ft": "Free throw %", "stl": "Steals", "pts": "Points", "tov": "Turnovers", "pf": "Fouls", "fg2": "Two-point %", "fg3": "Three-point %"}
m = scan.center(P, list(C)); m = m.merge(m[["season", "player_id"] + list(C)].assign(season=m.season - 1), on=["season", "player_id"], suffixes=("", "_n")); r = {c: m[[c, c + "_n"]].dropna().corr().iloc[0, 1] for c in C}; r = dict(sorted(r.items(), key=lambda t: -t[1])); top, low = list(r)[0], list(r)[-1]
assert top == "threes" and low in ("fg3", "fg2"); save("what_sticks", 77, "How many threes a player takes barely changes. How many go in is a mystery", f"How well does a stat this year tell you the same stat next year? 100 would be perfect, and 0 would be random. How many threes a player takes scores {100 * r['threes']:.0f}. How many go in scores just {100 * r['fg3']:.0f}, so a player’s big shooting year is the easiest thing to get fooled by.",
     dict(type="bars", rows=[dict(label=C[c], v=round(100 * x), hi=int(c in (top, "fg3"))) for c, x in r.items()], mid=0, lo=0, hi=100, d=0, unit="", xlabel="How well this year predicts next year (0 to 100)"), "Players with 300+ minutes in back-to-back seasons. Counting stats are per 40 minutes.")

# bringing players back
m = T[k + ["net", "returning"]].merge(T[k + ["net"]].assign(season=T.season + 1), on=k, suffixes=("", "_p")).dropna(); m = scan.center(m, ["net", "net_p", "returning"]); halves(m.returning.values, m.net.values, m.net_p.values, m.season.values); m["extra"] = m.net - np.polyval(np.polyfit(m.net_p, m.net, 1), m.net_p); g = m.groupby(pd.qcut(m.returning, 5, labels=False)).extra.mean()
save("returning", 68, "Bringing your players back really does help", f"Teams that gave the most minutes to returning players finished {g.iloc[-1]:.1f} points per 100 possessions better than last year’s rating would predict. Teams that started over were {abs(g.iloc[0]):.1f} worse.",
     dict(type="bars", rows=[dict(label=n, v=round(float(x), 1), hi=int(i in (0, 4))) for i, (n, x) in reversed(list(enumerate(zip(["Starting over", "Mostly new", "Average", "Mostly back", "Almost everyone back"], g))))], mid=0, d=1, plus=True, unit="", xlabel="Better or worse than last year’s rating predicts (points per 100 possessions)"), "All D1 teams since 2007, sorted into five equal groups each measured against that season’s average.")

# home court
h = con.execute(f"SELECT g.season, avg(g.home_margin) m, 100*avg((g.home_margin > 0)::INT) w, count(*) n FROM games g JOIN team_games t ON t.game_id = g.game_id AND t.home_away = 'home' WHERE t.conference_game AND NOT coalesce(g.neutral_site, false) AND g.season BETWEEN 2008 AND {LAST} GROUP BY 1 ORDER BY 1").df().set_index("season"); lo = int(h.w.idxmin())
save("home_court", 69, "Home court isn’t what it used to be" if h.w.iloc[-4:].mean() < h.w.iloc[:4].mean() - .7 else "Home court is as strong as ever", f"In conference games, home teams won {h.w.iloc[:4].mean():.0f}% of the time in the first four seasons here and {h.w.iloc[-4:].mean():.0f}% in the last four. The low was {h.w[lo]:.0f}% in {yr(lo)}" + (", when most gyms were empty because of COVID." if lo == 2021 else "."),
     dict(type="lines", x=SEASONS, y=axis("Conference games won by the home team", h.w, "%"), series=[line("Home win %", h.w)], callouts=[[lo, f"{h.w[lo]:.0f}%"], [int(h.w.idxmax()), f"{h.w.max():.0f}%"], [LAST, f"{h.w.iloc[-1]:.0f}%"]]), "Starts in 2007-08, the first season that marks neutral-site games.")

# how safe is a lead? (score with M minutes left in the second half)
q = con.execute(f"""WITH p AS (SELECT p.game_id, p.home_score - p.away_score d, CASE WHEN period = 1 THEN 1200 ELSE 60 * split_part(clock, ':', 1)::INT + split_part(clock, ':', 2)::INT END s, play_no FROM plays p WHERE period <= 2 AND season BETWEEN 2006 AND {LAST} AND clock SIMILAR TO '[0-9]+:[0-9]+'),
  m AS (SELECT unnest([20, 18, 16, 14, 12, 10, 8, 6, 5, 4, 3, 2, 1]) mins), a AS (SELECT mins, game_id, arg_max(d, play_no) d FROM p JOIN m ON p.s >= 60 * mins GROUP BY 1, 2)
  SELECT mins, abs(d) lead, count(*) n, 100 * avg((sign(d) = sign(g.home_margin))::INT) w FROM a JOIN games g USING (game_id) WHERE d <> 0 GROUP BY 1, 2""").df()
ser = []; val = {}
for lab, a, b, c in (("Up 15", 14, 16, 0), ("Up 10", 9, 11, 1), ("Up 5", 4, 6, 2), ("Up 2", 1, 3, 0)):
    x = q[q.lead.between(a, b)].groupby("mins").apply(lambda t: pd.Series(dict(w=np.average(t.w, weights=t.n), n=t.n.sum())), include_groups=False); val[lab] = x.w; ser.append(dict(name=lab, color=c, pts=[[-int(i), round(r.w, 1), f"{int(r.n):,} games"] for i, r in x.iterrows()][::-1]))
save("safe_lead", 82, "How safe is a lead?", f"Up 10 at halftime? You win {val['Up 10'][20]:.0f}% of the time. Up 10 with 5 minutes left, it’s {val['Up 10'][5]:.0f}%. A 5-point lead is only {val['Up 5'][20]:.0f}% at the half, and still just {val['Up 5'][5]:.0f}% with 5 minutes to go.",
     dict(type="lines", x=dict(label="Minutes left in the second half", lo=-20.5, hi=-.5, ticks=[-20, -15, -10, -5, -1], neg=True), y=dict(label="Chance the leading team wins", lo=50, hi=101, unit="%"), series=ser), f"From {int(q[q.mins == 10].n.sum()):,} games of play-by-play since 2006. Leads are within a point of the number shown.")
