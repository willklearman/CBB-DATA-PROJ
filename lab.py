"""The lab: newer, deeper stories for the trend of the day (05_trend_of_the_day.py runs these with its own finders).

What belongs here: numbers a coach or a front office would argue about, about this season's teams and players.
Past seasons are only for trends (averages, odds, how rare something is), never the name of an old team or player. Each story carries a `proof`: a test on past seasons showing how much to trust it.
A number that didn't hold up when we tested it doesn't get a story. Two popular ones failed: how a team does
with a player on or off the floor (link of 0.11 between halves of a season) and how much a team improves
after halftime (0.02). So nothing here ranks anyone by those.
"""
import re
import unicodedata
from pathlib import Path
import numpy as np
import pandas as pd
from mathsteps import calc, many, step

GRAY, STAR, OTHER = 0, 1, 2
PHOTOS = Path(__file__).parent / "site" / "faces"  # players' photos, by ESPN's number for them (.github/workflows/faces.yml)
MANY = 36  # how many teams get a logo


def use(**tools):
    """05_trend_of_the_day.py lends its database connection and helpers."""
    globals().update(tools)


def logos(D, X, x, y, stars, tip, n=MANY):
    """Points for a logo chart: logos all over the graph so every type of team is on it, everyone else as small dots, the subject biggest.
    The best teams tend to bunch up in one corner. So we cut the graph into a 4 by 4 grid and go around it, taking the best-known team
    left in each box that isn't on top of another logo, until there are enough."""
    spot = lambda s: (s - s.min()) / (s.max() - s.min() or 1)
    Q = pd.DataFrame(dict(id=X.team_id.astype(int).values, a=spot(X[x]).values, b=spot(X[y]).values, known=[D.buzz.get(int(k), 0) for k in X.team_id], net=X.net.values)).sort_values(["known", "net"], ascending=False)
    at = {r.id: (r.a, r.b) for r in Q.itertuples()}; boxes = {}
    for r in Q.itertuples():
        if r.id in FACES and r.id not in stars: boxes.setdefault((min(3, int(r.a * 4)), min(3, int(r.b * 4))), []).append(r.id)
    shown = [int(k) for k in stars]; clear = lambda k: all(((at[k][0] - at[o][0]) / .05) ** 2 + ((at[k][1] - at[o][1]) / .085) ** 2 > 1 for o in shown if o in at)
    while len(shown) < n and any(boxes.values()):
        for left in sorted(boxes.values(), key=lambda b: -max([D.buzz.get(k, 0) for k in b], default=0)):
            while left and len(shown) < n:
                k = left.pop(0)
                if clear(k): shown.append(k); break
    place = {k: i for i, k in enumerate(shown)}; out = []
    for r in sorted(X.itertuples(), key=lambda r: -place.get(int(r.team_id), 999)):  # first picks last, so they win when a small screen can't fit them all
        k = int(r.team_id); p = [round(getattr(r, x), 2), round(getattr(r, y), 2), tip(r), STAR if k in stars else GRAY, int(k in stars), r.team]
        out.append(p + [k] if k in place else p)
    return out
def ordinal_best(n): return "the most" if n == 1 else f"the {nth(n)}-most"
def holds(title, text, chart): return dict(title=title, text=text, chart=chart)
def corr_words(r): return "That’s a strong link" if r >= .65 else "That’s a real link, but far from perfect" if r >= .4 else "That’s a weak link"
def split_proof(title, q, lab1, lab2, what, unit=""):
    """Did teams that were good at this early stay good at it later? q has columns a (before) and b (after)."""
    r = q.a.corr(q.b); keep = np.polyfit(q.a, q.b, 1)
    pts = [[round(t.a, 2), round(t.b, 2), f"{t.a:.1f}{unit}, then {t.b:.1f}{unit}", GRAY, 0] for t in q.itertuples()]
    say = f"We took {len(q):,} teams from past seasons and compared {what} up to this date with the rest of their season. On a scale where 0 means random and 1 means perfect, the link is {r:.2f}. {corr_words(r)}. On average, about {100 * keep[0]:.0f}% of the difference between two teams early on was still there the rest of the season."
    return holds(title, say, dict(type="dots", x=axis(lab1, q.a, unit), y=axis(lab2, q.b, unit), points=pts, trend=[round(keep[0], 4), round(keep[1], 3)]))
def cut_sql(D, alias="x"): return f"{alias}.game_date <= DATE '{D.cut}' - to_years({D.S} - {alias}.season)"


# ---------- where shots come from ----------
KIND = "CASE WHEN s.type = 'LayUpShot' THEN 'layup' WHEN s.type = 'DunkShot' THEN 'dunk' WHEN s.type = 'TipShot' THEN 'tip' ELSE 'jumper' END"
ZONE = "CASE WHEN s.shot_value = 3 AND abs(s.y) >= 21 AND 47 - abs(s.x) <= 14 THEN 'Corner three' WHEN s.shot_value = 3 THEN 'Other three' WHEN s.shot_distance < 5 THEN 'At the rim' WHEN s.shot_distance < 10 THEN 'Short two' ELSE 'Long two' END"
def shot_tables(D):
    """What a normal D1 player would score on each team's shots, and what they really scored."""
    if hasattr(D, "shots"): return D.shots
    past = D.S - 1 if D.S > 2026 else D.S
    con.execute(f"CREATE OR REPLACE TEMP TABLE ep AS SELECT {KIND} k, least(floor(s.shot_distance / 2), 16) d, s.shot_value v, avg(s.made::INT) * s.shot_value e, count(*) n FROM shots s WHERE s.season = {past} GROUP BY 1, 2, 3")
    con.execute(f"CREATE OR REPLACE TEMP TABLE sq AS SELECT s.season, s.game_id, s.team_id, x.game_date, s.x, s.y, s.shot_distance, s.shot_value, s.made::INT * s.shot_value pts, e, {ZONE} zone, x.ncaa_tourney FROM shots s JOIN games x USING (game_id) JOIN ep ON ep.k = {KIND} AND ep.d = least(floor(s.shot_distance / 2), 16) AND ep.v = s.shot_value WHERE s.season IN ({past}, {D.S}) AND x.d1_game")
    q = con.execute(f"SELECT team_id, count(*) n, sum(e) exp, sum(pts) pts FROM sq x WHERE season = {D.S} AND NOT ncaa_tourney AND {cut_sql(D)} GROUP BY 1").df()
    q["quality"] = 100 * q.exp / q.n; q["actual"] = 100 * q.pts / q.n; q["making"] = q.actual - q.quality
    D.shots = D.T[D.T.season == D.S].merge(q, on="team_id"); return D.shots
def shot_split(D):
    """Last season's teams: shot quality (q) and shot making (m), up to this date (a) and after it (b)."""
    q = con.execute(f"""SELECT team_id, avg(e) FILTER ({cut_sql(D)}) * 100 qa, avg(pts) FILTER ({cut_sql(D)}) * 100 pa, avg(e) FILTER (NOT ({cut_sql(D)})) * 100 qb, avg(pts) FILTER (NOT ({cut_sql(D)})) * 100 pb, count(*) FILTER ({cut_sql(D)}) na, count(*) FILTER (NOT ({cut_sql(D)})) nb
        FROM sq x WHERE season = {D.S - 1} GROUP BY 1""").df(); q = q[(q.na > 300) & (q.nb > 300)].dropna(); q["ma"], q["mb"] = q.pa - q.qa, q.pb - q.qb; return q
def shot_proof(D, col, title, lab, what):
    if D.S < 2027: return None
    q = shot_split(D); k = "q" if col == "quality" else "m"
    return split_proof(title, q.assign(a=q[k + "a"], b=q[k + "b"]), f"{lab} (points per 100 shots), up to this date last season", f"{lab} (points per 100 shots), rest of the season", what)
SHOT_HOW = ["Every shot this season has a spot on the floor. For each spot and type of shot (jumper, layup, dunk or tip-in), we looked up how many points it was worth last season, across all of D1.", "Add those up for all of a team’s shots and you get what an average D1 team would score on them. Top 25 teams do better than that, so the dashed line is that number plus what the average top 25 team adds.", "Then we compare the line with what each team really scored.", "Fouls and free throws aren’t in here, and the data doesn’t say how closely a shot was guarded. A wide-open three and a contested one from the same spot count the same."]
def shot_quality(D):
    if not D.live or D.S < 2027 or D.games < 6: return
    A = shot_tables(D); A = A[A.n > 250]; good = A.sort_values("net", ascending=False).head(75); T25 = good.head(25); EX = round(float(T25.making.mean()), 1)  # how much more a top 25 team scores than an average D1 team on the same shots
    A["top"] = A.quality + EX; bar = lambda r: round(round(r.quality, 1) + EX, 1); tip = lambda r: f"{r.team}: the average top 25 team would score {bar(r):.1f} on 100 of its shots. It scores {r.actual:.1f}."
    rank = lambda c, me: int((A[c] > me[c]).sum()) + 1
    def tables(me): return [table("What every team scores, next to an average D1 team on the same shots", ["Rank", "Team", "Shots", "Average D1 team, per 100 shots", "Points it scored, per 100 shots", "Difference"], [[i + 1, r.team, int(r.n), r.quality, r.actual, r.making] for i, r in enumerate(A.sort_values("making", ascending=False).itertuples())], hi=[A.sort_values("making", ascending=False).team_id.tolist().index(me.team_id)]), zone_table(D, me)]
    def math(me):
        z = con.execute(f"SELECT zone, count(*), sum(e) FROM sq x WHERE season = {D.S} AND team_id = {me.team_id} AND NOT ncaa_tourney AND {cut_sql(D)} GROUP BY 1 ORDER BY 2 DESC").fetchall()
        return [step(f"{me.team} has taken {int(me.n):,} shots. Each one is worth whatever D1 averaged from that spot last season. Here’s what they add up to in each area.", *[calc("{} points ÷ {} shots", float(e), int(n), d=2, label=k, places=1) for k, n, e in z]),
                step(f"Add all the areas together. That’s what an average D1 team would score on 100 of {poss(me.team)} shots.", calc("{} points ÷ {} shots × 100", float(me.exp), int(me.n), to=me.quality, label="Average D1 team")), step(f"Top 25 teams make more of their shots than that. On average, they score {EX:.1f} more points on 100 shots than an average D1 team would on the same ones.", calc("{} + {}", round(me.quality, 1), EX, label="Average top 25 team")), step(f"Now what {me.team} really scored on those shots.", calc("{} points ÷ {} shots × 100", int(me.pts), int(me.n), to=me.actual, label=me.team)),
                step(f"So {me.team} is scoring {'more' if me.actual > bar(me) else 'less'} than the average top 25 team would.", calc("{} − {}", round(me.actual, 1), bar(me), plus=True, label="Difference"), end=True)]
    chart = lambda ids: dict(gap=next(f"{abs(round(r.actual, 1) - bar(r)):.1f}" for r in A.itertuples() if r.team_id == ids[0]), type="dots", x=axis("Points per 100 shots the average top 25 team would score on the same shots", A.top), y=axis("Points scored per 100 shots", A.actual), points=[p[:5] + [f"{p[5]}: {p[1]:.1f}"] + p[6:] if p[4] else p for p in logos(D, A, "top", "actual", ids, tip)], trend=[1, 0], linename="Average top 25 team", corners=["Shooting better than a top 25 team", "", "", "Shooting worse than a top 25 team"])
    same_shots = lambda me: f"The average top 25 team would score {bar(me):.1f} points on every 100 of {poss(me.team)} shots. {me.team} is scoring {me.actual:.1f}."
    near = con.execute(f"SELECT team_id, 100 * avg((pts > 0)::INT) FILTER (zone = 'At the rim') rim, 100 * avg((pts > 0)::INT) FILTER (zone LIKE '%three') three, 100 * avg((pts > 0)::INT) FILTER (zone IN ('Short two', 'Long two')) mid FROM sq x WHERE season = {D.S} AND NOT ncaa_tourney AND {cut_sql(D)} GROUP BY 1").df().set_index("team_id")
    def where(me, hot):
        """Which shots explain it most, the ones at the basket or the threes?"""
        peers = near.loc[[*{*T25.team_id, me.team_id}]]; spot = lambda c: int(((peers[c] > peers[c][me.team_id]) if hot else (peers[c] < peers[c][me.team_id])).sum()) + 1
        c = min(("rim", "three", "mid"), key=spot); k = spot(c); mine, usual = peers[c][me.team_id], T25.team_id.map(near[c]).mean(); inside = me.team_id in set(T25.team_id)
        if (mine > usual) != hot or (k > 8 and inside): return ""
        start = dict(rim="It starts at the basket", three="It starts with the threes", mid="The midrange is where it stands out")[c] if hot else dict(rim="Even the easy ones aren’t going in", three="Threes are the biggest problem", mid="The midrange is the biggest problem")[c]
        place = "" if not inside else f", {('the best' if hot else 'last') if k == 1 else nth(k) + ('-best' if hot else ' from last')} in the top 25"
        return f"{start}. {me.team} makes {mine:.1f}% of its {dict(rim='shots within 5 feet of the basket', three='threes', mid='midrange shots')[c]}{place}. The average top 25 team makes {usual:.1f}%."
    def worth(me): gap = round(abs(bar(me) - round(me.actual, 1)), 1); return gap, round(gap * round(me.n / me.g, 1) / 100, 1)
    def in_a_game(me): return f"And {me.team} is still winning by {me.margin:.1f} points a game. If it shot like the average top 25 team, that would be about {round(me.margin, 1) + worth(me)[1]:.1f}." if me.margin > 0 else ""
    me = good.sort_values("making", ascending=False).iloc[0]; r = rank("making", me); pf = shot_proof(D, "making", "Does hot shooting last?", "Shot making", "their shot making")
    yield idea("shot making", me.team_id, f"{D.S}:{D.cut:%m}:{me.team_id}", 88 - r, f"{me.team} is scoring on shots that shouldn’t go in" if me.quality < A.quality.mean() else f"{me.team} is making good shots look automatic", lines(same_shots(me), f"{me.team} makes more of its shots than {'anyone' if r == 1 else 'all but ' + num(r - 1, 'team')} in the country, once you count how hard they are. We get that from where each shot was taken and how often D1 players make it from there.", where(me, True), f"{me.team} takes about {me.n / me.g:.0f} shots a game, so that’s worth around {worth(me)[1]:.1f} extra points every night."), chart([me.team_id]), SHOT_HOW, lambda me=me: tables(me), math=lambda me=me: math(me), note="") | dict(look="logos", proof=pf, more=lambda: [what_lasts(D, "m")])
    me = good.sort_values("quality", ascending=False).iloc[0]; r = rank("quality", me); pf = shot_proof(D, "quality", "Is getting good shots a skill?", "Shot quality", "their shot quality")
    yield idea("shot quality", me.team_id, f"{D.S}:{D.cut:%m}:{me.team_id}", 87 - r, f"Almost nobody gets better shots than {me.team}" if r > 1 else f"{me.team} gets the best shots in America", lines(f"{'Nobody' if r == 1 else 'Almost nobody'} gets better shots than {me.team}. The average top 25 team would score {bar(me):.1f} points on every 100 of them. {me.team} is scoring {me.actual:.1f}.", f"Give that same team an average D1 team’s shots and it would score only {round(A.quality.mean() + EX, 1):.1f}.", where(me, me.actual > bar(me))), chart([me.team_id]), SHOT_HOW, lambda me=me: tables(me), math=lambda me=me: math(me), note="") | dict(look="logos", proof=pf, more=lambda: [what_lasts(D, "q")])
    cold = good[(good.making < -2) & (good.net.rank(ascending=False) <= 40)].sort_values("quality", ascending=False)
    if len(cold) and rank("quality", cold.iloc[0]) <= 40:
        me = cold.iloc[0]; r = rank("quality", me)
        def cold_math(): m = math(me); short, a_game = worth(me); return [*m[:-1], {**m[-1], "end": False}, step(f"{me.team} takes about {me.n / me.g:.1f} shots a game, so that’s worth this many points a game.", calc("{} × {} shots ÷ 100", short, round(me.n / me.g, 1), label="Points a game")), step("Add that to what it already wins by.", calc("{} + {}", round(me.margin, 1), a_game, label="Would win by"), end=True)]
        yield idea("shot making", me.team_id, f"{D.S}:{D.cut:%m}:cold:{me.team_id}", 87 - r * .15, f"{me.team} gets great shots. They just aren’t falling", lines(same_shots(me), (f"Of the top 25, {me.team} gets the {best(int((T25.quality > me.quality).sum()) + 1)} shots but is {nth(int((T25.actual > me.actual).sum()) + 1)} at scoring on them." if me.team_id in set(T25.team_id) else f"{me.team} gets the {best(r)} shots in the country but is {nth(rank('actual', me))} at scoring on them."), where(me, False), in_a_game(me)), chart([me.team_id]), SHOT_HOW, lambda me=me: tables(me), math=cold_math, note="") | dict(look="logos", more=lambda: [what_lasts(D, "m")])


def zone_table(D, me):
    q = con.execute(f"SELECT zone, count(*) FILTER (team_id = {me.team_id}) n, avg(pts) FILTER (team_id = {me.team_id}) p, count(*) an, avg(pts) ap FROM sq x WHERE season = {D.S} AND NOT ncaa_tourney AND {cut_sql(D)} GROUP BY 1 ORDER BY 2 DESC").fetchall(); n, an = sum(r[1] for r in q), sum(r[3] for r in q)
    return table(f"{poss(me.team)} shots by area", ["Area", "Shots", "Share of shots %", "D1 share %", "D1 points per 100 shots", "Points per 100 shots"], [[r[0], r[1], 100 * r[1] / n, 100 * r[3] / an, 100 * r[4], 100 * (r[2] or 0)] for r in q])
def shot_map(D):
    """The whole floor for one team: where it shoots, and how that compares with everyone else from the same spots.
    ESPN counts y down the screen from the other side, so it gets flipped. Without that, lefties like Zion Williamson finish on the right."""
    if not D.live or D.S < 2027 or D.games < 6: return
    A = shot_tables(D); m = con.execute(f"SELECT team_id, 100.0 * avg((zone IN ('Long two', 'Short two'))::INT) mid, 100.0 * avg((zone = 'At the rim')::INT) rim FROM sq x WHERE season = {D.S} AND NOT ncaa_tourney AND {cut_sql(D)} GROUP BY 1").df(); A = A.merge(m, on="team_id"); A = A[A.n > 250]; top = A.sort_values("net", ascending=False).head(40); avg = A.mid.mean()
    for low in (True, False, None):  # None is the team that lives at the rim
        c = "rim" if low is None else "mid"; up = bool(low); me = top.sort_values(c, ascending=up).iloc[0]; r = int((A[c] < me[c]).sum() if up else (A[c] > me[c]).sum()) + 1; avg = A[c].mean()
        q = con.execute(f"""SELECT 47 - abs(s.x) v, -s.y * sign(s.x) u, s.pts, s.e FROM sq s JOIN (SELECT 1) ON true WHERE s.season = {D.S} AND s.team_id = {me.team_id} AND NOT s.ncaa_tourney AND {cut_sql(D, 's')} AND s.shot_distance < 32""").df()
        R = 1.45; w = R * 3 ** .5; row = np.round(q.v / (1.5 * R)); col = np.round((q.u - (row % 2) * w / 2) / w); q["hx"], q["hy"] = (col * w + (row % 2) * w / 2).round(2), (row * 1.5 * R).round(2)
        near = lambda h, k: [((q.hx - h) ** 2 + (q.hy - k) ** 2) < 16][0]  # a small neighborhood, so one lucky make doesn't light up a spot
        H = [[h, k, len(g), round(100 * float((q.pts - q.e)[near(h, k)].mean()), 0)] for (h, k), g in q.groupby(["hx", "hy"])]
        worth = dict(con.execute(f"SELECT CASE WHEN zone = 'At the rim' THEN 'rim' WHEN zone LIKE '%three' THEN 'three' ELSE 'mid' END, avg(pts) FROM sq x WHERE season = {D.S} AND NOT ncaa_tourney AND {cut_sql(D)} GROUP BY 1").fetchall())
        pays = f"Across D1 this season, a shot from that close is worth {worth['rim']:.2f} points on average. A three is worth {worth['three']:.2f}, and a longer two is worth {worth['mid']:.2f}." if low is None else f"Most teams stay away from those because they don’t pay. Across D1 this season, one is worth {worth['mid']:.2f} points on average. A three is worth {worth['three']:.2f}, and a shot at the rim {worth['rim']:.2f}."
        where = f"{'Nobody' if r == 1 else 'Only ' + num(r - 1, 'team')} in the country {'takes' if r <= 2 else 'take'} {'fewer' if low else 'more'} of them."
        good_team = f"{'It’s working' if me.net > 0 else 'It isn’t working'}. Over 100 trips down the court, {me.team} would {'beat' if me.net > 0 else 'lose to'} an average D1 team by {f1(abs(me.net))} points."
        text = lines(f"{me.rim:.1f}% of {poss(me.team)} shots come from within 5 feet of the basket. The average team is at {avg:.1f}%." if low is None else f"Only {me.mid:.1f}% of {poss(me.team)} shots are midrange, meaning any two-pointer from 5 feet or farther. The average team is at {avg:.1f}%." if low else f"{me.mid:.1f}% of {poss(me.team)} shots are midrange, meaning any two-pointer from 5 feet or farther. The average team is at {avg:.1f}%.", where + " " + pays, good_team)
        yield idea("shot map", me.team_id, f"{D.S}:{D.cut:%m}:{low}:{me.team_id}", 86 - min(r, 12) * .4, f"{me.team} lives at the rim" if low is None else f"{me.team} has almost deleted the midrange" if low else f"{me.team} still shoots from midrange, and it’s working", text, dict(type="court", shots=H, team=me.team, legend=["Worse than average", "About average", "Better than average"]),
                   ["Every dot is a spot on the floor. A bigger dot means more shots from there.", "Color compares the points the team scores from there with what D1 averaged on the same shots last season. Nearby spots are blended together, so one lucky bounce doesn’t change the picture.", "Here, midrange means any two-pointer from 5 feet or farther.", SHOT_HOW[3]], lambda me=me, A=A, low=low, c=c, up=up: [zone_table(D, me), table("Who gets to the rim the most" if low is None else "Who shoots the least from the midrange" if low else "Who shoots the most from the midrange", ["Rank", "Team", "Rating", "Share at the rim %", "Share from midrange %"], [[i + 1, t.team, t.net, t.rim, t.mid] for i, t in enumerate(A.sort_values(c, ascending=up).itertuples())], hi=[A.sort_values(c, ascending=up).team_id.tolist().index(me.team_id)])],
                   math=lambda me=me, avg=avg, col=c: (lambda c: [step(f"Count {poss(me.team)} shots, then count the ones from inside 5 feet." if col == "rim" else f"Count {poss(me.team)} shots, then count the twos from 5 feet or farther.", calc("{} ÷ {} shots × 100", c, int(me.n), to=me[col], unit="%", label=me.team)), step(f"The average D1 team is at {avg:.1f}%.", calc("{} − {}", max(round(me[col], 1), round(avg, 1)), min(round(me[col], 1), round(avg, 1)), label="Difference"), end=True)])(int(con.execute(f"SELECT count(*) FROM sq x WHERE season = {D.S} AND team_id = {me.team_id} AND zone IN ({'\'At the rim\'' if col == 'rim' else '\'Long two\', \'Short two\''}) AND NOT ncaa_tourney AND {cut_sql(D)}").fetchone()[0])), note="Shots from beyond 32 feet aren’t drawn.") | dict(look="court", more=lambda me=me: [shot_mix(D, me)])


