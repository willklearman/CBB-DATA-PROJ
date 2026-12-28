"""Three questions coaches argue about, answered with every play we have. Adds them to trends/library/.

Run on a computer with the full database, about once a year: python trends/coach_questions.py
"""
import json
import sys
from pathlib import Path
import duckdb
import numpy as np
import pandas as pd

ROOT = Path(__file__).parent.parent; sys.path.insert(0, str(ROOT))
from mathsteps import calc, step
LIB = ROOT / "trends" / "library"; con = duckdb.connect(str(ROOT / "cbb.duckdb"), read_only=True); con.execute("SET memory_limit = '4GB'")
yr = lambda s: f"{s - 1}-{s % 100:02d}"; PLAYS = "The 2026-27 season is still going, so only its games so far are in here."
def tab(title, cols, rows, note="", hi=()): return dict(title=title, cols=cols, rows=rows, note=note, hi=list(hi))
def save(key, cool, title, text, chart, how, tables, math, note="", look=None, proof=None):
    out = dict(id=f"library:{key}", kind="coaching", subject=key, cool=cool, title=title, text=text, chart=chart, note=note, how=how, tables=tables, math=math)
    if proof: out["proof"] = proof
    old = LIB / f"{key}.json"
    if old.exists() and "--new-words" not in sys.argv:  # reworded by hand, so keep the words and show the fresh numbers
        out["text"] = json.loads(old.read_text())["text"]; print(f"{key}: kept the hand-written words. Check them against: {text}")
    (LIB / f"{key}.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":"))); print(f"{key}: {title}\n   {text}")


def two_for_one():
    q = con.sql("""WITH p AS (SELECT season, game_id, play_no, team_id t, home_id h, home_score - away_score m, lag(home_score - away_score) OVER w pm, secs_left - 1200 s, seconds_into_possession sip, is_field_goal fg FROM plays WHERE period = 1 AND season >= 2015 AND home_score IS NOT NULL WINDOW w AS (PARTITION BY game_id ORDER BY play_no)),
        e AS (SELECT game_id, arg_max(m, play_no) hm FROM p GROUP BY 1) SELECT season, game_id, play_no, s::DOUBLE s, (s + sip)::DOUBLE start, ((CASE WHEN t = h THEN 1 ELSE -1 END) * (hm - pm))::DOUBLE chg FROM p JOIN e USING (game_id) WHERE fg AND t IS NOT NULL AND pm IS NOT NULL AND s BETWEEN 0 AND 60 AND sip BETWEEN 0 AND 30""").df()
    q = q[q.start.between(42, 52)].sort_values("play_no").drop_duplicates("game_id"); q["early"] = q.s >= 33; a, b = q[q.early], q[~q.early]; gap = a.chg.mean() - b.chg.mean(); se = (a.chg.var() / len(a) + b.chg.var() / len(b)) ** .5
    w = [(int(lo), q[(q.s >= lo) & (q.s < lo + 4)]) for lo in range(16, 48, 4)]; Y = q.groupby(["season", "early"]).chg.agg(["mean", "size"]).unstack(); d = Y["mean"][True] - Y["mean"][False]; won = int((d > 0).sum()); print("2-for-1", gap, se, len(a), len(b), won, len(d))
    save("two_for_one", 84, f"The 2-for-1 works. It’s worth about {gap:.2f} points", f"You get the ball with 45 seconds left in the half. Shoot early and you get it back, or run your offense? We found {len(q):,} of those spots. Teams that shot with 33 or more seconds left outscored the opponent by {a.chg.mean():.2f} points the rest of the half. Teams that waited: {b.chg.mean():.2f}. It’s a small edge, but it has shown up in {'every season' if won == len(d) else f'{won} of {len(d)} seasons'} since 2015.",
         dict(type="lines", x=dict(label="Seconds left in the half when the shot goes up", lo=17, hi=47), y=dict(label="Points better than the opponent by halftime", lo=.3, hi=1.1, plus=True), series=[dict(name="All teams", color=1, pts=[[lo + 2, round(g.chg.mean(), 2), f"{len(g):,} times"] for lo, g in w])]),
         ["We used play-by-play since 2015 to find first-half possessions that started with 42 to 52 seconds left.", "We noted when the first shot went up, then checked how the score changed from there to halftime.", "“Early” means 33 or more seconds left, so the other team can’t run out the whole clock and you get the ball back.", "Possessions with a turnover or only free throws before any shot aren’t counted. Teams choose when to shoot, so part of the gap could be early shots just being good looks.", PLAYS],
         [tab("Shooting early against waiting, by season", ["Season", "Early shots", "Waited", "Points gained, early", "Points gained, waited", "Edge from going early"], [[yr(int(s)), int(Y["size"][True][s]), int(Y["size"][False][s]), f"{Y['mean'][True][s]:.2f}", f"{Y['mean'][False][s]:.2f}", f"{d[s]:.2f}"] for s in Y.index[::-1]])],
         [step(f"Add up every point gained on the {len(a):,} early shots, then divide.", calc("{} points ÷ {}", float(a.chg.sum()), len(a), d=2, label="Shot early")), step("Same for the teams that waited.", calc("{} points ÷ {}", float(b.chg.sum()), len(b), d=2, label="Waited")), step("The difference is the 2-for-1.", calc("{} ÷ {} − {} ÷ {}", float(a.chg.sum()), len(a), float(b.chg.sum()), len(b), d=2, plus=True, label="Edge"), end=True)],
         proof=dict(title="Does it work every year?", text=f"Going early came out ahead in {won} of {len(d)} seasons. The whole edge is {gap:.2f} points, give or take {1.96 * se:.2f}.", chart=dict(type="bars", rows=[dict(label=yr(int(s)), v=round(float(d[s]), 2), hi=int(d[s] > 0)) for s in d.index], mid=0, d=2, plus=True, xlabel="Points gained by going early, each season")))


def timeouts():
    p = con.sql("""SELECT game_id, home_id h, away_id a, (home_score - away_score)::DOUBLE m, secs_left::DOUBLE sl, coalesce(type, '') ty, team_id::DOUBLE t FROM plays WHERE season BETWEEN 2015 AND 2027 AND secs_left IS NOT NULL AND home_score IS NOT NULL AND away_score IS NOT NULL AND (scoring_play OR type ILIKE '%timeout%') ORDER BY game_id, play_no""").df()
    G, M, SL, TY, TT, H, A = (p[k].values for k in ("game_id", "m", "sl", "ty", "t", "h", "a")); cut = np.flatnonzero(np.r_[True, G[1:] != G[:-1], True]); out = []
    for i, j in zip(cut[:-1], cut[1:]):
        run = 0; n = j - i; d = M[i:j]; s = SL[i:j]
        for k in range(n):
            x = d[k] - (d[k - 1] if k else 0)
            if not x: continue
            run = run + x if run * x >= 0 else x
            if abs(run) >= 8 and s[k] > 360:
                g = np.sign(run); lose = A[i] if g > 0 else H[i]; what = "none"; m = k + 1
                while m < n and s[m] >= s[k] - 3 and d[m] == d[k]:
                    if "timeout" in TY[i + m].lower(): what = "tv" if "tv" in TY[i + m].lower() else "own" if TT[i + m] == lose else "other"; break
                    m += 1
                e = k
                while e + 1 < n and s[e + 1] >= s[k] - 180: e += 1
                out.append((what, -g * (d[e] - d[k]), -g * d[k])); run = 0
    R = pd.DataFrame(out, columns=["what", "next3", "lead"]); names = ["Down 21 or more", "Down 16 to 20", "Down 11 to 15", "Down 6 to 10", "Down 1 to 5", "Tied or ahead"]; R["spot"] = pd.cut(R["lead"], [-90, -21, -16, -11, -6, -1, 90], labels=names)
    own, no = R[R.what == "own"], R[R.what == "none"]; w = own.spot.value_counts().reindex(names); mo, mn = own.groupby("spot", observed=True).next3.mean().reindex(names), no.groupby("spot", observed=True).next3.mean().reindex(names); gap = float(((mo - mn) * w).sum() / w.sum()); se = float(own.next3.sem()); cn = no.spot.value_counts().reindex(names); print("timeouts", gap, se, len(own), len(no))
    assert abs(gap) < 2.5 * se, gap
    save("timeouts", 85, "Calling timeout to stop a run barely does anything", f"The other team goes on an 8-0 run. Should you call timeout? We found {len(own):,} times a coach called one right away and {len(no):,} times the coach let it go. In the same spots, the team that called timeout did just {gap:.2f} points better over the next three minutes. That’s too small to tell apart from zero. Most runs end on their own.",
         dict(type="pairs", names=["Called timeout", "Played on"], rows=[dict(label=k, a=round(float(mo[k]), 2), b=round(float(mn[k]), 2), ta=f"{mo[k]:+.2f}".replace("-", "−"), tb=f"{mn[k]:+.2f}".replace("-", "−")) for k in names], lo=round(min(mo.min(), mn.min()) - .3, 1), hi=round(max(mo.max(), mn.max()) + .3, 1), xlabel="Points better or worse than the opponent over the next 3 minutes"),
         ["We used play-by-play since 2015 to find every run of 8 or more straight points, with at least 6 minutes left in the game.", "Then we checked if the team getting run on called timeout within 3 seconds of the last basket. TV timeouts are left out.", "We compared teams in the same spot on the scoreboard, because a team down 20 usually isn’t as good as a team that’s ahead.", "Then we counted how much each team won or lost the next three minutes by.", "This only checks the score. A timeout can still rest players or set up a play.", PLAYS],
         [tab("The next three minutes after an 8-0 run", ["Score after the run", "Called timeout", "Played on", "Next 3 minutes, played on", "Next 3 minutes, called timeout"], [[k, int(w[k]), int(cn[k]), f"{mn[k]:+.2f}", f"{mo[k]:+.2f}"] for k in names])],
         [step("Start with one spot on the scoreboard: down 6 to 10 after the run.", calc("{} points ÷ {} timeouts", float(own[own.spot == names[3]].next3.sum()), int(w[names[3]]), d=2, plus=True, label="Called timeout"), calc("{} points ÷ {} runs", float(no[no.spot == names[3]].next3.sum()), int(cn[names[3]]), d=2, plus=True, label="Played on")),
          step("Take the difference in every spot, and count each one by how many timeouts were called there.", calc("(" + " + ".join(["{} × {}"] * 6) + ") ÷ {}", *[v for k in names for v in (float(mo[k] - mn[k]), int(w[k]))], int(w.sum()), d=2, places=3, to=gap, plus=True, label="Timeout effect"), end=True)], "Farther right is better.",
         proof=dict(title="How sure are we?", text=f"The timeout effect is {gap:.2f} points, give or take {1.96 * se:.2f}. Zero is inside that range, so we can’t say a timeout helps at all. Even at the very top of the range, it’s worth less than a fifth of a point.", chart=dict(type="bars", rows=[dict(label="Lowest it could be", v=round(gap - 1.96 * se, 2), hi=0), dict(label="Our best guess", v=round(gap, 2), hi=1), dict(label="Highest it could be", v=round(gap + 1.96 * se, 2), hi=0)], mid=0, d=2, plus=True, xlabel="Points gained by calling timeout"))) if gap + 1.96 * se < .2 else sys.exit("rewrite the timeout text")


def second_half():
    h = con.sql("""WITH e AS (SELECT season, game_id, any_value(home_id) h, any_value(away_id) a, arg_max(home_score - away_score, play_no) FILTER (period = 1) m1, arg_max(home_score - away_score, play_no) FILTER (period <= 2) m2, max(period) p FROM plays WHERE season BETWEEN 2014 AND 2026 GROUP BY 1, 2) SELECT e.season, game_date, h, a, m1::DOUBLE m1, (m2 - m1)::DOUBLE s FROM e JOIN games g USING (game_id) WHERE g.d1_game AND m1 IS NOT NULL AND m2 IS NOT NULL AND p >= 2""").df()
    L = pd.concat([h.assign(t=h.h, x=h.m1, y=h.s), h.assign(t=h.a, x=-h.m1, y=-h.s)]).sort_values("game_date"); L["half"] = L.groupby(["season", "t"]).cumcount() % 2; L["d"] = L.y - L.x
    P = L.groupby(["season", "t", "half"]).agg(d=("d", "mean"), n=("d", "size"), tot=("d", "sum")).unstack(); P = P[(P.n[0] >= 10) & (P.n[1] >= 10)]; a, b = P.d[0], P.d[1]; r = a.corr(b)
    M = L.assign(m=L.x + L.y).groupby(["season", "t", "half"]).m.mean().unstack().loc[P.index]; r2 = M[0].corr(M[1]); hot = P[a >= a.quantile(.9)]; print("halves", r, r2, len(P), hot.d.mean().tolist()); assert r < .1
    top = P.sort_values(("d", 0), ascending=False); f = top.iloc[0]; f0, f1 = float(f[("d", 0)]), float(f[("d", 1)]); lim = 13; show = P.sample(1500, random_state=1).index; five = pd.qcut(a, 5, labels=False)
    save("second_half_teams", 83, "There’s no such thing as a second-half team", f"You hear a lot about coaches who make the right halftime adjustments. We split {len(P):,} team seasons into odd and even games and asked: if a team played better after halftime in one set, did it do it again in the other? The link is {r:.2f}, where 0 is pure luck and 1 is a perfect match. Being good carries over ({r2:.2f}). Being a second-half team doesn’t.",
         dict(type="dots", x=dict(label="Points better after halftime, in odd-numbered games", lo=-lim, hi=lim, plus=True), y=dict(label="Points better after halftime, in even-numbered games", lo=-lim, hi=lim, plus=True), points=[[round(float(x), 1), round(float(y), 1), f"{x:+.1f} in odd games, {y:+.1f} in even games", 0, 0] for i, x, y in zip(P.index, a, b) if i in show and abs(x) < lim and abs(y) < lim], linename="The real pattern: almost flat", cross=[0, 0], trend=[round(float(np.polyfit(a, b, 1)[0]), 4), round(float(np.polyfit(a, b, 1)[1]), 3)]),
         ["For every game since 2014 with play-by-play, we took each team’s margin in the second half minus its margin in the first half.", "Then we split each team’s season in two: games 1, 3, 5 and so on, and games 2, 4, 6 and so on. If second-half teams are real, the same teams should be good in both sets.", "Overtime isn’t counted. Teams need at least 10 games in each set.", "This doesn’t mean adjustments don’t matter. It means no team is reliably better at them than its opponents."],
         [tab("Teams sorted by how much better they were after halftime in odd games", ["Group", "Teams", "Even games", "Odd games"], [[n, int((five == g).sum()), f"{b[five == g].mean():+.1f}", f"{a[five == g].mean():+.1f}"] for g, n in ((4, "Best fifth"), (3, "Second"), (2, "Middle"), (1, "Fourth"), (0, "Worst fifth"))], "Points better after halftime than before it, per game.")],
         [step(f"Take the best one of all. In odd games, add up how many points better it was after halftime.", calc("{} points ÷ {} games", float(f[("tot", 0)]), int(f[("n", 0)]), plus=True, label="Odd games")), step("Now the even games from the same season.", calc("{} points ÷ {} games", float(f[("tot", 1)]), int(f[("n", 1)]), plus=True, label="Even games")),
          step(f"One team could be a fluke, so look at the top 10% in odd games, all {len(hot)} of them together.", calc("{} points ÷ {} teams", float(hot[("d", 0)].sum()), len(hot), plus=True, label="Odd games"), calc("{} points ÷ {} teams", float(hot[("d", 1)].sum()), len(hot), plus=True, label="Even games"), end=True)], "Each dot is one team in one season (1,500 picked at random). If second-half teams were real, the dots would climb from lower left to upper right.",
         proof=dict(title="What does carry over?", text="Same teams, same split. How much a team wins by is very repeatable. How much it improves after halftime isn’t.", chart=dict(type="bars", rows=[dict(label="Winning margin", v=round(float(r2), 2), hi=0), dict(label="Improving after halftime", v=round(float(r), 2), hi=1)], lo=0, hi=1, d=2, xlabel="Link between odd and even games (1 is perfect)")))


for f in (two_for_one, timeouts, second_half):
    if len(sys.argv) < 2 or f.__name__ == sys.argv[1]: f()