# ---------- two ways to win ----------
def edges(D):
    if not hasattr(D, "edge"):
        q = con.execute("""SELECT season, team_id, count(*) ng, sum(fga) fga, sum(fta) fta, sum(opp_fga) ofga, sum(opp_fta) ofta, sum(pts) p, sum(opp_pts) op FROM g WHERE d1_game GROUP BY 1, 2""").df()
        s, o = q.fga + .475 * q.fta, q.ofga + .475 * q.ofta; q["extra"] = (s - o) / q.ng; q["shoot"] = 100 * (q.p / s - q.op / o); q["s"], q["o"] = s, o
        D.edge = D.T.merge(q, on=["season", "team_id"])
        for k in ("extra", "shoot"): D.edge[k + "_rank"] = D.edge.groupby("season")[k].rank(ascending=False, method="min").astype(int)
    return D.edge
def two_ways(D):
    if not D.live: return
    A = edges(D); now = A[A.season == D.S]; C = A[A.finish == "Champion"].sort_values("season"); top = now.sort_values("net", ascending=False).head(40); sr, er = C.shoot_rank.median(), C.extra_rank.median(); n20s, n20e = int((C.shoot_rank <= 30).sum()), int((C.extra_rank <= 30).sum())
    tip = lambda r: f"{r.team}: {r.extra:+.1f} shots a game, {r.shoot:+.0f} points per 100 shots"; me = top.sort_values("extra", ascending=False).iloc[0]; s = top.sort_values("shoot", ascending=False).iloc[0]
    pts = [[round(r.extra, 2), round(r.shoot, 2), f"A past champion on this date: {r.extra:+.1f} shots a game, {r.shoot:+.0f} per 100 shots", OTHER, 0] for r in C.itertuples()] + logos(D, now, "extra", "shoot", [me.team_id, s.team_id], tip)
    text = lines("There are two ways to outscore a team: take more shots than it does, or make more of the ones you take.",
        f"You get extra shots by grabbing your own misses and not turning it over. Of our top 40 teams, {me.team} is the best at that, with {me.extra:.1f} more shots a game than its opponents.",
        f"{s.team} is the best at the other way. For every 100 shots, it scores {s.shoot:.1f} more points than its opponents do.",
        f"Champions are usually the second kind. At this point in their seasons, {n20s} of the last {len(C)} were already top 30 in the country at outshooting teams. Only {n20e} were top 30 at getting extra shots.")
    H = A[(A.season < D.S) & A.finish.notna()]; far = H[H.finish.isin(["Final Four", "Runner-up", "Champion"])]
    proof = holds("Which one gets you to the Final Four?", f"We checked all {len(far)} Final Four teams since 2006, as they were on this date. Being top 30 in shooting edge came with a {100 * (far.shoot_rank <= 30).sum() / (H.shoot_rank <= 30).sum():.0f}% chance of making it. Being top 30 in extra shots: {100 * (far.extra_rank <= 30).sum() / (H.extra_rank <= 30).sum():.0f}%. The best spot is top 30 in both: {100 * ((far.extra_rank <= 30) & (far.shoot_rank <= 30)).sum() / max(((H.extra_rank <= 30) & (H.shoot_rank <= 30)).sum(), 1):.0f}%.",
        dict(type="bars", rows=[dict(label=l, v=round(100 * far[m(far)].shape[0] / max(H[m(H)].shape[0], 1), 1), hi=h) for l, m, h in (("Top 30 in both", lambda q: (q.extra_rank <= 30) & (q.shoot_rank <= 30), 1), ("Top 30 in shooting edge", lambda q: q.shoot_rank <= 30, 0), ("Top 30 in extra shots", lambda q: q.extra_rank <= 30, 0), ("Top 30 in neither", lambda q: (q.extra_rank > 30) & (q.shoot_rank > 30), 0))], unit="%", lo=0, xlabel="Chance of making the Final Four"))
    yield idea("two ways to win", "two_ways", f"{D.S}:{D.cut:%m}", 90, "Champions usually win with shooting, not extra shots", text, dict(type="dots", x=axis("Extra shots per game, compared with the opponent", list(now.extra) + list(C.extra)), y=axis("Shooting edge: points per 100 shots, compared with the opponent", list(now.shoot) + list(C.shoot)), points=pts, cross=[0, 0], legend=["This season", me.team, "Past champions, same date"], corners=["Better shooting, fewer shots", "Better at both", "Worse at both", "More shots, worse shooting"]),
               ["Every game comes down to two things: how many shots you get, and how many points each one is worth.", "Extra shots counts field goals plus 0.475 for each free throw, for the team minus its opponents, per game. You earn them with offensive rebounds and by winning the turnover battle.", "Shooting edge is points per 100 of those shots, minus the same number for the opponents.", "We did this for every team in every season using only games " + D.when + "." + D.gap, "Only games against D1 teams count. These two numbers aren’t adjusted for schedule."],
               lambda: [table("Every past champion on this date", ["Season", "Extra shots a game", "Extra shots rank", "Shooting edge", "Shooting edge rank"], [[yr(r.season), r.extra, r.extra_rank, r.shoot, r.shoot_rank] for r in C.sort_values("season", ascending=False).itertuples()]), table("Every team this season", ["Team", "Record", "Rating", "Extra shots a game", "Shooting edge"], [[r.team, record(r), r.net, r.extra, r.shoot] for r in now.sort_values("net", ascending=False).itertuples()])], "Logos are from this season’s top 25. Blue dots are past champions.",
               math=lambda: [step(f"Take {me.team}. Add up its shots, then its opponents’ shots. A free throw counts as 0.475 of a shot, because about half of them end a trip.", calc("{} shots + 0.475 × {} free throws", int(me.fga), int(me.fta), label=me.team), calc("{} shots + 0.475 × {} free throws", int(me.ofga), int(me.ofta), label="Opponents"), calc("({} − {}) ÷ {} games", float(me.s), float(me.o), int(me.ng), to=me.extra, plus=True, label="Extra shots a game")),
                   step(f"Now the shooting edge, for {s.team}.", calc("{} points ÷ {} × 100", int(s.p), float(s.s), label=s.team), calc("{} points ÷ {} × 100", int(s.op), float(s.o), label="Opponents"), calc("({} ÷ {} − {} ÷ {}) × 100", int(s.p), float(s.s), int(s.op), float(s.o), to=s.shoot, plus=True, label="Shooting edge")),
                   step(f"Do that for all {len(C)} past champions on this date and rank them in their season. The table shows where each one stood.", calc("{} ÷ {} champions × 100", n20s, len(C), d=0, unit="%", label="Top 30 in shooting edge"), calc("{} ÷ {} champions × 100", n20e, len(C), d=0, unit="%", label="Top 30 in extra shots"), end=True)]) | dict(look="logos", proof=proof, more=[dict(title="Which one gets you to the Final Four?", chart=proof["chart"])])


def short_list(D):
    """Where the eventual champion stood on this date, and who stands there now."""
    if not D.live: return
    T = D.T.copy(); T["rk"] = T.groupby("season").net.rank(ascending=False, method="min").astype(int); C = T[T.finish == "Champion"].sort_values("season"); now = T[T.season == D.S].sort_values("rk")
    n = next((k for k in (8, 10, 12, 15, 20) if (C.rk <= k).mean() >= .8), None)
    if not n: return
    inside = int((C.rk <= n).sum()); out = C[C.rk > n].rk.sort_values().astype(int).tolist(); L = now.head(n)
    text = lines(f"{inside} of the last {len(C)} national champions were already in our top {n} at this point in the season.", f"{RANKS} This year’s top {n}: {listing(L.team.tolist())}.",
        f"It can still be someone else. The {len(out)} champions who weren’t in the top {n} yet were ranked {listing(map(nth, out))}." if len(out) > 1 else f"It can still be someone else. The one champion who wasn’t in the top {n} yet was ranked {nth(out[0])}." if out else "")
    F = T[(T.season < D.S) & T.finish.isin(["Final Four", "Runner-up", "Champion"])]; chance = [(l, a, b) for l, a, b in (("1 to 4", 1, 4), ("5 to 8", 5, 8), ("9 to 16", 9, 16), ("17 to 32", 17, 32), ("33 to 64", 33, 64))]; S = T[(T.season < D.S) & T.season.isin(F.season.unique())]
    rows = [dict(label=f"Ranked {l}", v=round(100 * F.rk.between(a, b).sum() / S.rk.between(a, b).sum(), 1), hi=int(a == 1)) for l, a, b in chance]
    yield idea("champion check", "short_list", f"{D.S}:short:{D.cut:%m}", 88, f"The next champion is probably already one of these {n} teams", text, dict(type="bars", rows=[dict(label=r.team, v=round(r.net, 1), hi=int(i < n)) for i, r in enumerate(now.head(n + 5).itertuples())], lo=0, d=1, plus=True, unit="", xlabel="Points better than an average team, per 100 possessions"),
               [f"We rated every team in every season using only games {D.when}, then found where the eventual national champion ranked.", SAME + D.gap, "There was no 2020 tournament, so that year is missing.", RATING],
               lambda: [table(f"This year’s top {n}", ["Rank", "Team", "Record", "Offense", "Defense", "Rating"], [[r.rk, r.team, record(r), r.off, r.dfn, r.net] for r in L.itertuples()]), table("Every champion on this date", ["Season", "Record then", "Rating then", "Rank then"], [[yr(r.season), record(r), r.net, r.rk] for r in C.sort_values("season", ascending=False).itertuples()])], f"This year’s top {n} are in orange. The next 5 are in gray.",
               math=lambda: [*rating_math(D, D.S, int(L.iloc[0].team_id), "net"), step(f"Do that for every champion’s season, on this date, and count how many were in the top {n}.", calc("{} ÷ {} champions × 100", inside, len(C), d=0, unit="%", label=f"Top {n}"), end=True)]) | dict(look="bars", proof=holds("What about just making the Final Four?", f"Same idea, but for all {len(F)} Final Four teams in those seasons. The top of the list matters a lot, and the odds drop fast.", dict(type="bars", rows=rows, unit="%", lo=0, xlabel="Share of those teams that made the Final Four")))


# ---------- from the play-by-play: runs and the shot clock ----------
# The daily robot only downloads recent play-by-play, because all of it is huge. Older seasons come from a small
# file with one row per team per game, made by `python lab.py` on a computer that has everything.
HISTORY = Path(__file__).parent / "trends" / "history.parquet"
FROM_PLAYS = """WITH s AS (SELECT game_id, play_no, team_id, score_value v FROM plays WHERE scoring_play AND team_id IS NOT NULL AND {which}),
    c AS (SELECT *, (team_id IS DISTINCT FROM lag(team_id) OVER w)::INT new FROM s WINDOW w AS (PARTITION BY game_id ORDER BY play_no)), r AS (SELECT *, sum(new) OVER (PARTITION BY game_id ORDER BY play_no) run FROM c),
    z AS (SELECT game_id, team_id, run, sum(v) pts FROM r GROUP BY ALL), k AS (SELECT game_id, team_id, (count(*) FILTER (pts >= 10))::INT runs, max(pts)::INT longest, sum(pts)::INT total FROM z GROUP BY 1, 2),
    t AS (SELECT game_id, team_id, sum(least(seconds_into_possession, 30))::INT s, count(*)::INT n FROM plays WHERE is_field_goal AND team_id IS NOT NULL AND seconds_into_possession BETWEEN 0 AND 35 AND {which} GROUP BY 1, 2)
    SELECT coalesce(k.game_id, t.game_id) game_id, coalesce(k.team_id, t.team_id) team_id, runs, longest, total, s, n FROM k FULL JOIN t ON k.game_id = t.game_id AND k.team_id = t.team_id"""
def plays_by_game(D, everything=False):
    """10-0 runs and shot timing for each team in each game. `early` marks games up to this date in their season."""
    if not hasattr(D, "by_game"):
        old = con.execute(f"SELECT max(season) FROM games JOIN '{HISTORY}' USING (game_id)").fetchone()[0]; new = FROM_PLAYS.format(which=f"season BETWEEN {old + 1} AND {D.S}")
        D.by_game = con.execute(f"""SELECT x.season, q.*, CASE WHEN q.team_id = x.home_id THEN x.away_id ELSE x.home_id END opp, ({cut_sql(D)}) early FROM (SELECT * FROM '{HISTORY}' UNION ALL BY NAME ({new})) q JOIN games x USING (game_id)
            WHERE x.d1_game AND NOT x.ncaa_tourney AND x.season <= {D.S}""").df()
        # Some old play logs are missing chunks. Only trust runs when the plays add up to the final score.
        score = con.execute("SELECT game_id, team_id, pts FROM team_games").df(); q = D.by_game.merge(score, on=["game_id", "team_id"], how="left"); off = q[~((q.total - q.pts).abs() <= 3)].game_id; q.loc[q.game_id.isin(set(off)), ["runs", "longest"]] = np.nan; q.loc[q.n > 110, ["s", "n"]] = np.nan; D.by_game = q
    return D.by_game if everything else D.by_game[D.by_game.early]


def kill_shots(D):
    if not D.live or D.games < 6: return
    R = plays_by_game(D); R = R[R.runs.notna()]
    B = R.merge(R[["game_id", "team_id", "runs"]].rename(columns={"team_id": "opp", "runs": "against"}), on=["game_id", "opp"]); K = B.groupby(["season", "team_id"]).agg(gm=("runs", "size"), r=("runs", "sum"), a=("against", "sum"), big=("longest", "max")).reset_index()
    K = K[K.gm >= .5 * D.games]; K["rf"], K["ra"] = K.r / K.gm, K.a / K.gm; K["d"] = K.rf - K.ra; A = D.T.merge(K, on=["season", "team_id"]); now = A[A.season == D.S]
    top = now.sort_values("net", ascending=False).head(60); me = top.sort_values("d", ascending=False).iloc[0]; rank = int((A.d > me.d).sum()) + 1; mine = now.sort_values("d", ascending=False)
    W = B.merge(con.execute("SELECT game_id, team_id, won::INT won FROM g").df(), on=["game_id", "team_id"]); solo = W[(W.runs > 0) & (W.against == 0)]; win = 100 * solo.won.mean()
    per = me.rf; often = "almost twice a game" if 1.7 <= per < 2 else "twice a game" if 2 <= per < 2.3 else f"{per:.1f} times a game"
    text = lines(f"{me.team} has scored 10 or more points in a row {int(me.r)} times in {int(me.gm)} games. Its opponents have done it {'zero times' if me.a == 0 else 'once' if me.a == 1 else f'{int(me.a)} times'}.",
        f"That usually decides games. Since 2014, when only one team goes on a 10-0 run, that team wins {win:.0f}% of the time.",
        "Take the runs a team goes on and subtract the ones it gives up. " + ("No team since 2014 has been this far ahead per game at this point in a season." if rank == 1 else f"Since 2014, only {num(rank - 1, 'team')} {'has' if rank == 2 else 'have'} been further ahead per game at this point in a season."))
    full = A[A.season < D.S]; f = full[full.finish.notna()].copy(); f["rk"] = f.groupby("season").d.rank(ascending=False, method="min"); f["b"] = pd.cut(f.rk, [0, 10, 25, 50, 100, 400], labels=["Top 10", "11 to 25", "26 to 50", "51 to 100", "Everyone else"]); dep = f.assign(s=f.finish.isin(["Sweet 16", "Elite 8", "Final Four", "Runner-up", "Champion"])).groupby("b", observed=True).s.agg(["mean", "size"])
    proof = holds("Do teams that go on runs win in March?", f"We ranked every team since 2014 by its run gap on this date, then checked who reached the Sweet 16. The top 10 got there {100 * dep['mean'].iloc[0]:.0f}% of the time. Part of that is just that good teams go on more runs.", dict(type="bars", rows=[dict(label=str(k), v=round(100 * r["mean"], 1), hi=int(i == 0)) for i, (k, r) in enumerate(dep.iterrows())], unit="%", lo=0, xlabel="Share of teams that reached the Sweet 16, by 10-0 run gap on this date"))
    log = B[(B.season == D.S) & (B.team_id == me.team_id)]; names = dict(con.execute(f"SELECT DISTINCT team_id, team FROM team_games WHERE season = {D.S}").fetchall())
    yield idea("runs", me.team_id, f"{D.S}:{D.cut:%m}:{me.team_id}", 89 - min(rank - 1, 20) * .5, f"{me.team} goes on a 10-0 run {often}", text, dict(type="dots", x=axis("10-0 runs per game", now.rf), y=axis("10-0 runs allowed per game (lower is better)", now.ra), points=logos(D, now, "rf", "ra", [me.team_id], lambda r: f"{r.team}: {int(r.r)} runs of 10-0 or more in {int(r.gm)} games, {int(r.a)} allowed"), cross=[round(now.rf.mean(), 2), round(now.ra.mean(), 2)], corners=[None, None, None, "Goes on more runs, gives up fewer"]),
               ["We went through the play-by-play and found every time a team scored 10 or more points in a row without the other team scoring. A 17-0 run counts once.", "Then we counted runs for and against each team, per game.", SAME + " Play-by-play coverage gets good in 2014, so we start there." + D.gap, "Only games against D1 teams count, and only when the play-by-play adds up to the final score."],
               lambda: [table("The best run gaps this season", ["Rank", "Team", "Games", "Runs per game", "Allowed per game", "Gap per game"], [[i + 1, r.team, int(r.gm), f"{r.rf:.2f}", f"{r.ra:.2f}", f"{r.d:.2f}"] for i, r in enumerate(mine.head(100).itertuples())], hi=[mine.team_id.tolist().index(me.team_id)]), by_season(D, A, "d", "Gap per game: 10-0 runs minus 10-0 runs allowed", me, me.team, d=2), table(f"{me.team}, game by game", ["Opponent", "Longest run", "10-0 runs allowed", "10-0 runs", "Box score"], [[names.get(r.opp, ""), int(r.longest), int(r.against), int(r.runs), box(r.game_id)] for r in log.itertuples()])], "Lower right is where you want to be.",
               math=lambda: [step(f"Count {poss(me.team)} runs of 10-0 or longer and divide by games.", calc("{} runs ÷ {} games", int(me.r), int(me.gm), d=2, label="For"), calc("{} runs ÷ {} games", int(me.a), int(me.gm), d=2, label="Against")), step("Subtract.", calc("({} − {}) ÷ {} games", int(me.r), int(me.a), int(me.gm), d=2, plus=True, label="Gap per game")),
                   step(f"Now the {win:.0f}%. Since 2014 and up to this date each year, there were {len(solo):,} games where exactly one team had a 10-0 run.", calc("{} wins ÷ {} games × 100", int(solo.won.sum()), len(solo), d=0, unit="%", label="The team with the run won"), end=True)]) | dict(more=lambda: [longest_runs(D, me, log)]) | dict(look="logos", proof=proof)


# ---------- the shot clock ----------
def shot_clock(D):
    if not D.live or D.games < 6: return
    Q = plays_by_game(D, everything=True); Q = Q[Q.n.notna()]
    E = Q[Q.early]; own = E.groupby(["season", "team_id"])[["s", "n"]].sum(); opp = E.groupby(["season", "opp"])[["s", "n"]].sum(); opp.index.names = ["season", "team_id"]; own["own"] = own.s / own.n; opp["wait"] = opp.s / opp.n; opp = opp.rename(columns={"s": "os", "n": "on"})
    A = D.T.merge(own[["own"]].reset_index(), on=["season", "team_id"]).merge(opp.reset_index(), on=["season", "team_id"]); now = A[A.season == D.S]
    top = now.sort_values("net", ascending=False).head(50); me = top.sort_values("wait", ascending=False).iloc[0]; r = int((now.wait > me.wait).sum()) + 1; avg = now.wait.mean()
    v = dict(con.execute(f"SELECT CASE WHEN seconds_into_possession < 8 THEN 'a' WHEN seconds_into_possession >= 22 THEN 'b' ELSE 'c' END, 100 * avg(CASE WHEN is_made_shot THEN shot_value ELSE 0 END) FROM plays WHERE season = {D.S} AND is_field_goal AND seconds_into_possession BETWEEN 0 AND 35 GROUP BY 1").fetchall())
    text = lines(f"Teams playing {me.team} need {me.wait:.1f} seconds to get a shot off. The average is {avg:.1f}.", f"That’s the {'longest wait in the country' if r == 1 else nth(r) + '-longest wait in the country, and the longest against any of our top 50 teams'}.",
        f"Making teams wait is good defense, because shots get worse as the clock runs down. Across D1 this season, shots in the first 8 seconds score {v['a']:.1f} points for every 100 taken. After 22 seconds, that drops to {v['b']:.1f}.")
    P = Q[(Q.season < D.S) & (Q.season >= D.S - 5)].groupby(["season", "opp", "early"])[["s", "n"]].sum().reset_index(); P["w"] = P.s / P.n; P = P[P.n > 250].pivot(index=["season", "opp"], columns="early", values="w").dropna().reset_index(); q = pd.DataFrame(dict(a=P[True], b=P[False]))
    yield idea("shot clock", me.team_id, f"{D.S}:{D.cut:%m}:{me.team_id}", 87 - min(r - 1, 10) * .5, f"{me.team} makes everyone wait" if r > 1 else f"Nobody makes offenses wait like {me.team}", text, dict(type="dots", x=axis("How long a team takes to shoot, in seconds", now.own), y=axis("How long its opponents take to shoot, in seconds", now.wait), points=logos(D, now, "own", "wait", [me.team_id], lambda t: f"{t.team}: shoots after {t.own:.1f} seconds, opponents after {t.wait:.1f}"), cross=[round(now.own.mean(), 1), round(avg, 1)], corners=["Shoots fast, makes you wait", "Slow on both ends", "Fast on both ends", "Shoots slow, lets you shoot fast"]),
               ["For every shot in the play-by-play, we counted the seconds since the team got the ball.", "Then we averaged that for each team’s own shots, and for its opponents’ shots.", "The clock keeps running after an offensive rebound in our count, and we cap it at 30 seconds. Trips that end in a turnover or only free throws have no shot, so they aren’t included.", "Games against non-D1 teams are left out."],
               lambda: [table("Every team this season", ["Rank", "Team", "Rating", "Seconds before own shots", "Seconds opponents wait"], [[i + 1, t.team, t.net, t.own, t.wait] for i, t in enumerate(now.sort_values("wait", ascending=False).itertuples())], hi=[now.sort_values("wait", ascending=False).team_id.tolist().index(me.team_id)]), by_season(D, A, "wait", "Average seconds opponents wait for a shot", me, me.team)], "The crossing lines are the D1 averages.",
               math=lambda: [step(f"Add up the seconds before every shot {poss(me.team)} opponents took, then divide by the shots.", calc("{} seconds ÷ {} shots", int(me.os), int(me.on), label=me.team)), step("Compare with the average team.", calc("{} − {}", round(me.wait, 1), round(avg, 1), label="Extra wait")), step("Why it matters: what a shot is worth early and late in the clock, across D1 this season.", calc("{} − {}", round(v["a"], 1), round(v["b"], 1), label="Points lost per 100 shots"), end=True)]) | dict(more=lambda: [by_the_clock(D)]) | dict(look="logos", proof=split_proof("Is this a real skill, or just the schedule?", q, "Seconds opponents waited, up to this date", "Seconds opponents waited, rest of the season", "how long their opponents waited"))


# ---------- one of a kind ----------
STYLE = {"pace": "Pace", "threes": "Share of shots that are threes", "ftr": "Getting to the line", "tov": "Turnovers", "forced": "Forcing turnovers", "orb": "Offensive rebounding", "drb": "Defensive rebounding", "assisted": "Assisted baskets"}
def one_of_a_kind(D):
    if not D.live or D.games < 7: return
    A = D.T[D.T.season == D.S].reset_index(drop=True); c = list(STYLE); Z = (A[c] - A[c].mean()) / A[c].std(); X = Z.values; far = np.sqrt(((X[:, None] - X[None]) ** 2).sum(2)); np.fill_diagonal(far, 99)
    A["u"] = np.sort(far, axis=1)[:, :5].mean(1); i = A.sort_values("net", ascending=False).head(30).u.idxmax(); me, d = A.loc[i], far[i]; k = np.argsort(d)[:5]; pct = A[c].rank(pct=True) * 100; near = A.loc[k[0]]; big = sorted(c, key=lambda s: -abs(Z.loc[i, s]))[:3]
    word = {"pace": ("plays at a blazing pace", "plays slow"), "threes": ("shoots a ton of threes", "barely shoots threes"), "ftr": ("lives at the free throw line", "never gets to the line"), "tov": ("turns it over a lot", "never turns it over"), "forced": ("forces turnovers nonstop", "hardly forces any turnovers"), "orb": ("dominates the offensive glass", "ignores the offensive glass"), "drb": ("owns the defensive glass", "gives up second chances"), "assisted": ("assists almost everything", "plays one-on-one")}
    text = lines(f"{me.team} {listing(word[s][int(Z.loc[i, s] < 0)] for s in big)}.", f"Almost nobody else plays like that. We compared all {len(A)} D1 teams in eight ways, like speed, threes, turnovers and rebounding, and looked for the ones that play the most alike.",
        f"Of the 30 best teams, {me.team} was the hardest to find a match for. The closest we could get was {near.team}.")
    yield idea("one of a kind", me.team_id, f"{D.S}:{D.cut:%m}:{me.team_id}", 86, f"Nobody plays like {me.team}", text, dict(type="pairs", names=[me.team, near.team], rows=[dict(label=n, a=round(pct.loc[i, s]), b=round(pct.loc[k[0], s]), ta=f1(me[s]), tb=f1(near[s])) for s, n in STYLE.items()], lo=0, hi=100, xlabel="Percentile among D1 teams this season (100 is the most)"),
               ["We described every team’s style with eight numbers: pace, threes, free throws, turnovers, forced turnovers, both kinds of rebounding, and assists. None of them say if a team is good, just how it plays.", "The distance between two teams is all eight gaps put together. We averaged the distance to each team’s five closest matches. A bigger number means more unusual."],
               lambda: [table(f"{poss(me.team)} closest matches", ["Match", "Team", "Rating", "Distance"], [[n + 1, A.team[j], A.net[j], f"{d[j]:.2f}"] for n, j in enumerate(np.argsort(d)[:15])]), table("The most unusual teams this season", ["Rank", "Team", "Rating", "How unusual"], [[n + 1, t.team, t.net, f"{t.u:.2f}"] for n, t in enumerate(A.sort_values("u", ascending=False).head(50).itertuples())])], "Actual numbers are at the right.",
               math=lambda: [step(f"For each number, how far is {me.team} from {near.team}? We count in “typical gaps,” so pace and turnovers can be compared: 1 is a normal-sized difference between two D1 teams.", *[calc("{} − {}", max(Z.loc[i, s], Z.loc[k[0], s]), min(Z.loc[i, s], Z.loc[k[0], s]), d=2, label=n, places=2) for s, n in STYLE.items()]),
                   step("Square them, add them up, take the square root. That’s the distance.", calc("√(" + " + ".join(["{}²"] * 8) + ")", *[float(abs(Z.loc[i, s] - Z.loc[k[0], s])) for s in c], d=2, to=float(d[k[0]]), places=2, label="Distance")), step("Average the five closest matches.", calc("(" + " + ".join(["{}"] * 5) + ") ÷ 5", *map(float, d[k]), d=2, to=float(me.u), places=2, label="How unusual"), end=True)]) | dict(look="pairs")


# ---------- the heaviest loads ----------
def heavy_load(D):
    if not D.live or D.games < 7: return
    t = con.execute("SELECT season, team_id, sum(fga + .475 * fta + tov) used, count(*) * 40 mins FROM g GROUP BY 1, 2").df(); A = D.P.merge(t, on=["season", "team_id"]).merge(D.T[["season", "team_id", "net", "finish"]], on=["season", "team_id"]); A = A[A.m >= 24 * A.g]
    A["mine"] = A.fga + .475 * A.fta + A.tov; A["load"] = 100 * A.mine * A.mins / (A.m * A.used); now = A[(A.season == D.S) & (A.load >= 25) & (A.net > 6)].copy()
    if len(now) < 8: return
    past = A[A.season < D.S]; now["same"] = [int(((past.load >= r.load) & (past.ts >= r.ts)).sum()) for r in now.itertuples()]; me = now.sort_values(["same", "score"], ascending=[True, False]).iloc[0]
    if me.same > 15: return
    S = now.sort_values("score", ascending=False).head(28); S = pd.concat([S, now[now.player_id == me.player_id]]).drop_duplicates("player_id")
    pts = [[round(r.load, 1), round(r.ts, 1), f"{r.player}, {r.team}: uses {r.load:.0f}% of trips, {r.ts:.0f}% true shooting", STAR if r.player_id == me.player_id else GRAY, int(r.player_id == me.player_id), r.player, int(r.team_id)] for r in S.itertuples()]
    text = lines(f"When {me.player} is on the floor, {me.load:.1f}% of {poss(me.team)} trips down the court end with him: his shot, his free throws or his turnover.",
        f"He’s efficient, too. His true shooting percentage, which gives extra credit for threes and free throws, is {me.ts:.1f}%. The average is about 53%.",
        "No other player since 2006 had done that much for his team and scored that efficiently at this point in a season." if me.same == 0 else f"Since 2006, only {num(me.same, 'other player')} had done that much for his team and scored that efficiently at this point in a season.")
    keep = A[(A.season < D.S) & (A.load >= 25)]; b = pd.cut(keep.load, [25, 27, 29, 31, 33, 45], labels=["25 to 27%", "27 to 29%", "29 to 31%", "31 to 33%", "Over 33%"]); k = keep.groupby(b, observed=True).ts.agg(["mean", "size"])
    yield idea("heavy load", me.player_id, f"{D.S}:{D.cut:%m}:{me.player_id}", 88 - .4 * me.same, f"{me.player} is doing what only {me.same} other player{'s' if me.same > 1 else ''} since 2006 ha{'ve' if me.same > 1 else 's'} done" if me.same else f"Nobody since 2006 has done what {me.player} is doing", text, dict(type="dots", x=axis("Share of his team’s trips that end with him (shot, free throws or turnover)", [p[0] for p in pts], "%"), y=axis("True shooting %: scoring per shot, counting threes and free throws", [p[1] for p in pts], "%"), points=pts, legend=["Stars this season", me.player]),
               ["Load (scouts call it usage) is the share of a team’s trips that end with one player’s shot, free throws or turnover, counting only his minutes.", "True shooting is points for every shot he takes, counting threes and free throws. About 53% is average for D1.", "We counted players who play 24 or more minutes a game. For this season’s chart, the team also has to be better than average, so nobody gets there by feasting on a weak schedule alone.", SAME + D.gap],
               lambda: [table("The heaviest loads on good teams this season", ["Player", "Team", "Minutes per game", "Points per game", "True shooting %", "Load %"], [[r.player, r.team, r.mpg, r.pts_g, r.ts, r.load] for r in now.sort_values("load", ascending=False).itertuples()], hi=[now.sort_values("load", ascending=False).player_id.tolist().index(me.player_id)]), table("Every season since 2006, on this date", ["Season", "Players with a load of 25% or more", "Matched both"], [[yr(int(s)), len(q), int(((q.load >= me.load) & (q.ts >= me.ts)).sum()) - int(s == D.S)] for s, q in sorted(A[A.load >= 25].groupby("season"), key=lambda x: -x[0])], "Matched both means at least as big a load and at least as good a true shooting percentage."), player_games(D, me)], "Logos are this season’s stars. Up and to the right is the hardest place to be.",
               math=lambda: [step(f"First, count how many trips {me.player} ended himself.", calc("{} shots + 0.475 × {} free throws + {} turnovers", int(me.fga), int(me.fta), int(me.tov), label=me.player)), step(f"{me.team} ended {me.used:,.1f} trips in all, over {int(me.mins)} minutes. He played {me.m:,.0f} of those minutes, so his share of the trips while he was out there is:", calc("{} ÷ ({} × {} ÷ {}) × 100", float(me.mine), float(me.used), float(me.m), int(me.mins), to=me.load, unit="%", label="Load")),
                   step("True shooting is points divided by twice the shots, with a free throw counted as 0.475 of a shot.", calc("{} points ÷ (2 × ({} + 0.475 × {})) × 100", int(me.pts), int(me.fga), int(me.fta), to=me.ts, unit="%", label="True shooting"), end=True)]) | dict(look="logos", proof=holds("Do players shoot worse when they do more?", f"Here’s every player since 2006 with a load of 25% or more on this date, {len(keep):,} of them. It barely drops, partly because the players who get the biggest loads are the best ones.", dict(type="bars", rows=[dict(label=str(n), v=round(r['mean'], 1), hi=int(i == len(k) - 1)) for i, (n, r) in enumerate(k.iterrows())], unit="%", lo=40, xlabel="Average true shooting %, by share of trips that end with the player")))


# ---------- rule breakers: every pair of habits, looking for teams that go against the usual pattern ----------
GAPS = {"stl": " steals", "blk": " blocks", "tov": " turnovers", "forced": " turnovers", "ftr": " free throws", "pace": " trips"}
HABITS = {  # column: (axis label, unit, what a high number looks like, a low number, in a sentence)
    "pace": ("Pace: possessions per game", "", "plays fast", "plays slow", "goes down the court {v} times a game"), "threes": ("Share of shots that are threes", "%", "shoots a ton of threes", "barely shoots threes", "takes threes on {v}% of its shots"),
    "ftr": ("Free throws per 100 shots", "", "lives at the free throw line", "never gets to the line", "shoots {v} free throws per 100 shots"), "tov": ("Turnovers per 100 possessions", "", "turns it over a lot", "takes care of the ball", "turns it over {v} times every 100 trips down the court"),
    "forced": ("Turnovers forced per 100 possessions", "", "forces turnovers nonstop", "hardly forces turnovers", "forces {v} turnovers every 100 trips down the court"), "orb": ("Share of its own misses a team rebounds", "%", "crushes the offensive glass", "ignores the offensive glass", "rebounds {v}% of its own misses"),
    "assisted": ("Share of baskets that are assisted", "%", "assists almost everything", "plays one-on-one", "assists on {v}% of its baskets"), "fg3": ("Three-point percentage", "%", "makes its threes", "can’t make a three", "makes {v}% of its threes"),
    "fg2": ("Two-point percentage", "%", "finishes everything inside", "can’t finish inside", "makes {v}% of its twos"), "blk": ("Blocks per game", "", "blocks everything", "never blocks a shot", "blocks {v} shots a game"), "stl": ("Steals per game", "", "steals everything", "hardly gets a steal", "gets {v} steals a game")}
def rule_breakers(D):
    if not D.live or D.games < 6: return
    A = D.T.reset_index(drop=True); c = list(HABITS); by = A.groupby("season")[c]; Z = (A[c] - by.transform("mean")) / by.transform("std"); past = (A.season != D.S).values; now = (~past).nonzero()[0]; good = set(A.loc[now].sort_values("net", ascending=False).head(75).index); found = []
    for n, a in enumerate(c):
        for b in c[n + 1:]:
            r = float(Z[a][past].corr(Z[b][past]))
            if abs(r) < .25: continue  # no real pattern to break
            off = (Z[b] - r * Z[a]) / (1 - r * r) ** .5; odd = [i for i in good if abs(Z[a][i]) > 1 and abs(Z[b][i]) > 1 and r * Z[a][i] * Z[b][i] < 0]
            if odd: i = max(odd, key=lambda k: abs(off[k])); found.append((abs(off[i]), i, a, b, r, off))
    seen = set()
    for size, i, a, b, r, off in sorted(found, key=lambda f: -f[0]):
        me = A.loc[i]
        if size < 2.2 or me.team_id in seen or len(seen) == 8: continue
        seen.add(me.team_id); T = A.loc[now]; ma, mb, slope = T[a].mean(), T[b].mean(), r * T[b].std() / T[a].std(); want = mb + slope * (me[a] - ma); (la, ua, ha, wa, sa), (lb, ub, hb, wb, sb) = HABITS[a], HABITS[b]; up = Z[b][i] > 0
        more = int((np.sign(off[past]) == np.sign(off[i])).mul(off[past].abs() > size).sum()); total = int(past.sum()); pa, pb = ha if Z[a][i] > 0 else wa, hb if up else wb
        text = lines(f"{me.team} {sa.format(v=f1(me[a]))}. A team like that usually {sb.format(v=f1(want))}. {me.team} {sb.format(v=f1(me[b]))}.",
            f"We know what’s usual from how those two things have gone together for {total:,} teams since 2006. " + ("None of them broke the pattern by more." if more == 0 else f"Only {more:,} of them broke the pattern by more." if more <= 200 else ""))
        P = A[past]; g = pd.qcut(Z[a][past], 5, labels=False); bars = [dict(label=l, v=round(float((P[b] - by.transform("mean")[b][past])[g == k].mean()), 1), hi=int(k == (4 if Z[a][i] > 0 else 0))) for k, l in enumerate(("Lowest fifth", "Low", "Middle", "High", "Highest fifth"))]
        yield idea("rule breaker", me.team_id, f"{D.S}:{a}-{b}:{me.team_id}", min(72 + 6 * (size - 2.2), 86) + 3 * (me.net > 15), f"{me.team} {pa} but {pb}", text.strip(), dict(type="dots", x=axis(la, T[a], ua), y=axis(lb, T[b], ub), points=logos(D, T, a, b, [me.team_id], lambda q: f"{q.team}: {f1(getattr(q, a))}{ua} and {f1(getattr(q, b))}{ub}"), trend=[round(slope, 4), round(mb - slope * ma, 3)], linename="What’s usual", gap=f"{abs(round(float(me[b]), 1) - round(float(want), 1)):.1f}", gapword=GAPS.get(b, "") if not ub else ub, corners=["More than usual", "", "", "Less than usual"] if slope > 0 else ["", "More than usual", "Less than usual", ""]),
                   [f"We checked every pair of {len(c)} team habits, like pace, threes and turnovers, to see which ones usually go together.", f"Then we looked for this season’s 75 best teams that go against the pattern. {me.team} is one of the furthest off.", "Each season is compared with its own average, because the game changes over the years.", SAME + D.gap],
                   lambda me=me, a=a, b=b, la=la, lb=lb, T=T, slope=slope, ma=ma, mb=mb: [table("Every team this season", ["Team", "Record", "Rating", la, f"{lb}, expected", lb], [[q.team, record(q), q.net, q[a], mb + slope * (q[a] - ma), q[b]] for _, q in T.assign(gap=((T[b] - mb - slope * (T[a] - ma)) * np.sign(me[b] - mb - slope * (me[a] - ma)))).sort_values("gap", ascending=False).iterrows()], hi=[])], "The line is the usual pattern.",
                   math=lambda me=me, a=a, b=b, ua=ua, ub=ub, ma=ma, mb=mb, slope=slope, want=want: [step(f"Add up {poss(me.team)} games.", stat_line(D.S, me.team_id, a, me[a], ua, "First number"), stat_line(D.S, me.team_id, b, me[b], ub, "Second number")),
                       step(f"Next, what should the second number be? Start with the D1 average, {f1(mb)}, and move it by how far {me.team} is from average in the first.", calc("{} + ({} − {}) × {}", float(mb), float(me[a]), float(ma), float(slope), to=float(want), places=2, unit=ub, label="Expected")), step("Last, compare.", calc("{} − {}", round(float(me[b]), 1), round(float(want), 1), plus=True, label="Against the pattern"), end=True)]) | dict(look="logos", proof=holds("Is this a real pattern?", f"We sorted all {total:,} past teams into five equal groups by the first number, then averaged the second one. The orange bar is the group {me.team} would be in.", dict(type="bars", rows=bars, mid=0, plus=True, d=1, unit="", xlabel=f"{lb}, compared with that season’s average")))


# ---------- players who do two things nobody else does together ----------
SKILLS = {"reb_g": ("rebounds", "Rebounds per game"), "ast_g": ("passes", "Assists per game"), "blk_g": ("blocks shots", "Blocks per game"), "stl_g": ("steals the ball", "Steals per game"), "f3m_g": ("makes threes", "Threes made per game")}
def rare_mix(D):
    if not D.live or D.games < 6: return
    A = D.P; c = list(SKILLS); now = A[A.season == D.S]; Z = (now[c] - now[c].mean()) / now[c].std(); past = A[A.season != D.S]; out = []
    for n, a in enumerate(c):
        for b in c[n + 1:]:
            low = Z[[a, b]].min(axis=1); i = low.idxmax(); me = now.loc[i]
            if ((now[a] >= me[a]) & (now[b] >= me[b])).sum() == 1: out.append((float(low[i]), i, a, b))
    seen = set()
    for size, i, a, b in sorted(out, reverse=True):
        me = now.loc[i]
        if me.player_id in seen or size < 1.5: continue
        seen.add(me.player_id); (va, la), (vb, lb) = SKILLS[a], SKILLS[b]; same = int(((past[a] >= me[a]) & (past[b] >= me[b])).sum()); q = now.assign(low=Z[[a, b]].min(axis=1))
        count = lambda k: f"{f1(me[k])} {SKILLS[k][1].split(' ')[0].lower()}"
        pts = [[round(r[a], 2), round(r[b], 2), f"{r.player}, {r.team}: {f1(r[a])} and {f1(r[b])}", STAR if j == i else GRAY, int(j == i)] + ([me.player, int(me.team_id)] if j == i else []) for j, r in q.iterrows()]
        yield idea("rare mix", me.player_id, f"{D.S}:{a}-{b}:{me.player_id}", 74 + 4 * (size - 1.5) - min(same, 60) * .12, f"Nobody {va} and {vb} like {me.player}", lines(f"{me.player} of {me.team} is averaging {count(a)} and {count(b)} a game.", "We checked every D1 player who gets at least 20 minutes a game. Nobody else is averaging that many of both this season.", "Nobody since 2006 had done it at this point in a season either." if same == 0 else f"Since 2006, only {num(same, 'other player')} had done it at this point in a season." if same <= 60 else ""),
                   dict(type="dots", x=axis(la, q[a]), y=axis(lb, q[b]), points=pts, legend=["D1 players this season", me.player]), ["We took every player averaging 20 or more minutes a game and checked every pair of these: rebounds, assists, blocks, steals and threes.", "For each pair, we looked for the player who stands out the most in both, then made sure nobody else matched him in both.", SAME + D.gap],
                   lambda me=me, a=a, b=b, la=la, lb=lb, q=q: [table("The closest to doing both this season", ["Player", "Team", "Minutes per game", la, lb], [[r.player, r.team, r.mpg, r[a], r[b]] for _, r in q.sort_values("low", ascending=False).head(50).iterrows()], hi=[0]), table("Every season since 2006, on this date", ["Season", "Players", "At or above both"], [[yr(int(s)), len(x), int(((x[a] >= me[a]) & (x[b] >= me[b])).sum())] for s, x in sorted(A.groupby("season"), key=lambda x: -x[0])], f"The one in {yr(D.S)} is {me.player}.", hi=[0]), player_games(D, me)], "Every dot is a player. Up and to the right means more of both.",
                   math=lambda me=me, a=a, b=b: [step(f"Add up all {int(me.g)} of {poss(me.player)} games and divide. Every game is in the log below.", player_line(a, me, SKILLS[a][1].split(" per")[0]), player_line(b, me, SKILLS[b][1].split(" per")[0])), step(f"Do that for all {len(now):,} rotation players in D1, then count how many are at or above him in both. It’s just him.", end=True)])


# ---------- second graphs, for when one isn't enough ----------
FACES = {int(p.stem) for p in (Path(__file__).parent / "site" / "logos").glob("*.png") if p.stem.isdigit()}
def games(q, label, value, say=None, hi=None, **ax):
    """One bar per game, with the opponent's logo on it. q needs game_date, opp and opp_id."""
    rows = [dict(label=f"{r.game_date:%b} {r.game_date.day} vs. {r.opp}", v=round(float(value(r)), 1), hi=int(hi is None or bool(hi(r))), **({"say": say(r)} if say else {}), **({"id": int(r.opp_id)} if r.opp_id == r.opp_id and int(r.opp_id) in FACES else {})) for r in q.itertuples()]
    return dict(type="cols", rows=rows, x=dict(label="Every game this season, in order"), y=axis(label, [0] + [r["v"] for r in rows], pad=.1, **ax))
def their_games(D, me): return con.execute(f"SELECT game_id, game_date, opp, opp_id, won, pts, opp_pts, off_eff, fg3m FROM g WHERE season = {me.season} AND team_id = {me.team_id} ORDER BY game_date, game_id").df()
def result(r): return f"{'won' if r.won else 'lost'} {r.pts}-{r.opp_pts}"
def margins(D, me, title, hi=None): return dict(title=title, chart=games(their_games(D, me), "Points won or lost by", lambda r: r.pts - r.opp_pts, result, hi, plus=True))
def season_so_far(D, me, c):
    if c in ("net", "margin"): return [margins(D, me, f"{poss(me.team)} season so far", None)]
    if c == "off": return [dict(title=f"How {me.team} scored in every game", chart=games(their_games(D, me), "Points scored per 100 possessions", lambda r: r.off_eff, lambda r: f"{r.off_eff:.0f} points per 100 trips, {result(r)}"))]
    return [dict(title=f"{poss(me.team)} threes in every game", chart=games(their_games(D, me), "Threes made", lambda r: r.fg3m, lambda r: f"{r.fg3m} threes, {result(r)}"))]
HIS = {"pts_g": ("Points", "p.pts"), "reb_g": ("Rebounds", "p.orb + p.drb"), "ast_g": ("Assists", "p.ast"), "stl_g": ("Steals", "p.stl"), "blk_g": ("Blocks", "p.blk"), "f3m_g": ("Threes made", "p.fg3m"),
       "score": ("Game Score: the whole box score in one number (10 is solid, 20 is star level)", "p.pts + .4 * p.fgm - .7 * p.fga - .4 * (p.fta - p.ftm) + .7 * p.orb + .3 * p.drb + p.stl + .7 * p.ast + .7 * p.blk - .4 * p.fouls - p.tov")}
def his_games(D, me, c, unit, title, hi=None):
    label, e = HIS[c]; q = con.execute(f"SELECT t.game_id, t.game_date, t.opp, t.opp_id, {e} v, p.fg3m, p.fg3a, p.pts, p.orb + p.drb reb, p.ast FROM player_games p JOIN g t USING (game_id, team_id) WHERE p.season = {me.season} AND p.player_id = {me.player_id} AND p.minutes > 0 ORDER BY 2, 1").df()
    say = (lambda r: f"{r.fg3m} of {r.fg3a} from three") if c == "f3m_g" else (lambda r: f"{r.v:.1f} ({r.pts} points, {r.reb} rebounds, {r.ast} assists)") if c == "score" else lambda r: f"{r.v:.0f} {unit}"
    return dict(title=title, chart=games(q, label, lambda r: r.v, say, hi))
def both_ends(D, me):
    """Which end of the floor changed?"""
    rows = [("Offense", me.off, me.off0), ("Defense", me.dfn, me.dfn0)]; v = [x for r in rows for x in r[1:]]; pad = (max(v) - min(v)) * .12 + 1; o, d = me.off - me.off0, me.dfn - me.dfn0; word = "better" if o + d > 0 else "worse"
    return dict(title=f"Both ends got {word}" if o * d > 0 and min(abs(o), abs(d)) > .35 * max(abs(o), abs(d)) else f"It’s mostly the {'offense' if abs(o) > abs(d) else 'defense'}",
                chart=dict(type="pairs", names=["This season", "Last season"], rows=[dict(label=n, a=round(a, 1), b=round(b, 1), ta=f"{a:+.1f}".replace("-", "−"), tb=f"{b:+.1f}".replace("-", "−")) for n, a, b in rows], lo=round(min(v) - pad, 1), hi=round(max(v) + pad, 1), xlabel="Points better than average per 100 possessions, at each end"))
def what_lasts(D, k):
    """Last season's teams in five groups, from the worst start to the best: what did they do after it? k is q (shot quality) or m (shot making)."""
    q = shot_split(D); a, b = q[k + "a"] - q[k + "a"].mean() * (k == "q"), q[k + "b"] - q[k + "b"].mean() * (k == "q"); g = pd.qcut(a, 5, labels=False); names = ["Coldest starts", "Cold", "In the middle", "Hot", "Hottest starts"] if k == "m" else ["Worst shots", "Below average", "In the middle", "Above average", "Best shots"]
    rows = [dict(label=names[n], a=round(float(a[g == n].mean()), 1), b=round(float(b[g == n].mean()), 1)) for n in range(5)]; v = [r[s] for r in rows for s in "ab"]; w = lambda x: f"{x:+.1f}".replace("-", "−"); keep = float(np.polyfit(a, b, 1)[0])
    return dict(title=(f"{'More than half' if keep < .47 else 'About half' if keep < .55 else 'Some'} of " + ("a hot or cold start goes away" if k == "m" else "an early edge in shot quality goes away")),
                chart=dict(type="pairs", names=["Up to this date last season", "The rest of last season"], rows=[r | dict(ta=w(r["a"]), tb=w(r["b"])) for r in rows], lo=round(min(v) * 1.12, 1), hi=round(max(v) * 1.12, 1), xlabel="Shot making, points per 100 shots" if k == "m" else "Shot quality, compared with the average team"))
def shot_mix(D, me):
    q = con.execute(f"SELECT zone, 100.0 * count(*) FILTER (team_id = {me.team_id}) / sum(count(*) FILTER (team_id = {me.team_id})) OVER () a, 100.0 * count(*) / sum(count(*)) OVER () b FROM sq x WHERE season = {D.S} AND NOT ncaa_tourney AND {cut_sql(D)} GROUP BY 1").df().set_index("zone")
    rows = [dict(label=z, a=round(q.a[z], 1), b=round(q.b[z], 1), ta=f"{q.a[z]:.0f}%", tb=f"{q.b[z]:.0f}%") for z in ("At the rim", "Short two", "Long two", "Corner three", "Other three")]
    return dict(title=f"{me.team} next to everyone else", chart=dict(type="pairs", names=[me.team, "Average D1 team"], rows=rows, lo=0, hi=round(max(max(r["a"], r["b"]) for r in rows) * 1.12), xlabel="Percent of shots that come from here"))
def by_the_clock(D):
    q = con.execute(f"SELECT least(floor(seconds_into_possession / 5), 5)::INT b, 100 * avg(CASE WHEN is_made_shot THEN shot_value ELSE 0 END) v FROM plays WHERE season = {D.S} AND is_field_goal AND seconds_into_possession BETWEEN 0 AND 30 GROUP BY 1 ORDER BY 1").fetchall()
    return dict(title="The longer it takes, the worse the shot", chart=dict(type="bars", rows=[dict(label=f"{5 * b} to {5 * b + 5} seconds", v=round(v, 1), hi=int(b >= 4)) for b, v in q], lo=60, d=0, unit="", xlabel="Points per 100 shots, by how long the team had the ball"))
def longest_runs(D, me, log):
    q = log.merge(con.execute(f"SELECT game_id, team_id, game_date, opp opponent, opp_id FROM g WHERE season = {D.S}").df(), on=["game_id", "team_id"]).drop(columns="opp").rename(columns={"opponent": "opp"}).sort_values("game_date")
    return dict(title=f"{poss(me.team)} longest run in every game", chart=games(q, "Points in a row", lambda r: r.longest, lambda r: f"a {int(r.longest)}-0 run", lambda r: r.longest >= 10) | dict(hint="Every bar is a game. The orange ones had a run of 10-0 or longer."))


# ---------- single games from the last week or so ----------
def comeback(D):
    """The biggest comeback anyone has pulled off lately, drawn point by point."""
    if not D.live or D.S < 2027 or D.games < 5: return
    p, B = flow(D); B = B.copy(); G = p.groupby("game_id").m; B["down"] = (-G.min()).clip(lower=0); B["up"] = (-(-G.max())).clip(lower=0); B = B.sort_values("down", ascending=False)
    new = B[pd.to_datetime(B.game_date) >= pd.Timestamp(D.cut) - pd.Timedelta(days=8)]
    if len(B) < 300 or new.empty: return
    # each game has a winner and a loser: how far did each one trail?
    lost = con.execute(f"SELECT game_id FROM g WHERE season = {D.S} AND d1_game AND NOT won").df(); worst = pd.concat([pd.DataFrame(dict(d=B.down, w=1)), pd.DataFrame(dict(d=B.up, w=0))])  # the loser's biggest hole is the winner's biggest lead
    gid, me = new.index[0], new.iloc[0]; down = int(me.down); rank = int((B.down > down).sum()) + 1; tie = int((B.down == down).sum())
    if down < 15: return
    L = p[p.game_id == gid]; low = L[L.m == -down].iloc[-1]; length, chart = lead_chart(L, me); left = (1200 if low.t <= 1200 else 2400) - int(low.t); half = "in the first half" if low.t <= 1200 else "in the second half"; clock = f"{left // 60}:{left % 60:02d}"
    hole = worst[worst.d >= down]; n, w = len(hole), int(hole.w.sum()); b = pd.cut(worst.d, [0, 5, 10, 15, 20, 99], labels=["1 to 5", "6 to 10", "11 to 15", "16 to 20", "21 or more"]); k = worst.groupby(b, observed=True).w.agg(["mean", "size", "sum"])
    when = f"{me.game_date:%B} {me.game_date.day}"; spot = pd.cut([down], [0, 5, 10, 15, 20, 99], labels=False)[0]
    text = lines(f"{me.team} was losing to {me.opp} by {down} with {clock} left {half} on {when}. It came back and won {me.pts}-{me.opp_pts}.", f"That almost never happens. This season, D1 teams that fell behind by {down} or more have won just {w} of {n:,} games.", f"It’s {'tied for ' if tie > 1 else ''}the {'' if rank == 1 else nth(rank) + '-'}biggest comeback by any D1 team this season.")
    yield idea("comeback", me.team_id, f"{D.S}:{gid}", 91 - .8 * (rank - 1), f"{me.team} was down {down} and won", text, chart,
               ["We went through the play-by-play of every game between two D1 teams this season and found the most each winner was ever down.", f"We used the {len(B):,} games where every basket is in the play-by-play and adds up to the final score.", "Then we did the same for the teams that lost, to see how often a team comes back from that far."],
               lambda: [table("The biggest comebacks this season", ["Rank", "Date", "Winner", "Opponent", "Score", "Most it was down", "Box score"], [[int((B.down > r.down).sum()) + 1, f"{r.game_date:%b} {r.game_date.day}", r.team, r.opp, f"{r.pts}-{r.opp_pts}", int(r.down), box(i)] for i, r in zip(B.index[:40], B.head(40).itertuples())], hi=[list(B.index).index(gid)]), table("How often teams come back", ["Most they were down", "Games", "Wins", "Win %"], [[str(i), int(r["size"]), int(r["sum"]), 100 * r["mean"]] for i, r in k.iterrows()])], "" if length == 2400 else "This one went to overtime.",
               math=lambda: [step(f"The score when {me.team} was furthest behind, with {clock} left {half}.", calc("{} − {}", int(low.them), int(low.us), d=0, label="Down by")), step("The final score.", calc("{} − {}", int(me.pts), int(me.opp_pts), d=0, label="Won by")), step(f"Now every team that was ever down by {down} or more this season.", calc("{} wins ÷ {} games × 100", w, n, unit="%", label="Came back to win"), end=True)]) \
        | dict(look="game", more=[dict(title="How often teams come back", chart=dict(type="bars", rows=[dict(label=f"Down {i}", v=round(100 * r["mean"], 1), hi=int(j == spot)) for j, (i, r) in enumerate(k.iterrows())], unit="%", d=0 if k["mean"].min() > .01 else 1, lo=0, xlabel="Games won, by the most the team was ever down"))])


def big_night(D):
    """The best game any player has had lately, next to the best ones of the whole season."""
    if not D.live or D.games < 5: return
    q = con.execute(f"SELECT t.game_id, t.game_date, p.season, p.team_id, p.player_id, p.player, t.team, t.opp, t.won, t.pts tp, t.opp_pts op, p.pts, p.fgm, p.fga, p.fg3m, p.fg3a, p.ftm, p.fta, p.orb, p.drb, p.orb + p.drb reb, p.ast, p.stl, p.blk, p.fouls, p.tov, {HIS['score'][1]} gs FROM player_games p JOIN g t USING (game_id, team_id) WHERE p.season = {D.S} AND t.d1_game AND p.minutes > 0").df().sort_values("gs", ascending=False).reset_index(drop=True)
    new = q[pd.to_datetime(q.game_date) >= pd.Timestamp(D.cut) - pd.Timedelta(days=8)]
    if new.empty or len(q) < 3000: return
    i, me = int(new.index[0]), new.iloc[0]; rank = int((q.gs.round(1) > round(me.gs, 1)).sum()) + 1
    if rank > 10: return
    line = [f"{int(me.pts)} points"] + [f"{int(me[c])} {w}" for c, w, least in (("reb", "rebounds", 7), ("ast", "assists", 5), ("stl", "steals", 4), ("blk", "blocks", 4)) if me[c] >= least]; when = f"{me.game_date:%B} {me.game_date.day}"; day = f"{me.game_date:%b} {me.game_date.day}"
    top = q.head(max(10, i + 1)); twice = set(top[top.player.duplicated(keep=False)].player)
    text = lines(f"{me.player} of {me.team} had {listing(line)} against {me.opp} on {when}.", f"He made {int(me.fgm)} of his {int(me.fga)} shots{f', including {int(me.fg3m)} of {int(me.fg3a)} threes' if me.fg3m >= 4 else ''}, and {me.team} {'won' if me.won else 'lost'} {int(me.tp)}-{int(me.op)}.", f"{SCORE_SAYS} This one was a {f1(me.gs)}, the {'best' if rank == 1 else nth(rank) + '-best'} by any D1 player this season.")
    yield idea("big night", me.player_id, f"{D.S}:{me.game_id}:{me.player_id}", 89 - 1.1 * (rank - 1), f"{me.player} just had the {'best' if rank == 1 else nth(rank) + '-best'} game of the season", text, dict(type="bars", rows=[dict(label=r.player + (f", {r.game_date:%b} {r.game_date.day}" if r.player in twice else ""), v=round(r.gs, 1), hi=int(j == i)) for j, r in enumerate(top.head(10).itertuples())], lo=0, d=1, unit="", xlabel="Game Score: the whole box score in one number (10 is solid, 20 is star level)"),
               [f"We worked out a Game Score for every player in every game between two D1 teams this season. That’s {len(q):,} of them.", "Game Score = points + 0.4 × field goals made − 0.7 × field goals tried − 0.4 × free throws missed + 0.7 × offensive rebounds + 0.3 × defensive rebounds + steals + 0.7 × assists + 0.7 × blocks − 0.4 × fouls − turnovers.", "Then we ranked them and looked for the best one from the last week or so. It doesn’t adjust for how good the opponent is."],
               lambda: [table("The best games this season", ["Rank", "Date", "Player", "Team", "Opponent", "Pts", "Reb", "Ast", "Stl", "Blk", "Game Score", "Box score"], [[j + 1, f"{r.game_date:%b} {r.game_date.day}", r.player, r.team, r.opp, int(r.pts), int(r.reb), int(r.ast), int(r.stl), int(r.blk), r.gs, box(r.game_id)] for j, r in enumerate(q.head(50).itertuples())], hi=[i]), player_games(D, me)], "The ten best games of the season.",
               math=lambda: [step(f"Here’s the whole box score from {day}. Good things add, bad things subtract.", score_line(me)), step(f"Do that for all {len(q):,} box scores this season and rank them. This one is number {rank}.", end=True)]) | dict(look="bars", more=lambda: [his_games(D, me, "score", "", f"{poss(last_name(me.player))} other games this season", lambda r: r.game_id == me.game_id)])


if __name__ == "__main__":  # rebuild the history file, once a year, with every season's play-by-play on hand
    import duckdb
    db = duckdb.connect(str(Path(__file__).parent / "cbb.duckdb"), read_only=True); db.execute("SET memory_limit = '4GB'"); last = db.execute("SELECT max(season) - 1 FROM games").fetchone()[0]
    parts = [db.execute(FROM_PLAYS.format(which=f"season = {s}")).df() for s in range(2014, last + 1)]; whole = pd.concat(parts); whole.loc[whole.game_id.isin(set(db.execute("SELECT game_id FROM games WHERE season < 2016").df().game_id)), ["s", "n"]] = np.nan
    db.execute(f"COPY (SELECT game_id, team_id, runs::UTINYINT runs, longest::USMALLINT longest, total::USMALLINT total, s::USMALLINT s, n::USMALLINT n FROM whole ORDER BY game_id, team_id) TO '{HISTORY}' (FORMAT parquet, COMPRESSION zstd)"); print(len(whole), "rows")

# ---------- odd places to look ----------
def flow(D):
    """Every basket of this season's games between D1 teams, from the winner's side. Only games where the plays add up to the final score."""
    if hasattr(D, "flow"): return D.flow
    F = con.execute(f"SELECT game_id, game_date, team_id, team, opp, opp_id, pts, opp_pts FROM g WHERE season = {D.S} AND d1_game AND won").df()
    p = con.execute(f"SELECT game_id, play_no, period, 2400 + 300 * greatest(period - 2, 0) - secs_left t, home_id, home_score h, away_score a FROM plays WHERE season = {D.S} AND scoring_play ORDER BY game_id, play_no").df().merge(F, on="game_id")
    home = p.home_id == p.team_id; p["us"], p["them"] = p.h.where(home, p.a), p.a.where(home, p.h); p["m"] = p.us - p.them; G = p.groupby("game_id")
    jump = G.m.diff().fillna(p.m).abs(); back = G.t.diff().fillna(0); end = G.tail(1); ok = set(end[(end.us == end.pts) & (end.them == end.opp_pts)].game_id) - set(p[(jump > 4) | (back < 0)].game_id)
    D.flow = p[p.game_id.isin(ok)], F.set_index("game_id").loc[sorted(ok)]; return D.flow
def lead_chart(L, me):
    """One game, drawn point by point."""
    pts, last = [[0, 0, "0-0"]], 0; length = 2400 + 300 * max(int(L.period.max()) - 2, 0)
    for r in L.itertuples(): x = round(r.t / 60, 2); pts += [[x, last, ""], [x, int(r.m), f"{int(r.us)}-{int(r.them)}"]]; last = int(r.m)
    pts.append([length / 60, last, f"{me.pts}-{me.opp_pts}"])
    return length, dict(type="lines", step=True, zero=True, x=dict(label="Minutes played", lo=0, hi=length / 60, ticks=[*range(0, 41, 10), *([length / 60] if length > 2400 else [])]), y=axis(f"{me.team}’s lead", [q[1] for q in pts], plus=True), series=[dict(name=me.team, color=STAR, pts=pts)])
def score_chart(L, me, a, b, words):
    """Both teams' scores, point by point. The winner went without scoring from second a to second b, so its line goes flat there."""
    length = lead_chart(L, me)[0]; both = {"us": [[0, 0]], "them": [[0, 0]]}; spot = round((a + (b - a) * .35) / 60, 2)
    for r in L.itertuples():
        for k, pts in both.items():  # straight across, then straight up
            x = round(r.t / 60, 2); pts += [[round(x - .01, 2), pts[-1][1]], [x, int(getattr(r, k))]]
    for pts in both.values(): pts.append([length / 60, pts[-1][1]])
    flat = [p for p in both["us"] if p[0] <= spot][-1][1]; both["us"] = sorted([*both["us"], [spot, flat]], key=lambda p: p[0])
    return length, dict(type="lines", step=True, x=dict(label="Minutes played", lo=0, hi=length / 60, ticks=[*range(0, 41, 10), *([length / 60] if length > 2400 else [])]), y=axis("Points", [0, me.pts, me.opp_pts], zero=True), callouts=[[spot, words]], series=[dict(name=me.opp, color=GRAY, pts=both["them"]), dict(name=me.team, color=STAR, pts=both["us"])])
def lately(D, d): return pd.to_datetime(d) >= pd.Timestamp(D.cut) - pd.Timedelta(days=8)
def day(d): return f"{d:%B} {d.day}"


def wild_game(D):
    """The game from the last week that changed hands the most."""
    if not D.live or D.S < 2027 or D.games < 5: return
    p, B = flow(D); z = p[p.m != 0]; s = np.sign(z.m); B = B.assign(n=(s != s.groupby(z.game_id).shift().fillna(s)).groupby(z.game_id).sum()).fillna({"n": 0}).sort_values("n", ascending=False); new = B[lately(D, B.game_date)]
    if len(B) < 300 or new.empty: return
    gid, me = new.index[0], new.iloc[0]; n = int(me.n); rank = int((B.n > n).sum()) + 1; tie = int((B.n == n).sum()) > 1
    if rank > 15: return
    length, chart = lead_chart(p[p.game_id == gid], me); b = pd.cut(B.n, [-1, 0, 4, 9, 14, 19, 99], labels=["None", "1 to 4", "5 to 9", "10 to 14", "15 to 19", "20 or more"]); k = b.value_counts(sort=False); spot = list(k.index).index(b[gid]); L = p[(p.game_id == gid) & (p.m != 0)]; sg = np.sign(L.m); turns = L[sg != sg.shift().fillna(sg)]
    text = lines(f"{me.team} beat {me.opp} {me.pts}-{me.opp_pts} on {day(me.game_date)}, and the lead changed hands {n} times.", f"The average game has {B.n.mean():.0f} lead changes. This one {'is tied for' if tie else 'had'} the {'most' if rank == 1 else nth(rank) + '-most'} of any D1 game this season.")
    yield idea("wild game", me.team_id, f"{D.S}:{gid}", 87 - .9 * (rank - 1), f"{me.team} and {me.opp} traded the lead {n} times", text, chart,
               ["We went through the play-by-play of every game between two D1 teams this season. Each time the team ahead changed, we counted one. Ties don’t count until somebody goes ahead.", f"We used the {len(B):,} games where every basket is in the play-by-play and adds up to the final score."],
               lambda: [table("Every lead change", ["Minutes in", me.team, me.opp, "Who went ahead"], [[r.t / 60, int(r.us), int(r.them), me.team if r.m > 0 else me.opp] for r in turns.itertuples()]), table("The most lead changes this season", ["Rank", "Date", "Winner", "Opponent", "Score", "Lead changes", "Box score"], [[int((B.n > r.n).sum()) + 1, f"{r.game_date:%b} {r.game_date.day}", r.team, r.opp, f"{r.pts}-{r.opp_pts}", int(r.n), box(i)] for i, r in zip(B.index[:40], B.head(40).itertuples())], hi=[list(B.index).index(gid)] if list(B.index).index(gid) < 40 else [])], "" if length == 2400 else "This one went to overtime.",
               math=lambda: [step(f"Go through the game and count every time the team ahead changed. There were {n}, and the table lists them all."), step("Do that for every game and take the average.", calc("{} lead changes ÷ {} games", int(B.n.sum()), len(B), label="Average game")), step("Last, compare.", calc("{} − {}", n, round(float(B.n.mean()), 1), label="More than average by"), end=True)]) \
        | dict(look="game", more=[dict(title="How often a game goes back and forth", chart=dict(type="bars", rows=[dict(label=str(i), v=round(100 * v / len(B), 1), hi=int(j == spot)) for j, (i, v) in enumerate(k.items())], unit="%", d=1, lo=0, xlabel="Share of games with that many lead changes"))])


def dry_spell(D):
    """The longest a team went without scoring, in a game from the last week that it won anyway."""
    if not D.live or D.S < 2027 or D.games < 5: return
    p, B = flow(D); rows = []
    for gid, q in p.groupby("game_id"):
        length = 2400 + 300 * max(int(q.period.max()) - 2, 0)
        for won, us, them in ((1, "us", "them"), (0, "them", "us")):  # both teams, so we know how often it costs you the game
            t = [0, *q.t[q[us].diff().fillna(q[us]) > 0].tolist(), length]; gaps = np.diff(t); k = int(gaps.argmax()); a, b = int(t[k]), int(t[k + 1]); was = q[them][q.t <= a].max() if (q.t <= a).any() else 0
            rows.append((gid, won, int(gaps[k]), a, b, int(max(q[them][q.t <= b].max() if (q.t <= b).any() else 0, was) - was)))
    X = pd.DataFrame(rows, columns=["gid", "won", "dry", "a", "b", "gave"]); W = X[X.won == 1].set_index("gid").join(B).sort_values("dry", ascending=False); new = W[lately(D, W.game_date)]
    if len(W) < 300 or new.empty: return
    gid, me = new.index[0], new.iloc[0]; dry = int(me.dry); rank = int((W.dry > dry).sum()) + 1; tie = int((W.dry == dry).sum()) > 1
    if dry < 420 or rank > 15 or me.gave < 8: return
    clock = lambda s: f"{int(s) // 60}:{int(s) % 60:02d}"; mins = dry // 60; hole = X[X.dry >= 60 * mins]; n, w = len(hole), int(hole.won.sum()); usual = W.dry.mean()
    length, chart = score_chart(p[p.game_id == gid], me, me.a, me.b, f"{clock(dry)} with no points")
    edges, names = [0, 180, 240, 300, 360, 420, 9999], ["Under 3 minutes", "3 minutes", "4 minutes", "5 minutes", "6 minutes", "7 or more"]; cut = pd.cut(X.dry, edges, labels=names, right=False); k = X.groupby(cut, observed=True).won.agg(["mean", "size", "sum"]); spot = names.index(pd.cut([dry], edges, labels=names, right=False)[0])
    text = lines(f"{me.team} went {mins} minutes and {num(dry % 60, 'second')} without scoring against {me.opp} on {day(me.game_date)}. {me.opp} scored {int(me.gave)} points during it, and {me.team} still won {me.pts}-{me.opp_pts}.",
        f"This season, D1 teams that went {mins} minutes or more without a point have won just {w} of {n:,} games.",
        f"It’s {'tied for ' if tie else ''}the {'' if rank == 1 else nth(rank) + '-'}longest scoreless stretch by a winning team this season. The average winner’s longest is {clock(usual)}.")
    yield idea("dry spell", me.team_id, f"{D.S}:{gid}", 91 - .7 * (rank - 1), f"{me.team} didn’t score for {mins} minutes and still won", text, chart,
               ["We went through the play-by-play of every game between two D1 teams this season and timed how long each team went between points. Free throws count as points.", f"We used the {len(B):,} games where every basket is in the play-by-play and adds up to the final score.", "Then we took each team’s longest stretch in each game and checked who won."],
               lambda: [table("The longest scoreless stretches by a team that won", ["Rank", "Date", "Winner", "Opponent", "Score", "Longest stretch without scoring", "Points given up during it", "Box score"], [[int((W.dry > r.dry).sum()) + 1, f"{r.game_date:%b} {r.game_date.day}", r.team, r.opp, f"{r.pts}-{r.opp_pts}", clock(r.dry), int(r.gave), box(i)] for i, r in zip(W.index[:40], W.head(40).itertuples())], hi=[list(W.index).index(gid)]),
                        table("How often teams win anyway", ["Longest stretch without scoring", "Games", "Wins", "Win %"], [[str(i), int(r["size"]), int(r["sum"]), 100 * r["mean"]] for i, r in k.iterrows()], hi=[spot])], "" if length == 2400 else "This one went to overtime.",
               math=lambda: [step(f"{me.team} had been stuck on the same score since {clock(me.a)} into the game. Its next point came {clock(me.b)} in. In seconds, that’s this long.", calc("{} − {}", int(me.b), int(me.a), d=0, label="Seconds without scoring")), step(f"Turn that into minutes. That’s {clock(dry)} on the clock.", calc("{} ÷ 60", dry, label="Minutes")),
                             step(f"Now every team this season that went {mins} minutes or more without scoring.", calc("{} wins ÷ {} games × 100", w, n, unit="%", label="Still won"), end=True)]) \
        | dict(look="game", more=[dict(title="How often teams win after going cold", chart=dict(type="bars", rows=[dict(label=str(i), v=round(100 * r["mean"], 1), hi=int(str(i) == names[spot])) for i, r in k.iterrows()], unit="%", d=0, lo=0, xlabel="Games won, by the longest a team went without scoring"))])


# ---------- what if? ----------
# Change one rule and replay the whole season. Each world says what the margin would have been in every game.
WORLDS = {
    "half": dict(rule="If games ended at halftime", col="Wins if games ended at halftime", at="at halftime", secs=1200),
    "early": dict(rule="If games ended 5 minutes sooner", col="Wins if games ended 5 minutes sooner", at="with 5 minutes left", secs=2100),
    "ft": dict(rule="Without free throws", col="Wins without free throws", at="without free throws", made="ftm", what="free throws"),
    "three": dict(rule="If threes only counted for two", col="Wins if threes counted for two", at="with threes worth two", made="fg3m", what="threes")}
def wl(w, l, t=0): return f"{int(w)}-{int(l)}" + (f"-{int(t)}" if t else "")
def losses(n): return f"{int(n)} loss{'' if n == 1 else 'es'}"
def what_if(D):
    """One rule changes. Whose season looks completely different?"""
    if not D.live or D.S < 2027 or D.games < 8: return
    G = con.execute(f"SELECT game_id, team_id, team, game_date, opp, opp_id, won, pts, opp_pts, pts - opp_pts real, ftm, opp_ftm, fg3m, opp_fg3m FROM g WHERE season = {D.S} AND d1_game ORDER BY game_date, game_id").df(); p, _ = flow(D)
    for key, w in WORLDS.items():
        if "secs" in w:  # the score at that moment, from the play-by-play
            z = p[p.t <= w["secs"]].groupby("game_id").tail(1); m = {(a, b): c for a, b, c in zip(z.game_id, z.team_id, z.m)} | {(a, b): -c for a, b, c in zip(z.game_id, z.opp_id, z.m)}; X = G.assign(m=[m.get(k) for k in zip(G.game_id, G.team_id)]); X["edge"] = X.real - X.m
        else: X = G.assign(edge=G[w["made"]] - G["opp_" + w["made"]]); X["m"] = X.real - X.edge  # each one is worth a point: a free throw, or the extra one on a three
        X = X[X.m.notna()].assign(m=lambda x: x.m.astype(int), w1=X.won.astype(int)); X["w2"], X["l2"], X["t2"] = (X.m > 0).astype(int), (X.m < 0).astype(int), (X.m == 0).astype(int)
        A = X.groupby("team_id").agg(team=("team", "first"), n=("m", "size"), w1=("w1", "sum"), w2=("w2", "sum"), l2=("l2", "sum"), t2=("t2", "sum"), edge=("edge", "mean")).reset_index(); A["l1"] = A.n - A.w1; A["d"] = A.w2 + A.t2 / 2 - A.w1
        full = A.team_id.map(G.groupby("team_id").size()); E = A[A.n >= .8 * full].edge  # who's best and worst at it
        A = A[full == A.n].reset_index(drop=True)  # every one of its games, or the record would be wrong
        if len(A) < 150: continue
        A["buzz"] = A.team_id.map(D.buzz).fillna(0); A["pull"] = A.d.abs() + .3 * A.buzz + (A.l1 == 0) * (A.d <= -2)
        whole = con.execute(f"SELECT team_id, count(*) n, count(*) FILTER (NOT won) l FROM g WHERE season = {D.S} GROUP BY 1").df().set_index("team_id"); A["extra"] = A.team_id.map(whole.n) - A.n  # games against small colleges, which aren't in here
        me = A[(A.d.abs() >= 2) & (A.team_id.map(whole.l) == A.l1)].sort_values("pull", ascending=False).head(1)
        if me.empty: continue
        me = me.iloc[0]; mine = X[X.team_id == me.team_id]; worse = me.d < 0; now, then = wl(me.w1, me.l1), wl(me.w2, me.l2, me.t2)
        flips = mine[(mine.won) & (mine.m < 0)] if worse else mine[(~mine.won) & (mine.m > 0)]; ties = mine[mine.m == 0]; one = X.drop_duplicates("game_id"); swap = 100 * ((one.m > 0) != one.won)[one.m != 0].mean(); clear_ = one[one.m != 0]; rank = int((E > me.edge).sum()) + 1 if me.edge > 0 else int((E < me.edge).sum()) + 1
        k, all_ = len(flips), int(me.w1) if worse else int(me.l1); games_ = f"{'all ' if all_ == me.n else ''}{all_} of its games" if all_ < me.n or all_ == 1 else f"all {all_} of its games"
        behind = f"{me.team} has {'won' if worse else 'lost'} {games_} against D1 teams."
        if "secs" in w: first = f"{behind} But it was {'losing' if worse else 'winning'} {w['at']} in {k} of them."; why = f"After {'halftime' if key == 'half' else 'that point'}, {me.team} {'outscores teams' if me.edge > 0 else 'gets outscored'} by {abs(me.edge):.1f} points a game, {'the ' + ('' if rank == 1 else nth(rank) + '-') + ('best' if me.edge > 0 else 'worst')} in D1."
        else: first = f"{behind} Take away {'every free throw' if key == 'ft' else 'the extra point on every three'}, for both teams, and {k} of those {'wins turn into losses' if worse else 'losses turn into wins'}."; why = f"{me.team} makes {abs(me.edge):.1f} {'more' if me.edge > 0 else 'fewer'} {w['what']} a game than its opponents, {'the ' + ('' if rank == 1 else nth(rank) + '-') + ('biggest edge' if me.edge > 0 else 'biggest gap the wrong way')} in D1."
        if (me.edge > 0) != worse or rank > 60: why = ""  # it has to explain it
        perfect = A[A.l1 == 0]; still = int((perfect.w2 == perfect.n).sum()); un = f"{len(perfect)} teams haven’t lost to a D1 team yet. {w['rule']}, {'none of them' if not still else 'only one of them' if still == 1 else f'only {still} of them'} would still be perfect." if len(perfect) >= 3 and len(perfect) == int((G.groupby("team_id").won.mean() == 1).sum()) and still <= len(perfect) / 2 else ""
        sport = {"half": f"Across D1, the team ahead at halftime ends up losing {swap:.0f}% of the time.", "early": f"Across D1, the team ahead with 5 minutes left ends up losing {swap:.0f}% of the time."}.get(key, f"{w['rule']}, {swap:.0f}% of D1 games this season would have a different winner.")
        near = A[A.buzz >= A.buzz.quantile(.75)].assign(s=lambda x: x.d.abs() + .15 * x.buzz); near = near[(near.d.abs() >= 1) & (near.team_id != me.team_id)].sort_values("s", ascending=False).head(9); show_ = pd.concat([A[A.team_id == me.team_id], near])
        text = lines(first, why, un or sport, sport if un and not why else "")
        yield idea("what if", me.team_id, f"{D.S}:{D.cut:%m}:{key}:{me.team_id}", 84 + 1.5 * min(abs(me.d), 5) + 2 * (worse and me.l1 == 0), f"{me.team} is {now}. {w['rule']}, they’d be {then}" if not me.extra else f"{me.team} {'has ' + losses(me.l1) if me.l1 else 'hasn’t lost'}. {w['rule']}, they’d have {losses(me.l2)}", text,
                   dict(type="pairs", names=["Real wins", w["col"]], rows=[dict(label=r.team, a=int(r.w1), b=int(r.w2), ta=wl(r.w1, r.l1), tb=wl(r.w2, r.l2, r.t2)) for r in show_.itertuples()], lo=0, hi=int(max(show_.w1.max(), show_.w2.max())) + 1, xlabel="Wins against D1 teams this season"),
                   [{"half": "For every game between two D1 teams, we took the score at halftime and pretended it was the final.", "early": "For every game between two D1 teams, we took the score with 5 minutes left in the second half and pretended it was the final.", "ft": "For every game between two D1 teams, we took made free throws away from both teams and added up the score again.", "three": "For every game between two D1 teams, we counted each made three as two points for both teams and added up the score again."}[key], "If a game would have been tied, it counts as a tie. That’s the third number in a record.", "Of course, teams would play differently if the rules changed. This only replays the games that really happened."],
                   lambda A=A, me=me, mine=mine: [table(f"{poss(me.team)} games", ["Date", "Opponent", "Real score", "Real margin", "What-if margin", "Box score"], [[f"{r.game_date:%b} {r.game_date.day}", r.opp, f"{r.pts}-{r.opp_pts}", int(r.real), int(r.m), box(r.game_id)] for r in mine.itertuples()], hi=[j for j, r in enumerate(mine.itertuples()) if (r.m > 0) != r.won]),
                                       table("The teams it changes the most", ["Team", "Real record", "What-if record", "Change in wins"], [[r.team, wl(r.w1, r.l1), wl(r.w2, r.l2, r.t2), r.d] for r in A.assign(z=A.d.abs()).sort_values("z", ascending=False).head(60).itertuples()], "A tie counts as half a win.")], "Only teams with every game in the play-by-play are here." if "secs" in w else "",
                   math=lambda me=me, clear_=clear_, w=w, flips=flips, worse=worse, now=now, then=then: [step(f"Take one game. {me.team} beat {flips.iloc[0].opp} {flips.iloc[0].pts}-{flips.iloc[0].opp_pts}." if worse else f"Take one game. {me.team} lost to {flips.iloc[0].opp} {flips.iloc[0].pts}-{flips.iloc[0].opp_pts}.", calc("{} − {}", int(flips.iloc[0].pts), int(flips.iloc[0].opp_pts), d=0, plus=True, label="Real margin")),
                                 step(f"{w['rule'][0].upper() + w['rule'][1:]}, that game goes the other way: {me.team} would have {'lost' if worse else 'won'} by {abs(int(flips.iloc[0].m))}."), step(f"Do that for all {int(me.n)} of its games and count them up. That’s {then} instead of {now}."),
                                 step("Then do it for every D1 game, leaving out the ones that would be tied.", calc("{} games that flip ÷ {} games × 100", int(((clear_.m > 0) != clear_.won).sum()), len(clear_), unit="%", label="Different winner"), end=True)] if len(flips) else []) \
            | dict(look="pairs", more=[dict(title=f"{poss(me.team)} games, {w['at']}", chart=games(mine, f"Points ahead or behind {w['at']}", lambda r: r.m, result, lambda r: (r.m > 0) != r.won, plus=True))])


def whole_season(D):
    """A team's whole season in one picture: every minute of every game, ahead or behind. Who is almost never losing, and who keeps winning anyway?
    Switched off for now: it isn't in AREAS, so the bot never picks it."""
    if not D.live or D.S < 2027 or D.games < 8: return
    G = con.execute(f"SELECT game_id, team_id, team, game_date, opp, opp_id, won, pts, opp_pts FROM g WHERE season = {D.S} AND d1_game ORDER BY game_date, game_id").df(); p, _ = flow(D)
    p = p[p.t < 2400]; z = pd.concat([pd.DataFrame(dict(game_id=p.game_id.unique(), t=0, m=0)), p[["game_id", "t", "m"]]]).sort_values(["game_id", "t"], kind="stable")  # who was ahead, from the winner's side. Overtime is left out
    z["to"] = z.groupby("game_id").t.shift(-1).fillna(2400); z["early"] = z.to.clip(upper=1200) - z.t.clip(upper=1200); z["late"] = z.to - z.t - z.early; side = np.sign(z.m)
    S_ = pd.DataFrame({f"{k}{n}": z[k].where(side == s, 0).groupby(z.game_id).sum() / 60 for k in ("early", "late") for n, s in (("_up", 1), ("_down", -1))})
    X = G.join(S_, on="game_id"); X["e"], X["l"] = X.early_down.where(X.won, X.early_up), X.late_down.where(X.won, X.late_up); X["all"] = X.e + X.l
    A = X.groupby("team_id").agg(team=("team", "first"), n=("won", "size"), have=("e", "count"), w=("won", "sum"), e=("e", "sum"), l=("l", "sum"), all=("all", "sum")).reset_index(); A = A[(A.n == A.have) & (A.n >= .7 * A.n.median())]; A["lost"] = A.n - A.w
    if len(A) < 150: return
    m = lambda v: f"{v:.0f} minute{'' if round(v) == 1 else 's'}"; good = A[(A.lost <= 2) & (A.w >= 8)]
    for key, c, T in (("late", "l", A), ("all", "all", A), ("back", "all", good)):
        if len(T) < 5: continue
        R = T.assign(v=T[c] / T.n).sort_values("v", ascending=key != "back").reset_index(drop=True); me, nxt = R.iloc[0], R.iloc[1]; mine = X[X.team_id == me.team_id]; total, half = float(me[c]), int(me.n) * (20 if key == "late" else 40)
        if key != "back" and (nxt[c] < total or me.w < .6 * me.n) or round(total) < 1: continue
        gap = nxt.v / me.v if key != "back" else me.v / nxt.v; rec = wl(me.w, me.lost); lost = mine[~mine.won]
        one = ""
        if len(lost) == 1 and key != "back": o = lost.iloc[0]; v = float(o[c]); one = f"Even in its one loss, {o.opp_pts}-{o.pts} to {o.opp}, {me.team} was only behind for {m(v)}{' of the second half' if key == 'late' else ''}." if v < 6 else ""
        if key == "late": title = f"{me.team} has trailed for just {m(total)} after halftime all season"; text = lines(f"{me.team} has played {half} minutes of second-half basketball against D1 teams this season. It was behind for {total:.0f} of them.", f"Nobody else is {'close' if gap > 2 else 'lower'}. {nxt.team} is next, at {m(nxt[c])}.", f"It’s not like {me.team} is always ahead early. It has been behind for {m(me.e)} of first halves." if me.e > 5 * total else "", one)
        elif key == "all": title = f"Nobody has been behind less than {me.team}"; text = lines(f"{me.team} has played {half} minutes against D1 teams this season. It was behind for {total:.0f} of them.", f"That’s {me.v:.1f} minutes a game. The average D1 team has been behind for {(A['all'] / A.n).mean():.0f} minutes a game.", one)
        else: title = f"{me.team} keeps falling behind and is still {rec}"; text = lines(f"{me.team} has been behind for {m(total)} against D1 teams this season. That’s {me.v:.0f} minutes a game, and it’s {rec} anyway.", f"No other team with 2 losses or fewer has been behind that much. {nxt.team} is next, at {nxt.v:.0f} minutes a game.", f"{me.team} has won {int(((mine.won) & (mine.l > 5)).sum())} games where it was behind for more than 5 minutes of the second half.")
        L = {i: k for i, k in z[z.game_id.isin(mine.game_id)].groupby("game_id")}; rows = []
        for r in mine.itertuples():
            q = L[r.game_id].groupby("t").m.last(); rows.append(dict(label=r.opp, score=f"{'W' if r.won else 'L'} {r.pts}-{r.opp_pts}", won=int(r.won), lead=[[round(t / 60, 2), int(v if r.won else -v)] for t, v in q.items()], **({"id": int(r.opp_id)} if int(r.opp_id) in FACES else {})))
        what = "second halves" if key == "late" else "games"; B = R.head(10); b = mine.sort_values(c).iloc[-1]
        yield idea("whole season", me.team_id, f"{D.S}:{D.cut:%m}:{key}:{me.team_id}", 84 + min(12, 5 * (gap - 1)), title, text, dict(type="strips", rows=rows, legend=["Behind", "Tied", "Ahead"], xlabel="Minutes into every game this season"),
                   ["We went through the play-by-play of every game between two D1 teams and timed how long each team was behind.", "Ties don’t count as being behind, and overtime isn’t counted.", "Only teams with every game in the play-by-play are ranked."],
                   lambda me=me, mine=mine, R=R, c=c, what=what: [table(f"{poss(me.team)} games", ["Date", "Opponent", "Score", "Minutes behind, first half", "Minutes behind, second half", "Box score"], [[f"{r.game_date:%b} {r.game_date.day}", r.opp, f"{r.pts}-{r.opp_pts}", round(r.e, 1), round(r.l, 1), box(r.game_id)] for r in mine.itertuples()]),
                                    table(f"Minutes behind in {what}, every team", ["Rank", "Team", "Games", "Minutes behind", "Per game"], [[j + 1, r.team, int(r.n), round(getattr(r, c), 1), round(r.v, 1)] for j, r in enumerate(R.itertuples())])], "",
                   math=lambda me=me, b=b, c=c, total=total, what=what, half=half: [step(f"Take one game. Against {b.opp}, {me.team} was behind for {b[c]:.1f} minutes{' of the second half' if c == 'l' else ''}, the most in any game this season."), step(f"Add up all {int(me.n)} games. That’s {total:.1f} minutes behind."),
                                    step(f"Now compare that with all the {'second-half ' if c == 'l' else ''}minutes it has played.", calc("{} ÷ {} minutes × 100", round(total, 1), half, unit="%", label="Time spent behind"), end=True)]) \
            | dict(look="strips", more=[dict(title=f"{'The least' if key != 'back' else 'The most'} time spent behind{' in second halves' if key == 'late' else ''}", chart=dict(type="bars", rows=[dict(label=r.team, v=round(r.v, 1), hi=int(r.team_id == me.team_id)) for r in B.itertuples()], lo=0, d=1, unit="", xlabel=f"Minutes behind per {'second half' if key == 'late' else 'game'}"))])


def holes(D):
    """The most points every team has trailed by in each game, and each team's worst one."""
    if hasattr(D, "holes"): return D.holes
    G = con.execute(f"SELECT game_id, team_id, team, game_date, opp, opp_id, won, pts, opp_pts FROM g WHERE season = {D.S} ORDER BY game_date, game_id").df()
    p = con.execute(f"SELECT game_id, play_no, period, secs_left, home_id, home_score - away_score m FROM plays WHERE season = {D.S} AND home_score IS NOT NULL ORDER BY game_id, play_no").df()
    down = lambda col, sign: p.loc[(sign * p.m).groupby(p.game_id).idxmin()].set_index("game_id").assign(hole=lambda x: -sign * x.m)[["home_id", "hole", "period", "secs_left"]]
    H, A = down("home", 1), down("away", -1); home = G.game_id.map(H.home_id) == G.team_id
    for c in ("hole", "period", "secs_left"): G[c] = G.game_id.map(H[c]).where(home, G.game_id.map(A[c]))
    G["seen"] = G.hole.notna(); G["hole"] = np.fmax(G.hole.fillna(0), (G.opp_pts - G.pts).clip(lower=0)).astype(int)  # a loss with no play-by-play still counts for at least the final score
    W = G.loc[G.groupby("team_id").hole.idxmax()].set_index("team_id"); W["games"], W["have"] = G.groupby("team_id").size(), G.groupby("team_id").seen.sum(); W["conf"] = D.T[D.T.season == D.S].set_index("team_id").conf
    D.holes = G, W[W.games >= 7]; return D.holes
def sunk(T, i, conf):
    """The graph of those: a bar for every team in a conference, longer if it has been further behind."""
    T = T.sort_values(["hole", "team"]); rows = [dict(label=r.team, v=-int(r.hole), id=int(r.Index), hi=int(r.Index == i), say=f"down {r.hole} against {r.opp}") for r in T.itertuples()]
    return dict(type="cols", hang=1, rows=rows, x=dict(label=f"Every {conf} team"), y=dict(label="Biggest deficit at any moment this season", lo=-1.15 * float(T.hole.max()), hi=0, neg=True))
def deep_holes(D):
    """One conference, every team, and the most points each has trailed by at any moment this season."""
    if not D.live or D.games < 8: return
    G, full = holes(D)
    for conf, T in full.groupby("conf"):
        T = T.sort_values(["hole", "team"]); me, nxt, worst = T.iloc[0], T.iloc[min(1, len(T) - 1)], T.iloc[-1]; i = int(T.index[0])
        if not 8 <= len(T) <= 18 or me.have < me.games or (T.have < T.games - 1).any() or nxt.hole <= me.hole: continue
        best = bool((full.drop(index=i).hole > me.hole).all()); mine = G[(G.team_id == i) & (G.hole == me.hole)]; w, l = int(G[G.team_id == i].won.sum()), int((~G[G.team_id == i].won).sum())
        if w < .7 * (w + l) or sum(D.buzz.get(int(k), 0) >= 7 for k in T.index) < 4: continue  # a good team at the top, in a league people follow
        won = [t for t in T.index if G[(G.team_id == t) & (G.hole == T.hole[t])].won.any()]; back = max((t for t in won if t != i), key=lambda t: T.hole[t], default=None)  # who won the game where it was down the most?
        spots = listing([r.opp for r in mine.itertuples()]); b = G[(G.team_id == back) & (G.hole == T.hole[back]) & G.won].iloc[0] if back else None
        text = lines(f"This is the most points each team has trailed by at any moment this season. {poss(me.team)} number is the smallest {'in the whole country' if best else f'in the {conf}'}, and it’s {wl(w, l)}.",
                     f"{me.team} has been down {me.hole} {'once' if len(mine) == 1 else 'twice' if len(mine) == 2 else f'{len(mine)} times'}, against {spots}. It won {'that game' if len(mine) == 1 else 'both' if len(mine) == 2 else 'all of them'}." if mine.won.all() and len(mine) < 4 else "",
                     f"{poss(worst.team)} worst moment came against {worst.opp}. It lost {worst.opp_pts}-{worst.pts}." if not worst.won and T.hole.iloc[-2] < worst.hole else "",
                     f"{b.team} fell behind {b.opp} by {b.hole} and still won by {b.pts - b.opp_pts}." + (f" {me.team} is the only other {conf} team to win the game where it trailed by the most." if len(won) == 2 and i in won else "") if back else "")
        when = lambda r: "" if pd.isna(r.period) else f"{'1st half' if r.period == 1 else '2nd half' if r.period == 2 else 'Overtime'}, {int(r.secs_left) % 1200 // 60 if r.period < 3 else int(r.secs_left) // 60}:{int(r.secs_left) % 60:02d} left"
        yield idea("deep holes", i, f"{D.S}:{D.cut:%m}:{re.sub('[^a-z0-9]+', '-', conf.lower())}", 78 + min(8, nxt.hole - me.hole) + 6 * best, f"The deepest hole every {conf} team has been in", text,
                   sunk(T, i, conf),
                   ["We went through the play-by-play of every game and found the most points each team was ever behind by.", "Overtime counts, and so do games against teams outside D1.", *(["If a game has no play-by-play, we use the final score."] if (T.have < T.games).any() else [])],
                   lambda T=T, full=full, conf=conf, i=i: [table(f"Every {conf} team at its lowest point", ["Team", "Down by", "Against", "Date", "When", "Final score", "Box score"], [[r.team, int(r.hole), r.opp, f"{r.game_date:%b} {r.game_date.day}", when(r), f"{'W' if r.won else 'L'} {r.pts}-{r.opp_pts}", box(r.game_id)] for r in T.itertuples()], hi=[0]),
                                                          table("The smallest in the country", ["Rank", "Team", "Biggest deficit", "Games"], [[int((full.hole < r.hole).sum()) + 1, r.team, int(r.hole), int(r.games)] for r in full.sort_values(["hole", "team"]).head(25).itertuples()], hi=[n for n, t in enumerate(full.sort_values(["hole", "team"]).head(25).index) if t == i])], "",
                   math=lambda me=me, mine=mine, i=i, conf=conf: [step(f"Take one {me.team} game. After every play against {mine.iloc[-1].opp}, we checked the score. The most it was ever down was {me.hole}."), step(f"Do that for all {int(me.games)} of its games and keep the biggest number. That’s still {me.hole}."), step(f"Then do the same for every other {conf} team.", end=True)]) | dict(look="holes")


def in_front(D):
    """One conference, and how many of a game's 40 minutes each team spends ahead."""
    if not D.live or D.games < 8: return
    p = con.execute(f"SELECT game_id, period, secs_left, home_id, away_id, home_score - away_score m FROM plays WHERE season = {D.S} AND home_score IS NOT NULL AND secs_left IS NOT NULL ORDER BY game_id, play_no").df()
    p["at"] = np.where(p.period < 3, 2400 - p.secs_left, 2400 + 300 * (p.period - 2) - p.secs_left); p["at"] = p.groupby("game_id")["at"].cummax(); p["end"] = 2400 + 300 * (p.groupby("game_id").period.transform("max") - 2).clip(lower=0)
    p["t"] = (p.groupby("game_id")["at"].shift(-1).fillna(p.end) - p["at"]).clip(lower=0)  # each score stands until the next play
    side = lambda who, sign: p.assign(team_id=p[who], ahead=p.t * (sign * p.m > 0), behind=p.t * (sign * p.m < 0)).groupby(["game_id", "team_id"]).agg(ahead=("ahead", "sum"), behind=("behind", "sum"), end=("end", "first"))
    G, W = holes(D); G = G.merge(pd.concat([side("home_id", 1), side("away_id", -1)]).reset_index(), on=["game_id", "team_id"], how="left")
    N = W.join(G.groupby("team_id")[["ahead", "behind", "end"]].sum()); N = N[(N.have >= N.games - 1) & (N.end > 0)].copy()
    for c in ("ahead", "behind"): N[c + "40"] = 40 * N[c] / N.end
    for conf, T in N.groupby("conf"):
        T = T.sort_values("ahead40", ascending=False); me, i = T.iloc[0], int(T.index[0]); mine = G[G.team_id == i]; w, l = int(mine.won.sum()), int((~mine.won).sum())
        if not 8 <= len(T) <= 18 or len(T) < (W.conf == conf).sum() or me.have < me.games or w < .7 * (w + l) or round(me.ahead40) <= round(T.ahead40.iloc[1]) or sum(D.buzz.get(int(k), 0) >= 7 for k in T.index) < 4: continue
        rank, few = int((N.ahead40 > me.ahead40).sum()) + 1, int((N.behind40 < me.behind40).sum()) + 1; low = mine[mine.hole == me.hole]; m = round(me.ahead40); shallow = (T.hole > me.hole).sum() == len(T) - 1; least = (W.hole < me.hole).sum() == 0
        spots = f"{'once' if len(low) == 1 else 'twice' if len(low) == 2 else f'{len(low)} times'}, against {listing([r.opp for r in low.itertuples()])}, and it won {'that game' if len(low) == 1 else 'both' if len(low) == 2 else 'all of them'}" if low.won.all() and len(low) < 4 else ""
        text = lines(f"On average, {me.team} is ahead for {m} of a game’s 40 minutes. That’s {'the most in the whole country' if rank == 1 else f'{ordinal_best(rank)} in the country' if rank <= 25 else f'the most in the {conf}'}, and it’s {wl(w, l)}.",
                     f"It’s only behind for about {round(me.behind40)} minutes a game{', the least in the country' if few == 1 else ''}. The rest of the time it’s tied." if few <= 10 else "",
                     f"The most it has been down all season is {me.hole}. That happened {spots}." if spots else "")
        R = N.sort_values("ahead40", ascending=False).head(12) if rank == 1 else T  # the best in the country gets compared with the country, not just its conference
        gone = sorted({r.team for X in (R, T) for r in X[X.have < X.games].itertuples()})
        g0 = mine.iloc[-1]; mins = lambda s: round(float(s) / 60, 1)
        yield idea("in front", i, f"{D.S}:{D.cut:%m}:{re.sub('[^a-z0-9]+', '-', conf.lower())}", 80 + 6 * (rank == 1) + 2 * (few == 1), f"{me.team} leads for {m} of every 40 minutes", text,
                   dict(type="rings", full=40, unit="min", d=int(rank == 1), head="The 12 teams that lead the most in the country" if rank == 1 else f"Every {conf} team", xlabel="Minutes ahead per 40 minutes, top 12 in the country" if rank == 1 else "Minutes ahead per 40 minutes", rows=[dict(label=r.team, v=round(float(r.ahead40), 1), id=int(r.Index), hi=int(r.Index == i), say=f"ahead {r.ahead40:.1f} minutes, behind {r.behind40:.1f}") for r in R.itertuples()]),
                   ["We went through the play-by-play of every game and timed how long each team was ahead, behind and tied.", "Then we turned it into minutes out of 40, so overtime games don’t count extra.", *(["A game with no play-by-play is left out of the minutes. " + ("These teams are" if len(gone) > 1 else "This team is") + f" missing one: {listing(gone)}."] if gone else []), "The second graph is the most points each team was ever behind by, overtime included."],
                   lambda T=T, N=N, conf=conf, i=i, mine=mine, me=me: [table(f"Every {conf} team", ["Team", "Minutes ahead", "Minutes tied", "Minutes behind", "Most points down", "Games timed"], [[r.team, round(float(r.ahead40), 1), round(40 - float(r.ahead40) - float(r.behind40), 1), round(float(r.behind40), 1), int(r.hole), int(r.have)] for r in T.itertuples()], hi=[0]),
                                                                table("The most in the country", ["Rank", "Team", "Minutes ahead", "Minutes behind", "Games timed"], [[n + 1, r.team, round(float(r.ahead40), 1), round(float(r.behind40), 1), int(r.have)] for n, r in enumerate(N.sort_values("ahead40", ascending=False).head(25).itertuples())], hi=[n for n, k in enumerate(N.sort_values("ahead40", ascending=False).head(25).index) if k == i]),
                                                                table(f"{poss(me.team)} games", ["Date", "Opponent", "Score", "Minutes ahead", "Minutes behind", "Most points down", "Box score"], [[f"{r.game_date:%b} {r.game_date.day}", r.opp, f"{'W' if r.won else 'L'} {r.pts}-{r.opp_pts}", mins(r.ahead), mins(r.behind), int(r.hole), box(r.game_id)] for r in mine.itertuples()])], "",
                   math=lambda me=me, g0=g0: [step(f"Take one game. Against {g0.opp}, {me.team} was ahead for {mins(g0.ahead)} minutes."), step(f"Do that for all {int(me.games)} games and add them up. {me.team} has been ahead for {mins(me.ahead)} of the {mins(me.end):g} minutes it has played."), step("Then turn that into a 40-minute game.", calc("{} ÷ {} × 40", mins(me.ahead), mins(me.end), to=float(me.ahead40), label="Minutes ahead"), end=True)]) \
            | dict(look="rings", more=[dict(title=f"{me.team} hasn’t been down by more than {me.hole} all season", chart=sunk(T, i, conf),
                                         text=lines(f"That’s the smallest number in {'the whole country' if least else f'the {conf}'}, and {me.team} is {wl(w, l)}.", f"It was down {me.hole} {spots}." if spots else ""))] if shallow else [])


def upset(D):
    """Every result this season against what the ratings say should have happened, and the biggest shock from the last week."""
    if not D.live or D.games < 6: return
    b, hc = D.base[D.S]; N = D.T[D.T.season == D.S].set_index("team_id"); order = N.net.rank(ascending=False)
    q = con.execute(f"SELECT game_id, game_date, team_id, team, opp_id, opp, pts, opp_pts, poss, CASE WHEN coalesce(neutral_site, false) THEN 0 WHEN home_away = 'home' THEN 1 ELSE -1 END h FROM g WHERE season = {D.S} AND d1_game AND won").df(); q = q[q.team_id.isin(N.index) & q.opp_id.isin(N.index)].copy()
    q["a"], q["b"] = N.net.loc[q.team_id].values, N.net.loc[q.opp_id].values; q["exp"] = (q.a - q.b + 2 * hc * q.h) * q.poss / 100; q["won_by"] = q.pts - q.opp_pts; q["rk"] = order.loc[q.opp_id].values; q = q.sort_values("exp").reset_index(drop=True)
    new = q[lately(D, q.game_date) & (q.exp < -6)]
    if len(q) < 300 or new.empty: return
    i = int((new.exp + new.rk / 25).idxmin()); me = q.loc[i]; gap = -round(float(me.exp)); rank = i + 1; same_size = q[q.exp.abs() >= -me.exp]; fav = int((same_size.exp > 0).sum()); n = len(same_size)  # a shock to a good team is a bigger story
    if gap < 8: return
    u = round(round(float(me.a), 1) - round(float(me.b), 1), 1); u2 = round(u + me.h * round(float(2 * hc), 1), 1)  # the rounded numbers people see
    big = set(q.index[:10]) | {i}; pts = [[round(r.exp, 1), int(r.won_by), f"{r.team} {r.pts}, {r.opp} {r.opp_pts}", STAR if r.Index == i else GRAY, int(r.Index == i), r.team] + ([int(r.team_id)] if r.Index in big else []) for r in q.itertuples()]
    where = {1: "at home", 0: "at a neutral site", -1: "on the road"}[int(me.h)]
    text = lines(f"{me.team} beat {me.opp} {me.pts}-{me.opp_pts} {where} on {day(me.game_date)}. {me.opp} should have won by about {gap}.", "That comes from how good both teams have been all season and where the game was played.", f"Teams favored by that much almost never lose. This season they’ve won {fav:,} of {n:,} games.", f"That makes it the {'biggest' if rank == 1 else nth(rank) + '-biggest'} upset of the season so far.")
    yield idea("upset", me.team_id, f"{D.S}:{me.game_id}", 91 - .5 * (rank - 1) - min(me.rk / 25, 8), f"{me.team} had no business beating {me.opp}" if gap >= 12 else f"{me.team} beating {me.opp} was a real upset", text, dict(type="dots", x=axis("Points the winner should have won by", q.exp, plus=True), y=axis("Points the winner did win by", [0, *q.won_by]), points=pts, corners=["Upsets", "The favorite won", None, None], cross=[0, 0]),
               ["Each team has a rating: how many points better than an average team it is over 100 possessions, adjusted for schedule.", "For every game between two D1 teams, we took the winner’s rating minus the loser’s, added the usual home-court edge, and turned it into points for that game. That’s what the winner should have won by. Below 0 means it should have lost.", "The ratings use every game so far, including this one.", RATING],
               lambda: [table("The biggest upsets this season", ["Rank", "Date", "Winner", "Loser", "Score", "Should have lost by", "Box score"], [[r.Index + 1, f"{r.game_date:%b} {r.game_date.day}", r.team, r.opp, f"{r.pts}-{r.opp_pts}", -r.exp, box(r.game_id)] for r in q[q.exp < 0].head(50).itertuples()], hi=[i] if i < 50 else [])], "Every game between two D1 teams this season. The logos are the biggest upsets.",
               math=lambda: [step("Start with the two ratings.", calc("{} − {}", round(float(me.a), 1), round(float(me.b), 1), plus=True, label=f"{me.team} − {me.opp}"))] + ([step(f"Home court has been worth {f1(hc)} points per 100 possessions to each side of the ball this season, so {f1(2 * hc)} in all.", calc("{} " + ("+" if me.h > 0 else "−") + " {}", u, round(float(2 * hc), 1), plus=True, label="With home court"))] if me.h else [])
                   + [step(f"Turn that into points. This game had about {me.poss:.0f} possessions, not 100.", calc("{} × {} ÷ 100", u2, round(float(me.poss), 1), plus=True, label="Should have won by")), step(f"Now every game this season where somebody was favored by that much or more.", calc("{} wins ÷ {} games × 100", fav, n, unit="%", label="The favorite won"), end=True)]) \
        | dict(look="shock", more=lambda: [margins(D, N.reset_index()[lambda T: T.team_id == me.team_id].iloc[0], f"{poss(me.team)} season so far")])


def chain(D):
    """A beat B, B beat C: the shortest path from the lowest-rated team to the best one."""
    if not D.live or D.S < 2027 or D.games < 6: return
    N = D.T[D.T.season == D.S].set_index("team_id").sort_values("net", ascending=False); order = N.index.tolist()
    q = con.execute(f"SELECT game_id, game_date, team_id, team, opp_id, opp, pts, opp_pts FROM g WHERE season = {D.S} AND d1_game AND won ORDER BY pts - opp_pts DESC, game_id").df(); q = q[q.team_id.isin(order) & q.opp_id.isin(order)]; lost = {k: list(v.itertuples()) for k, v in q.groupby("opp_id")}
    for top in order[:5]:  # an unbeaten team can't be in one
        nxt, dist, line = {}, {top: 0}, [top]
        for x in line:
            for r in lost.get(x, ()):
                if r.team_id not in dist: dist[r.team_id] = dist[x] + 1; nxt[r.team_id] = r; line.append(r.team_id)
        if len(dist) > .8 * len(order): break
    else: return
    low = next(k for k in reversed(order) if k in dist); path, k = [], low
    while k != top: path.append(nxt[k]); k = nxt[k].opp_id
    a, b = N.loc[low], N.loc[top]; ra, rb, n = order.index(low) + 1, order.index(top) + 1, len(path)
    if not 3 <= n <= 14 or ra < .9 * len(order): return
    text = lines(f"{a.team} is ranked {'last' if ra == len(order) else nth(ra)} out of {len(order)} teams by our numbers. {b.team} is {nth(rb)}. But you can get from one to the other just by following wins.", f"{a.team} is {record(a)} and {b.team} is {record(b)}. It takes a chain of {n} wins to connect them, and there’s no shorter way.", f"It works for almost anybody: {len(dist) - 1} of the other {len(order) - 1} teams have a path like this to {b.team}.")
    yield idea("chain", low, f"{D.S}:{D.cut:%m}:{top}", 90 - .5 * abs(n - 6), f"By this logic, {a.team} is better than {b.team}", text, dict(type="bars", rows=[dict(label=f"{r.team} beat {r.opp}", v=int(r.pts - r.opp_pts), hi=int(j == n - 1)) for j, r in enumerate(path)], lo=0, d=0, unit="", xlabel="Points they won by"),
               ["We drew a line from every winner to the team it beat, for every game between two D1 teams this season.", f"Then we looked for the lowest-rated team that can get to {b.team} by following those lines, and took the shortest way there.", "It doesn’t prove anything. It’s just fun."],
               lambda: [table("The chain", ["Game", "Date", "Winner", "Winner’s rank", "Loser", "Score", "Box score"], [[j + 1, f"{r.game_date:%b} {r.game_date.day}", r.team, order.index(r.team_id) + 1, r.opp, f"{r.pts}-{r.opp_pts}", box(r.game_id)] for j, r in enumerate(path)]), table(f"Steps to {b.team}, for every team", ["Rank in our ratings", "Team", "Wins in the chain"], [[j + 1, N.team[k], dist.get(k)] for j, k in enumerate(order) if k != top])], "",
               math=lambda: [step(f"Teams with a win over {b.team} are 1 step away. Teams that beat one of those are 2 steps away, and so on."), step(f"{a.team} is {n} steps away. Here’s how many teams have a path at all.", calc("{} ÷ {} other teams × 100", len(dist) - 1, len(order) - 1, unit="%", label=f"Can get to {b.team}"), end=True)]) | dict(look="chain", more=[])


def connection(D):
    """Who finds whom: the passer and scorer who have made the most baskets together."""
    if not D.live or D.S < 2027 or D.games < 6: return
    q = con.execute(f"""SELECT p.team_id, any_value(t.team) team, p.player_id, any_value(p.player) scorer, regexp_extract(p.text, '\\(([^()]+) assists?\\)', 1) passer, count(*) n, count(DISTINCT p.game_id) gm, count(*) FILTER (p.shot_value = 3) threes, count(*) FILTER (p.type = 'DunkShot') dunks, count(*) FILTER (p.type = 'LayUpShot') layups
        FROM plays p JOIN g t USING (game_id, team_id) WHERE p.season = {D.S} AND t.d1_game AND p.is_made_shot AND p.is_assisted GROUP BY 1, 3, 5""").df(); q = q[(q.passer != "") & q.scorer.notna()].sort_values(["n", "gm"], ascending=[False, True]).reset_index(drop=True)
    if len(q) < 2000: return
    me = q.iloc[0]; tie = int((q.n == me.n).sum()) > 1; his = q[(q.team_id == me.team_id) & (q.passer == me.passer)]; got = con.execute(f"SELECT count(*) FROM plays p JOIN g t USING (game_id, team_id) WHERE p.season = {D.S} AND t.d1_game AND p.is_made_shot AND p.team_id = {me.team_id} AND p.player_id = {me.player_id}").fetchone()[0]
    a, b = last_name(me.passer), last_name(me.scorer); a, b = (me.passer, me.scorer) if a == b else (a, b); kinds = [(me.threes, "threes"), (me.dunks, "dunks"), (me.layups, "layups")]; k = max(kinds); share = 100 * me.n / got
    text = lines(f"{me.passer} has passed to {me.scorer} for {int(me.n)} {me.team} baskets this season.", f"{'That’s tied for the most by any two teammates in D1' if tie else 'No other two teammates in D1 have teamed up for that many'}. {int(k[0])} of them were {k[1]}.", f"{b} has made {got} baskets in all, so {share:.1f}% of them came off a pass from {a}.")
    short = lambda r: f"{last_name(r.passer)} to {last_name(r.scorer)}, {r.team}"
    yield idea("duo", me.team_id, f"{D.S}:{me.team_id}:{me.player_id}", 88 - 3 * tie, f"Nobody finds a teammate like {a} finds {b}", text, dict(type="bars", rows=[dict(label=short(r), v=int(r.n), hi=int(j == 0)) for j, r in enumerate(q.head(10).itertuples())], lo=0, d=0, unit="", xlabel="Baskets one player set up for the other"),
               ["The play-by-play says who passed the ball on every assisted basket. We counted every pair of passer and scorer in games between D1 teams.", "Free throws aren’t counted, because nobody gets an assist on those."],
               lambda: [table("The best connections this season", ["Rank", "Passer", "Scorer", "Team", "Games", "Baskets", "Threes", "Dunks", "Layups"], [[int((q.n > r.n).sum()) + 1, r.passer, r.scorer, r.team, int(r.gm), int(r.n), int(r.threes), int(r.dunks), int(r.layups)] for r in q.head(100).itertuples()], hi=[0]), table(f"Everyone {me.passer} has set up", ["Scorer", "Baskets", "Threes", "Dunks", "Layups"], [[r.scorer, int(r.n), int(r.threes), int(r.dunks), int(r.layups)] for r in his.itertuples()], hi=[0])], "",
               math=lambda: [step(f"Count every basket {me.scorer} has made in D1 games. That’s {got}."), step(f"{me.passer} got the assist on {int(me.n)} of them.", calc("{} ÷ {} × 100", int(me.n), got, unit="%", label=f"{poss(b)} baskets that came from {a}"), end=True)]) \
        | dict(look="bars", more=[dict(title=f"Everyone {a} passes to", chart=dict(type="bars", rows=[dict(label=r.scorer, v=int(r.n), hi=int(j == 0)) for j, r in enumerate(his.head(8).itertuples())], lo=0, d=0, unit="", xlabel="Baskets he set up"))])


# What a team can be doing that it has never done before. For each: how to count it in a game, the axis, whether high or low is the news, the headline, the main line, and what to call it in a table.
PAST = {
    "boards": ("orb + drb - opp_orb - opp_drb", "Rebounds against its opponents", -1, "{team} forgot how to rebound", "{opps} are outrebounding {team} by {v} a game. At this point in {n} past seasons, {team} was always winning the boards.", "Rebound margin"),
    "steals": ("stl", "Steals a season", 1, "Hold on tight when you play {team}", "{team} is getting {v} steals a game. At this point in {n} past seasons, it was never above {edge}.", "Steals"),
    "threes": ("fg3a", "Threes taken a season", 1, "{team} has fallen in love with the three", "{team} is taking {v} threes a game. At this point in {n} past seasons, it was never above {edge}.", "Threes taken"),
    "winning by": ("pts - opp_pts", "Points ahead a season", 1, "{team} isn’t keeping many games close", "{team} is winning by {v} points a game. At this point in {n} past seasons, it was never above {edge}.", "Winning margin"),
    "free throws": ("fta", "Free throws a season", 1, "{team} basically lives at the free throw line", "{team} is taking {v} free throws a game. At this point in {n} past seasons, it was never above {edge}.", "Free throws taken")}
def on_the_boards(D, i, me):
    """The second graph for rebounding: who's doing it, one bar for every game."""
    q = con.execute(f"SELECT game_date, opp, opp_id, won, pts, opp_pts, orb + drb - opp_orb - opp_drb v FROM g WHERE season = {D.S} AND team_id = {int(i)} AND d1_game ORDER BY game_date, game_id").df()
    beat = q[q.v < 0].assign(size=lambda x: [D.buzz.get(int(t), 0) for t in x.opp_id]).sort_values("size"); small = beat.opp.iloc[0] if len(beat) else ""
    say = lambda r: (f"outrebounded by {-int(r.v)}" if r.v < 0 else f"{int(r.v)} more rebounds" if r.v > 0 else "even on the boards") + f", {'won' if r.won else 'lost'} {r.pts}-{r.opp_pts}"
    return dict(title=f"Even {small} pushed {me.team} around on the glass" if small else f"{poss(me.team)} rebounding in every game", chart=games(q, "Rebounds against each opponent", lambda r: r.v, say, lambda r: r.v < 0, plus=True))
def then_and_now(D):
    """One team next to its own past: something it's doing this season that it hasn't done at this point in any season we have.
    A season that started late isn't on the graph, but it still can't have beaten this one, or "in 20 years" wouldn't be true."""
    if not D.live or D.games < 8: return
    years = sorted(int(s) for s in D.T.season.unique()); names = D.T[D.T.season == D.S].set_index("team_id")
    cols = ", ".join(f'avg({v[0]}) "{k}"' for k, v in PAST.items())
    A = con.execute(f"SELECT season, team_id, count(*) n, {cols}, avg(opp_orb) back, sum((orb + drb < opp_orb + opp_drb)::INT) lost FROM g WHERE d1_game GROUP BY 1, 2 ORDER BY season, team_id").df(); late = A[~A.season.isin(years) & (A.season < D.S) & (A.n >= 3)]; A = A[A.season.isin(years) & (A.n >= 6)]
    for what, (_, label, way, title, main, short) in PAST.items():
        usual = A.groupby("season")[what].transform("mean"); spread = float((A[what] - usual).std()); now = A[A.season == D.S].set_index("team_id")[what]
        for i, v in now.items():
            if i not in names.index or D.buzz.get(int(i), 0) < 6: continue
            H = A[(A.team_id == i) & (A.season < D.S)].set_index("season"); past = H[what]
            if len(past) < 15 or len(past) < len(years) - 2: continue
            edge = float(past.max() if way > 0 else past.min()); beyond = way * (float(v) - edge) / spread
            if beyond < .5 or (what == "boards" and not (v < 0 < edge)): continue
            if (way * late[late.team_id == i][what] >= way * v).any(): continue
            me, mine = names.loc[i], A[(A.season == D.S) & (A.team_id == i)].iloc[0]; rank = int((way * now > way * v).sum()) + 1; last = A[A.season == D.S - 1].set_index("team_id")[what]; place = lambda s, k: int((s > s[k]).sum()) + 1
            if what == "boards":
                before = A[(A.season == D.S - 1) & (A.team_id == i)]; was = int(before.lost.iloc[0]) if len(before) else 0
                R = con.execute(f"SELECT season, player_id, sum(orb + drb) * 1.0 / count(*) r FROM player_games WHERE team_id = {int(i)} AND season IN ({D.S - 1}, {D.S}) AND minutes > 0 GROUP BY 1, 2 HAVING count(*) >= CASE season WHEN {D.S} THEN 5 ELSE 10 END ORDER BY r DESC").df()
                old, new = R[R.season == D.S - 1].head(2), R[R.season == D.S]; gone = len(old) == 2 and not con.execute(f"SELECT count(*) FROM player_games WHERE season = {D.S} AND team_id = {int(i)} AND minutes > 0 AND player_id IN ({', '.join(str(int(p)) for p in old.player_id)})").fetchone()[0]
                league = con.execute(f"SELECT team_id, 100.0 * sum(opp_orb) / sum(drb + opp_orb) v FROM g WHERE season = {D.S} AND d1_game GROUP BY 1").df().set_index("team_id").v; league = league[[t for t in league.index if t in names.index and names.conf[t] == me.conf]]
                more = [f"Its top two rebounders from last season are gone. They averaged {f1(old.r.sum())} a game between them. Nobody on this year’s team is above {f1(new.r.max())}." if gone and len(new) and new.r.max() < old.r.min() else "",
                        f"When opponents miss, they get the ball right back {league[i]:.0f}% of the time. That’s the highest in the {me.conf}." if len(league) >= 8 and league.idxmax() == i else f"That’s {nth(place(now, i))} in the country in rebound margin." + (f" At this point last season it was {nth(place(last, i))}." if i in last.index else ""),
                        f"{me.team} has been outrebounded in {int(mine.lost)} of its {int(mine.n)} games. At this point last season, that had happened {'once' if was == 1 else 'twice' if was == 2 else f'{was} times' if was else 'zero times'}." if len(before) and was < mine.lost else ""]
            else: more = [("That’s the most in the country." if rank == 1 else f"That’s {nth(rank)} in the country.") + (f" At this point last season it was {nth(place(last, i))}." if i in last.index else ""), f"It’s {wl(me.w, me.g - me.w)} so far."]
            text = lines(main.format(opps="Opponents", team=me.team, v=f1(abs(v)), n=len(past), edge=f1(edge)), *more); S = pd.concat([past, pd.Series({D.S: float(v)})])
            rows = [dict(label=yr(int(s)), year=f"{int(s) % 100:02d}", v=round(float(x), 1), show=f"{float(x):+.1f}".replace("-", "−") if what in ("boards", "winning by") else f1(x), hi=int(s == D.S)) for s, x in S.items()]; lo, hi = min(0, float(S.min())), max(0, float(S.max())); games = con.execute(f"SELECT game_date, opp, won, pts, opp_pts, {PAST[what][0]} v, game_id FROM g WHERE season = {D.S} AND team_id = {int(i)} AND d1_game ORDER BY game_date").df()
            yield idea("then and now", int(i), f"{D.S}:{D.cut:%m}:{what}:{int(i)}", 82 + min(8, 4 * beyond), title.format(team=me.team), text,
                       dict(type="cols", years=1, rows=rows, x=dict(label="Season by season"), y=dict(label=label, lo=round(lo * 1.3 - (.22 * (hi - lo) if lo < 0 else 0), 1), hi=round(hi * 1.08, 1), plus=what in ("boards", "winning by"))),
                       [f"Each season is counted through {D.cut:%B} {D.cut.day}, so they’re all at the same point.", "Only games against D1 teams count.", f"Our games go back to {yr(years[0])}." + D.gap],
                       lambda S=S, A=A, i=i, short=short, me=me, games=games: [table(f"{me.team} by season", ["Season", "Games", short], [[yr(int(s)), int(A[(A.season == s) & (A.team_id == i)].n.iloc[0]), round(float(x), 1)] for s, x in S[::-1].items()], hi=[0]),
                                                                             table(f"Every {me.team} game this season", ["Date", "Opponent", "Result", short, "Box score"], [[f"{r.game_date:%b} {r.game_date.day}", r.opp, f"{'W' if r.won else 'L'} {r.pts}-{r.opp_pts}", int(r.v), box(r.game_id)] for r in games.itertuples()])], "",
                       math=lambda games=games, v=v, short=short, me=me, past=past, edge=edge: [step(f"Add up {me.team}’s number in all {len(games)} of its games this season, then split it by game.", calc("{} ÷ {} games", int(games.v.sum()), len(games), to=float(v), label=f"{short} per game")),
                                                                                             step(f"Do the same for {len(past)} past seasons, stopping at the same date. The closest one was {f1(edge)}.", end=True)]) | dict(look="seasons") | (dict(tweet="\n\n".join([
                           f"{me.team} pretty much always wins the boards. Not this year.",
                           f"Opponents get {f1(-v).removesuffix('.0')} more rebounds a game. At this point in {len(past)} past seasons, {me.team} was always ahead.",
                           f"It’s been outrebounded in {int(mine.lost)} of its {int(mine.n)} games."]),
                           more=lambda i=i, me=me: [on_the_boards(D, i, me)]) if what == "boards" else {})


# Point guards people know, in the order they get a photo when room is tight: Cadeau, Boozer, Kinney, Demary, Mobley, DeGourville, Burton, Ellis, Brown. This season only.
KNOWN = [4869764, 5041937, 5144479, 5054083, 5060708, 4873147, 5101623, 5214635, 5177233]
ALWAYS = [5221322]  # Jake West
def point_guards(D):
    """Every point guard on one map: what he scores, and what his teammates score off his passes. The top ones, and others with room around them, are photos."""
    if not D.live or D.games < 8: return
    letters = lambda s: re.sub(r"[^a-z]", "", re.sub(r"\b(jr|sr|ii|iii|iv|v)\b", "", unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()))
    b = con.execute(f"SELECT p.game_id, p.team_id, p.player_id, p.player, p.pos, p.pts, p.ast, p.opp, p.game_date FROM player_games p JOIN g USING (game_id, team_id) WHERE p.season = {D.S} AND p.minutes > 0").df(); b["who"] = b.player.map(letters)
    a = con.execute(f"SELECT game_id, team_id, text, shot_value v FROM plays WHERE season = {D.S} AND is_made_shot AND is_field_goal AND text ILIKE '%assist%'").df(); a["who"] = a.text.str.extract(r"\((.+?) assists?\)")[0].map(letters)  # the play-by-play says who made the pass, and what the shot was worth
    b = b.merge(a.groupby(["game_id", "team_id", "who"]).agg(off=("v", "sum"), found=("v", "size")).reset_index(), on=["game_id", "team_id", "who"], how="left").fillna({"off": 0, "found": 0})
    P = b.groupby("player_id").agg(player=("player", "last"), team_id=("team_id", "last"), pos=("pos", "last"), gm=("pts", "size"), own=("pts", "mean"), passes=("off", "mean"), ast=("ast", "mean"), n=("ast", "sum"), found=("found", "sum"), offs=("off", "sum"), pts=("pts", "sum"))
    P = P.join(D.T[D.T.season == D.S].set_index("team_id")[["team", "conf", "ppg", "g"]], on="team_id"); P = P[P.gm >= .6 * P.g].copy(); P["all"] = P.own + P.passes; P["share"] = 100 * P["all"] / P.ppg; lead = P.groupby("team_id").ast.transform("max")
    Q = P[P.pos.isin(["G", "PG"]) & (P.ast == lead) & (P.found >= .8 * P.n)].sort_values("ast").groupby("team_id").tail(1).sort_values("all", ascending=False)
    if len(Q) < 200: return
    photo = np.array([(PHOTOS / f"{int(k)}.webp").exists() for k in Q.index]); five = Q.conf.isin(["Big Ten", "SEC", "ACC", "Big 12", "Big East"]).to_numpy(); n = np.arange(len(Q)); top = photo & ((n < 3) | (n < 10) & five | Q.index.isin(ALWAYS)); big = photo & ~top & five
    if not photo[0]: return
    known = Q.index.isin(KNOWN) & big; big = big & ~known
    Q = pd.concat([Q[top], Q[known].loc[[k for k in KNOWN if k in Q[known].index]], Q[big], Q[~top & ~known & ~big]]); face = np.arange(len(Q)) < (top | known | (big & (not known.any()))).sum()  # who gets a photo: the top three, anyone else in the top ten from a big conference, then names people know
    me, i = Q.iloc[0], int(Q.index[0]); rank = int((P["all"] > me["all"]).sum()) + 1; most = P.share.idxmax(); him = P.loc[most]; dimes = int((P.ast > me.ast).sum()) + 1
    text = lines(f"{me.player} scores {me.own:.0f} points a game for {me.team}, and his teammates score {me.passes:.0f} more off his passes. That’s {me['all']:.0f} points he creates, {'the most' if rank == 1 else f'the {nth(rank)}-most'} of any player in the country.",
                 f"He creates {me.share:.0f}% of {poss(me.team)} points." + (f" His {me.ast:.1f} assists a game are also the most in the country." if dimes == 1 else ""),
                 f"{him.player} has the highest share in the country. He creates {him.share:.0f}% of {poss(him.team)} points." if most != i else "")
    lo, hi = min(Q.own.min(), Q.passes.min()), max(Q.own.max(), Q.passes.max()); game = b[b.player_id == i].iloc[-1]; short = lambda s: last_name(re.sub(r",? (Jr\.?|Sr\.?|II|III|IV|V)$", "", s))
    yield idea("point guards", i, f"{D.S}:{D.cut:%m}:map", 86 + 4 * (rank == 1), f"{me.player} creates {me['all']:.0f} points a game", text,
               dict(type="faces", head="Points created by every point guard", ends10=[round(float(v), 2) for v in Q["all"].quantile([.1, .9])], must=int(top.sum()), sides=["Sets up more than he scores", "Scores more than he sets up"], x=dict(label="Points he scores", lo=round(Q.own.min() - 1, 1), hi=round(Q.own.max() + 1.2, 1)), y=dict(label="Points off his passes", lo=round(Q.passes.min() - 1.5, 1), hi=round(Q.passes.max() + 2.6, 1)),
                    points=[dict(x=round(float(r.own), 2), y=round(float(r.passes), 2), say=f"{r.player}, {r.team}: scores {r.own:.1f}, passes lead to {r.passes:.1f}", **(dict(name=short(r.player), face=int(r.Index), id=int(r.team_id), hi=int(r.Index == i)) if yes else {})) for r, yes in zip(Q.itertuples(), face)]),
               ["A point guard here is the guard who leads his team in assists. That gives us one for almost every team.", "Points created means the points he scores plus the points teammates score off his passes. The shaded corners are the top 10% and bottom 10% of all these point guards in that total.", "Photos go to the three who create the most, the rest of the top 10 who play in the biggest conferences, and some other well-known players. Everyone else is a dot. Some photos are moved over a little so they don’t cover each other. Point at one, or tap it, for his exact numbers.", "The play-by-play says who made the pass on every assisted basket, so we know if each one was worth 2 or 3.", "Free throws don’t count for the passer, because nobody gets an assist on those."],
               lambda: [table("Every point guard", ["Player", "Team", "Games", "Points he scores", "Points off his passes", "Together", "Share of team’s points %"], [[r.player, r.team, int(r.gm), round(r.own, 1), round(r.passes, 1), round(r.own + r.passes, 1), round(r.share, 1)] for r in Q.sort_values("all", ascending=False).itertuples()], hi=[0]),
                        table("Every player in the country", ["Rank", "Player", "Team", "Points he scores", "Points off his passes", "Together", "Share of team’s points %"], [[n + 1, r.player, r.team, round(r.own, 1), round(r.passes, 1), round(r.own + r.passes, 1), round(r.share, 1)] for n, r in enumerate(P.sort_values("all", ascending=False).head(50).itertuples())], hi=[rank - 1]),
                        table(f"{poss(me.player)} games", ["Date", "Opponent", "Points", "Assists", "Points off his passes", "Box score"], [[f"{r.game_date:%b} {r.game_date.day}", r.opp, int(r.pts), int(r.ast), int(r.off), box(r.game_id)] for r in b[b.player_id == i].sort_values("game_date").itertuples()])],
               "",
               math=lambda: [step(f"Take {poss(me.player)} points.", calc("{} ÷ {} games", int(me.pts), int(me.gm), to=float(me.own), label="Points he scores")), step("Then add up what every basket he passed for was worth.", calc("{} ÷ {} games", int(me.offs), int(me.gm), to=float(me.passes), label="Points off his passes")), step("Put them together.", calc("{} + {}", float(me.own), float(me.passes), to=float(me["all"]), label="Points he creates"), end=True)]) \
        | dict(look="faces", tweet="\n\n".join([
            f"Nobody in the country creates more points for their team than {me.player}{'' if me.player.endswith('.') else '.'}" if rank == 1 else f"{me.player} creates {me['all']:.0f} points a game, the {nth(rank)}-most in the country.",
            f"He scores {me.own:.0f} a game, and his teammates score {me.passes:.0f} more off his passes.",
            *[f"And {r.player} scores or assists on {r.share:.0f}% of {poss(r.team)} points, the {'' if n == 1 else nth(n) + '-'}biggest share of any player." for k in ALWAYS if k in P.index and k != i for r, n in [(P.loc[k], int((P.share > P.share[k]).sum()) + 1)]]]))


def sixth_man(D):
    """The best player who never starts."""
    if not D.live or D.games < 6: return
    P = D.P[D.P.season == D.S]; s = con.execute(f"SELECT p.player_id, sum(p.starter::INT) st FROM player_games p JOIN g USING (game_id, team_id) WHERE p.season = {D.S} AND p.minutes > 0 GROUP BY 1").df(); P = P.merge(s, on="player_id").sort_values("score", ascending=False); B, U = P[P.st == 0].reset_index(drop=True), P[P.st >= .5 * P.g]
    if len(B) < 10 or len(U) < 200: return
    me = B.iloc[0]; beat = 100 * float((U.score < me.score).mean()); line = [f"{f1(me[c])} {w}" for c, w, least in (("pts_g", "points", 0), ("reb_g", "rebounds", 5), ("ast_g", "assists", 3), ("stl_g", "steals", 2), ("blk_g", "blocks", 1.5)) if me[c] >= least]
    text = lines(f"{me.player} of {me.team} has come off the bench in all {int(me.g)} of his games. He still averages {listing(line)} in {me.mpg:.0f} minutes.", f"{SCORE_SAYS} He averages {f1(me.score)}, which is better than {min(round(beat), 99)}% of the players who do start.")
    yield idea("bench", me.player_id, f"{D.S}:{me.player_id}", 80 + min(max(beat - 75, 0) / 25 * 8, 8), f"The best player who never starts is {me.player}", text, dict(type="bars", rows=[dict(label=f"{r.player}, {r.team}", v=round(r.score, 1), hi=int(j == 0)) for j, r in enumerate(B.head(10).itertuples())] + [dict(label="Average starter", v=round(float(U.score.mean()), 1), hi=0)], lo=0, d=1, unit="", xlabel="Game Score: the whole box score in one number (10 is solid, 20 is star level)"),
               ["We took every player who gets 20 minutes a game and split them into two groups: the ones who haven’t started a game, and the ones who start at least half the time.", "Game Score = points + 0.4 × field goals made − 0.7 × field goals tried − 0.4 × free throws missed + 0.7 × offensive rebounds + 0.3 × defensive rebounds + steals + 0.7 × assists + 0.7 × blocks − 0.4 × fouls − turnovers.", "It doesn’t adjust for how good the opponents are."],
               lambda: [table("The best players who haven’t started a game", ["Rank", "Player", "Team", "Games", "Minutes", "Pts", "Reb", "Ast", "Game Score"], [[j + 1, r.player, r.team, int(r.g), r.mpg, r.pts_g, r.reb_g, r.ast_g, r.score] for j, r in enumerate(B.head(50).itertuples())], hi=[0]), player_games(D, me)], "Everyone here plays at least 20 minutes a game.",
               math=lambda: [step(f"Here’s {poss(me.player)} whole season so far. Good things add, bad things subtract.", score_line(me.rename(dict(pf="fouls")))), step(f"Divide by his {int(me.g)} games.", calc("{} ÷ {} games", round(float(me.score * me.g), 1), int(me.g), to=me.score, label="Game Score")), step(f"Now line him up with the {len(U):,} players who start at least half the time.", calc("{} below him ÷ {} starters × 100", int((U.score < me.score).sum()), len(U), unit="%", label="Starters he beats"), end=True)]) | dict(look="bars", more=lambda: [his_games(D, me, "score", "", f"Every game {last_name(me.player)} has come off the bench")])


def three_luck(D):
    """Opponents making or missing threes is mostly luck, so it tells you who is due for a change."""
    if not D.live or D.games < 6: return
    p = f"100.0 * sum(opp_fg3m) FILTER (%s) / sum(opp_fg3a) FILTER (%s)"; e = cut_sql(D, "t")
    H = con.execute(f"SELECT t.season, t.team_id, {p % (e, e)} a, {p % (f'NOT ({e})', f'NOT ({e})')} b, sum(opp_fg3a) FILTER ({e}) na, sum(opp_fg3a) FILTER (NOT ({e})) nb FROM team_games t JOIN games x USING (game_id) WHERE t.season BETWEEN {D.S - 5} AND {D.S - 1} AND t.d1_game AND NOT x.ncaa_tourney GROUP BY 1, 2").df().query("na >= 100 and nb >= 200").dropna()
    q = con.execute(f"SELECT team_id, sum(opp_fg3m) m, sum(opp_fg3a) n, count(*) gm, 100.0 * sum(opp_fg3m) / sum(opp_fg3a) p FROM g WHERE season = {D.S} AND d1_game GROUP BY 1").df(); X = D.T[D.T.season == D.S].drop(columns="g").merge(q, on="team_id")
    if len(H) < 800 or len(X) < 200: return
    avg = 100 * X.m.sum() / X.n.sum(); keep = float(np.polyfit(H.a, H.b, 1)[0]); good = X.sort_values("net", ascending=False).head(50); i = (good.p - avg).abs().idxmax(); me = X.loc[i]; cold = me.p < avg; rank = int(((X.p < me.p) if cold else (X.p > me.p)).sum()) + 1; off, per = round(abs(round(float(avg), 1) - round(float(me.p), 1)), 1), round(float(me.n / me.gm), 1); pts = round(3 * off * per / 100, 1)
    if rank > 40 or keep > .4: return
    word = "lowest" if cold else "highest"; mean = H.groupby("season")[["a", "b"]].transform("mean"); da, db = H.a - mean.a, H.b - mean.b; grp = pd.qcut(da, 5, labels=False); names = ["Opponents were ice cold", "Cold", "About normal", "Hot", "Opponents couldn’t miss"]; w = lambda v: f"{v:+.1f}".replace("-", "−")
    rows = [dict(label=names[k], a=round(float(da[grp == k].mean()), 1), b=round(float(db[grp == k].mean()), 1)) for k in range(5)]; v = [r[s] for r in rows for s in "ab"]
    text = lines(f"Teams are making {'only ' if cold else ''}{f1(me.p)}% of their threes against {me.team}. The average is {f1(avg)}%.", f"That’s the {'' if rank == 1 else nth(rank) + '-'}{word} in the country, and it’s {'saving' if cold else 'costing'} {me.team} about {f1(pts)} points a game.",
        f"Most of that is luck, because a defense can’t do much about a three once it’s in the air. In the last five seasons, a team that was {f1(off)} percentage points {'below' if cold else 'above'} average at this point was only about {f1(off * keep)} {'below' if cold else 'above'} the rest of the way.")
    yield idea("luck", me.team_id, f"three:{D.S}:{D.cut:%m}:{me.team_id}", 87 - min(rank - 1, 20) * .4, f"Nobody can hit a three against {me.team}. That won’t last" if cold else f"Everybody is hitting threes against {me.team}. That won’t last", text, dict(type="dots", x=axis("Three-point % by opponents", X.p, "%"), y=axis("Points better than an average team, per 100 possessions", X.net, plus=True), points=logos(D, X, "p", "net", [me.team_id], lambda r: f"{r.team}: opponents are {int(r.m)} of {int(r.n)} from three ({r.p:.1f}%)")),
               ["We added up every three taken against each team in games between D1 teams.", f"To see if it lasts, we took {len(H):,} teams from the last five seasons, split each season at this same date, and compared the threes their opponents made before and after.", "A defense can control how many threes it gives up. Whether they go in is mostly up to the shooter.", RATING],
               lambda: [table("Threes by opponents this season", ["Rank", "Team", "Games", "Made", "Tried", "Three-point % by opponents"], [[j + 1, r.team, int(r.gm), int(r.m), int(r.n), r.p] for j, r in enumerate(X.sort_values("p", ascending=bool(cold)).itertuples())], hi=[rank - 1])], "",
               math=lambda: [step(f"Threes made against {me.team}, divided by threes tried.", calc("{} ÷ {} × 100", int(me.m), int(me.n), unit="%", label=me.team)), step("The same for all of D1.", calc("{} ÷ {} × 100", int(X.m.sum()), int(X.n.sum()), unit="%", label="Average")), step("How many points a game is that? Take the gap, times the threes tried per game, times 3.", calc("{} × {} threes × 3 ÷ 100", off, per, to=pts, label="Points a game"), end=True)]) \
        | dict(look="logos", proof=split_proof("Does it last?", H, "Three-point % by opponents, up to this date", "Three-point % by opponents, rest of the season", "how well their opponents shot threes", "%"), more=[dict(title="It almost never lasts", chart=dict(type="pairs", names=["Up to this date", "The rest of the season"], rows=[r | dict(ta=w(r["a"]), tb=w(r["b"])) for r in rows], lo=round(min(v) * 1.12, 1), hi=round(max(v) * 1.12, 1), xlabel="Opponents’ three-point % compared with average, past seasons"))])


def no_star(D):
    """A very good team whose points come from everywhere."""
    if not D.live or D.games < 6: return
    q = con.execute(f"SELECT p.team_id, p.player_id, any_value(p.player) player, sum(p.pts) pts, count(*) gm FROM player_games p JOIN g USING (game_id, team_id) WHERE p.season = {D.S} AND p.minutes > 0 GROUP BY 1, 2").df(); q["share"] = 100 * q.pts / q.groupby("team_id").pts.transform("sum"); lead = q.sort_values("pts", ascending=False).drop_duplicates("team_id")
    X = D.T[D.T.season == D.S].merge(lead[["team_id", "player", "pts", "share", "gm"]], on="team_id").sort_values("share").reset_index(drop=True); good = X[X.net.rank(ascending=False) <= 25]
    if len(good) < 20: return
    me = good.iloc[0]; rank = int(good.index[0]) + 1; mine = q[q.team_id == me.team_id].sort_values("pts", ascending=False); mine = mine.assign(avg=mine.pts / mine.gm); team = X.net.rank(ascending=False)[good.index[0]]; ten = int((mine.avg >= 10).sum())
    count = dict(enumerate('Four Five Six Seven Eight'.split(), 4)).get(ten, ten)
    text = lines(f"{me.team} is the {best(int(team))} team in the country by our numbers, and its top scorer, {me.player}, has only {me.share:.1f}% of its points.", f"On the average team, the top scorer has {X.share.mean():.1f}%.", f"{count} different {me.team} players average 10 or more points." if ten >= 4 else "None of our other top 25 teams spread it out more.")
    yield idea("balance", me.team_id, f"{D.S}:{D.cut:%m}:{me.team_id}", 85 - min(rank - 1, 30) * .15, f"{me.team} doesn’t need a go-to scorer", text, dict(type="dots", x=axis("Share of the team’s points from its top scorer", X.share, "%"), y=axis("Points better than an average team, per 100 possessions", X.net, plus=True), points=logos(D, X, "share", "net", [me.team_id], lambda r: f"{r.team}: {r.player} has {r.share:.0f}% of the points")),
               ["We added up every player’s points this season and divided by the team’s total.", "The top scorer is whoever has the most points so far, even if he missed games.", RATING],
               lambda: [table("Who spreads it out the most", ["Rank", "Team", "Rating", "Top scorer", "His points", "Percent of the team’s points"], [[j + 1, r.team, r.net, r.player, int(r.pts), r.share] for j, r in enumerate(X.itertuples())], hi=[rank - 1]), table(f"Everyone on {me.team}", ["Player", "Games", "Points", "Points per game", "Percent of the team’s points"], [[r.player, int(r.gm), int(r.pts), r.avg, r.share] for r in mine.itertuples()], hi=[0])], "",
               math=lambda: [step(f"{poss(me.player)} points, divided by everything {me.team} has scored.", calc("{} ÷ {} × 100", int(me.pts), int(mine.pts.sum()), unit="%", label="His share")), step("Do that for the top scorer on every team and take the average.", calc("{} ÷ {} teams", round(float(X.share.sum()), 1), len(X), unit="%", label="Average team"), end=True)]) \
        | dict(look="logos", more=[dict(title=f"Where {poss(me.team)} points come from", chart=dict(type="bars", rows=[dict(label=r.player, v=round(r.avg, 1), hi=int(j == 0)) for j, r in enumerate(mine.head(10).itertuples())], lo=0, d=1, unit="", xlabel="Points per game"))])
