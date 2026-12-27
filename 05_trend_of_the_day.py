"""Trend of the day: look for the coolest thing in the numbers this morning and put it on the website.

    python 05_trend_of_the_day.py             pick today's trend (does nothing if today already has one)
    python 05_trend_of_the_day.py --redo      pick today's again
    python 05_trend_of_the_day.py --list      just show today's best candidates
    add --date 2026-02-01 to pretend it's another day

No AI is used here, so it's free to run. Each "finder" below looks for one kind of story and gives
every story a score. The best one wins, minus points if we did something similar lately.
Comparisons with past seasons use the SAME DATE in each season, so December is compared with December.
In the offseason, the finders look back at a random past season instead.

trends/days/      one file per day, plus index.json (this is how it remembers what it has shown)
trends/library/   ready-made trends from the big scan (04_find_trends.py), mixed in for variety
"""
import datetime as dt
import json
import shutil
import sys
import zlib
from pathlib import Path
from zoneinfo import ZoneInfo
import duckdb
import numpy as np
import pandas as pd
from ratings import rate

ROOT = Path(__file__).parent
DAYS, LIB, SITE = ROOT / "trends" / "days", ROOT / "trends" / "library", ROOT / "browser" / "data" / "trends"
con = duckdb.connect(str(ROOT / "cbb.duckdb"), read_only=True)
TODAY = dt.date.fromisoformat(sys.argv[sys.argv.index("--date") + 1]) if "--date" in sys.argv else dt.datetime.now(ZoneInfo("America/New_York")).date()
GRAY, BLUE, ORANGE = 0, 1, 2  # dot colors: background, today's subject, the comparison

yr = lambda s: f"{s - 1}-{s % 100:02d}"
nth = lambda n: f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"
def last_name(p):
    w = p.split(); return " ".join(w[-2:]) if w[-1] in ("Jr.", "Sr.", "II", "III", "IV", "V") and len(w) > 2 else w[-1]
best = lambda n: "best" if n == 1 else f"{nth(n)}-best"
f1 = lambda v: f"{v:.1f}"
poss = lambda name: name + ("’" if name.endswith("s") else "’s")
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
        R = []
        for s in ok:
            q = con.execute(f"SELECT team_id, opp_id, off_eff, CASE WHEN coalesce(neutral_site, false) THEN 0 WHEN home_away = 'home' THEN 1 ELSE -1 END h FROM g WHERE season = {s} AND d1_game").fetchnumpy()
            r, _ = rate(q["team_id"], q["opp_id"], q["h"], q["off_eff"]); o = np.array([(i, a, b) for i, (a, b) in r.items()])
            R.append(pd.DataFrame({"season": s, "team_id": o[:, 0].astype(int), "off": o[:, 1] - o[:, 1].mean(), "dfn": o[:, 2].mean() - o[:, 2]}))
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


def idea(kind, subject, key, cool, title, text, chart, links=(), note=""):
    return dict(id=f"{kind}:{key}", kind=kind, subject=str(subject), cool=round(float(cool), 1), title=title, text=text, chart=chart, links=list(links), note=note)
def axis(label, vals, unit="", pad=.06, zero=False):
    lo, hi = float(np.nanmin(vals)), float(np.nanmax(vals)); d = (hi - lo) * pad or 1
    return dict(label=label, lo=round(0 if zero else lo - d, 2), hi=round(hi + d, 2), unit=unit)
SEASONS = dict(label="Season", season=True)
team_link = lambda r: dict(text=f"{r.team}’s page", href=f"#t-{r.team_id}")
player_link = lambda r: dict(text=f"{r.player}’s page", href=f"#p-{r.player_id}")
FINISH = ["Missed", "First Four", "Round of 64", "Round of 32", "Sweet 16", "Elite 8", "Final Four", "Runner-up", "Champion"]
def after(finish):
    """In words: how did these past teams end up in March?"""
    f = [x for x in finish if isinstance(x, str)]; c = f.count("Champion"); ff = sum(x in FINISH[6:] for x in f)
    return f"Of the {len(f)} best before this, " + (f"{ff} made the Final Four and {c} won it all" if ff and c else f"{ff} made the Final Four, but none won it all" if ff else "none made the Final Four")
def finish_words(f): return {"Champion": "won the national title", "Runner-up": "lost in the title game", "Final Four": "made the Final Four", "Elite 8": "reached the Elite 8", "Sweet 16": "reached the Sweet 16", "Round of 32": "won a round in March Madness", "Round of 64": "lost in the first round of March Madness", "First Four": "went out in the First Four", "Missed": "missed March Madness"}.get(f)


# ---------- the finders ----------
TEAM_STATS = {  # column: (superlative phrase, value phrase, axis label, high is the story?, base score)
    "net": ("", "{v} points better than an average team per 100 possessions, adjusted for schedule", "Points better than average per 100 possessions", 1, 12), "off": ("offensive", "scoring {v} more points per 100 possessions than an average team, adjusted for schedule", "Offense: points above average per 100 possessions", 1, 10),
    "dfn": ("defensive", "allowing {v} fewer points per 100 possessions than an average team, adjusted for schedule", "Defense: points better than average per 100 possessions", 1, 10), "margin": ("blowout", "winning by {v} points a game", "Average scoring margin", 1, 4),
    "fg3m": ("three-point", "making {v} threes a game", "Threes made per game", 1, 4), "orb": ("offensive rebounding", "grabbing {v}% of its own misses", "Share of own misses rebounded (%)", 1, 4), "forced": ("turnover-forcing", "forcing turnovers on {v}% of possessions", "Turnovers forced per 100 possessions", 1, 3),
    "fg2": ("two-point shooting", "making {v}% of its twos", "Two-point percentage", 1, 3), "fg3": ("three-point shooting", "making {v}% of its threes", "Three-point percentage", 1, 3), "ast": ("passing", "piling up {v} assists a game", "Assists per game", 1, 3), "blk": ("shot-blocking", "blocking {v} shots a game", "Blocks per game", 1, 3)}
def team_records(D):
    for c, (name, phrase, lab, _, base) in TEAM_STATS.items():
        A = D.T.sort_values(c, ascending=False).reset_index(drop=True); i = A.index[A.season == D.S][0]; me, rank = A.loc[i], i + 1
        if rank > 12: continue
        others = A[A.index != i]; top = others.iloc[0]; past = others[others.finish.notna() & (others.season != D.S)].head(10)
        gap = (me[c] - top[c]) / A[c].std() if rank == 1 else 0
        adj = name + " " if name else ""
        title = f"{me.team} is off to the {best(rank)} {adj}start since 2006" if D.early else f"{me.team} {'is having' if D.live else 'had'} the {best(rank)} {adj}season since 2006"
        if c == "margin":
            if rank > 1: continue
            title = f"Nobody since 2006 has blown teams out like {me.team}"
        text = f"{D.when[0].upper() + D.when[1:]}, {me.team} {'is' if D.live else 'was'} {phrase.format(v=f1(me[c]))}. " + (f"The old mark {'for this date ' if D.live else ''}was {f1(top[c])}, by {top.team} in {yr(top.season)}. " if rank == 1 and D.live else f"The {'next best' if rank == 1 else 'best'} {'by this date ' if D.live else ''}was {f1(top[c])}, by {top.team} in {yr(top.season)}. ")
        text += f"What usually comes next? {after(past.finish)}." if D.live else f"{me.team} {finish_words(me.finish)} that year." if finish_words(me.finish) else ""
        bg = A.groupby("season").head(12); show = {i: BLUE, others.index[0]: ORANGE}
        pts = [[int(r.season), round(r[c], 1), f"{r.team} {yr(r.season)}", show.get(j, GRAY), int(j in show)] for j, r in bg.iterrows()]
        yield idea("team record", me.team_id, f"{D.S}:{c}:{me.team_id}", 72 - 2.2 * (rank - 1) + base + min(gap * 12, 14), title, text, dict(type="dots", x=SEASONS, y=axis(lab, [p[1] for p in pts]), points=pts, legend=["Each season’s top 12 teams", me.team, "Best before this" if rank == 1 else "Best"]), [team_link(me)], f"Every season measured {'on the same date' if D.live else 'before the NCAA tournament'}." + D.gap)


PLAYER_STATS = {"pts_g": ("points", "scoring", 0), "reb_g": ("rebounds", "rebounding", 0), "ast_g": ("assists", "passing", 0), "stl_g": ("steals", "steals", -4), "blk_g": ("blocks", "shot-blocking", -2), "f3m_g": ("threes", "three-point", 0), "score": ("", "all-around", 6)}
def player_records(D):
    for c, (unit, name, base) in PLAYER_STATS.items():
        A = D.P.sort_values(c, ascending=False).reset_index(drop=True)
        for i in A.index[A.season == D.S][:2]:
            me, rank = A.loc[i], i + 1
            if rank > 40: break
            others = A[A.index != i]; top = others.iloc[0]; near = others[(others.season != D.S) & (others.player_id != me.player_id)].assign(d=lambda q: (q[c] - me[c]).abs()).nsmallest(3, "d")
            v = f"{f1(me[c])} {unit} a game" if unit else f"a {f1(me[c])} Game Score"
            title = f"{poss(me.player)} {f1(me[c])} {unit} a game {'is' if D.live else 'was'} the {best(rank)} {'start' if D.early else 'mark by this date' if D.live else 'season'} since 2006" if unit else f"{me.player} {'is having' if D.live else 'had'} the {best(rank)} all-around {'start' if D.early else 'season'} since 2006"
            text = f"{me.player} of {me.team} {'is averaging' if D.live else 'averaged'} {v} {D.when}. " + ("" if unit else "Game Score rolls the whole box score into one number: 10 is solid, 20 is star level. ")
            text += f"The names right around that on the list: {listing(f'{r.player} ({r.team}, {yr(r.season)})' for r in near.itertuples())}. " + (f"The record is {f1(top[c])} by {top.player} of {top.team} in {yr(top.season)}." if rank > 1 else f"The {'old' if D.live else 'next'} best was {f1(top[c])} by {top.player} in {yr(top.season)}.")
            bg = A.groupby("season").head(12); bg = pd.concat([bg, A.loc[[i]]]).drop_duplicates(["season", "player_id"]); show = {i: BLUE, others.index[0]: ORANGE}
            pts = [[int(r.season), round(r[c], 1), f"{r.player}, {r.team} {yr(r.season)}", show.get(j, GRAY), int(j in show)] for j, r in bg.iterrows()]
            yield idea("player record", me.player_id, f"{D.S}:{c}:{me.player_id}", 76 - .8 * (rank - 1) + base, title, text, dict(type="dots", x=SEASONS, y=axis((unit or "Game Score").capitalize() + (" per game" if unit else ""), [p[1] for p in pts]), points=pts, legend=["Each season’s top 12", me.player, "Best on the list"]), [player_link(me)], "Players at 20 or more minutes a game" + (", every season measured on the same date." if D.live else ", before the NCAA tournament.") + D.gap)


def champion_starts(D):
    if not D.live: return
    now, C = D.T[D.T.season == D.S], D.T[D.T.finish == "Champion"]; mid = C.net.median(); hot = now[now.net >= mid].sort_values("net", ascending=False)
    if len(hot) < 1: return
    names = hot.team.head(6).tolist(); n = len(hot); low = C.sort_values("net").iloc[0]
    text = f"The typical champion was already {f1(mid)} points better than an average team {D.when} (per 100 possessions, adjusted for schedule). This year {'one team is' if n == 1 else f'{n} teams are'} at or above that: {listing(names)}{f', plus {n - 6} more' if n > 6 else ''}. Slow starters aren’t dead, though: {low.team} was only {f1(low.net)} better at this point in {yr(low.season)} and still won it all."
    pts = [[round(r.off, 1), round(r.dfn, 1), f"{r.team}: {f1(r.net)} better than average", GRAY, 0] for r in now[now.net < mid].itertuples()] + [[round(r.off, 1), round(r.dfn, 1), f"{r.team} {yr(r.season)}, champion: {f1(r.net)}", ORANGE, 0] for r in C.itertuples()] + [[round(r.off, 1), round(r.dfn, 1), f"{r.team} now: {f1(r.net)}", BLUE, int(k < 5)] for k, r in enumerate(hot.itertuples())]
    for p in pts[-n:]: p.append(p[2].split(" now")[0])
    yield idea("champion check", "champions", f"{D.S}:{D.cut:%m}", 80, f"{n} team{'s' if n > 1 else ''} " + (f"{'have' if n > 1 else 'has'} started like a national champion" if D.early else f"{'look' if n > 1 else 'looks'} like a national champion"), text, dict(type="dots", x=axis("Offense: points above average per 100 possessions →", [p[0] for p in pts]), y=axis("Defense: points better than average →", [p[1] for p in pts]), points=pts, legend=["Everyone else this year", "Started like a champ" if D.early else "Looks like a champ", "Past champions, same date"]), [team_link(hot.iloc[0])], "Up and to the right is better at both.")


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
        close = f"The difference: {me.team} is {cw}-{cl} in games decided by 5 or less, and that kind of thing rarely keeps up. " if (cw - cl) * sign >= 3 else "That gap rarely lasts. "
        title = f"Don’t trust {poss(me.team)} {rec} record" if sign > 0 else f"{me.team} is way better than {rec}"
        text = f"{me.team} {'wins' if me.margin > 0 else 'loses'} by {f1(abs(me.margin))} points a game on average. Teams like that usually win about {np.polyval(b, me.margin):.0f}% of their games, but {me.team} has won {me.win:.0f}%. {close}{len(past)} past teams were in a similar spot on this date, and they won {past.rest.mean():.0f}% the rest of the way. Other teams with about the same record won {same.rest.mean():.0f}%."
        pts = [[round(r.margin, 1), round(r.win, 1), f"{r.team}: {int(r.w)}-{int(r.g - r.w)}, {r.margin:+.1f} a game", BLUE if r.team_id == me.team_id else GRAY, int(r.team_id == me.team_id)] for r in now.itertuples()]
        for p in pts:
            if p[4]: p.append(me.team)
        yield idea("luck", me.team_id, f"{D.S}:{word}:{me.team_id}", 70 + min(abs(me.luck) - 12, 12) * .6, title, text, dict(type="dots", x=axis("Average scoring margin", now.margin), y=axis("Games won", now.win, "%"), points=pts, trend=[round(b[0], 4), round(b[1], 2)], legend=["Every D1 team", me.team]), [team_link(me)], "The line shows the record you’d expect from the scoring margin.")


def twins(D):
    cols = {"pts_g": "Points", "reb_g": "Rebounds", "ast_g": "Assists", "stl_g": "Steals", "blk_g": "Blocks", "f3m_g": "Threes made", "tov_g": "Turnovers", "ts": "True shooting %"}; w = np.array([1.5, 1.2, 1.2, .8, .9, 1, .5, 1])
    A = D.P; Z = ((A[list(cols)] - A[list(cols)].mean()) / A[list(cols)].std()).values * w; pct = A[list(cols)].rank(pct=True) * 100; fin = D.T.set_index(["season", "team_id"]).finish
    star = A[(A.season == D.S)].sort_values("score", ascending=False).head(30); famous = ((A.season != D.S) & (A.score >= A.score.quantile(.97))).values
    for k, i in enumerate(star.index):
        me = A.loc[i]; d = np.sqrt(((Z - Z[i]) ** 2).sum(1)); d[~famous | (A.player_id == me.player_id).values] = 99; j = int(np.argmin(d)); o = A.loc[j]
        if d[j] > 1.6: continue
        end = finish_words(fin.get((o.season, o.team_id))); line = lambda r: f"{f1(r.pts_g)} points, {f1(r.reb_g)} rebounds and {f1(r.ast_g)} assists"
        text = f"We compared {me.player} ({me.team}) with every high-level season since 2006{' on the same date' if D.live else ''}. The closest match: {o.player}, {o.team}, {yr(o.season)}. {last_name(me.player)} {'is averaging' if D.live else 'averaged'} {line(me)}. {last_name(o.player)} was at {line(o)}." + (f" {o.team} {end} that year." if end else "")
        rows = [dict(label=n, a=round(pct.loc[i, c]), b=round(pct.loc[j, c]), ta=f1(me[c]), tb=f1(o[c])) for c, n in cols.items()]
        yield idea("twin", me.player_id, f"{D.S}:{me.player_id}", 80 - 6 * d[j] - .35 * k + (o.score - 17) * .8, f"{me.player} {'is playing' if D.live else 'played'} just like {o.player} in {yr(o.season)}", text, dict(type="pairs", names=[f"{me.player}, {yr(D.S)}", f"{o.player}, {yr(o.season)}"], rows=rows, lo=0, hi=100, xlabel="Percentile among rotation players since 2006 (100 is the most)"), [player_link(me), player_link(o)], "Actual per-game numbers are at the right.")


def hot_shooters(D):
    if not D.live or D.games < 8: return
    A = D.P[D.P.f3a >= 3.5 * D.games].copy(); full = con.execute("SELECT season, player_id, sum(fg3m) m3, sum(fg3a) a3 FROM player_games GROUP BY 1, 2").df(); A = A.merge(full, on=["season", "player_id"]); A["rest_a"] = A.a3 - A.f3a; A["rest"] = 100 * (A.m3 - A.f3m) / A.rest_a.clip(lower=1)
    now = A[A.season == D.S].sort_values("fg3", ascending=False)
    if now.empty: return
    me = now.iloc[0]; past = A[(A.season != D.S) & (A.fg3 >= max(me.fg3 - 5, 44)) & (A.rest_a >= 50)]
    if me.fg3 < 47 or len(past) < 15: return
    keep = (past.rest >= me.fg3).sum()
    text = f"{me.player} ({me.team}) is {int(me.f3m)} for {int(me.f3a)} from three {D.when}. Since 2006, {len(past)} other players were about that hot on this date with enough attempts. They averaged {past.fg3.mean():.0f}% to that point and {past.rest.mean():.0f}% the rest of the season. {'Not one' if keep == 0 else 'Only one' if keep == 1 else f'Just {keep}'} kept up a {me.fg3:.0f}% pace. {past.rest.mean():.0f}% is still a great shooter, just not magic."
    pts = [[round(r.fg3, 1), round(r.rest, 1), f"{r.player}, {r.team} {yr(r.season)}: {r.fg3:.0f}% then {r.rest:.0f}%", GRAY, 0] for r in past.itertuples()]
    yield idea("hot shooter", me.player_id, f"{D.S}:{me.player_id}", 75, f"{me.player} is hitting {me.fg3:.0f}% from three. Can it last?", text, dict(type="dots", x=axis(f"Three-point % {D.when}", [p[0] for p in pts] + [me.fg3], "%"), y=axis("Three-point % the rest of the season", [p[1] for p in pts] + [me.fg3], "%"), points=pts, trend=[1, 0], mark=dict(x=round(me.fg3, 1), text=me.player), legend=["Past hot starts"]), [player_link(me)], "Dots below the line cooled off. Dots above it got even hotter.")


def conferences(D):
    A = D.T[D.T.conf.notna()].groupby(["season", "conf"]).agg(net=("net", "mean"), n=("net", "size")).reset_index(); A = A[A.n >= 6]; now = A[A.season == D.S].sort_values("net", ascending=False)
    for k, me in enumerate(now.head(8).itertuples()):
        h = A[A.conf == me.conf]; rank = int((h.net > me.net).sum()) + 1; low = int((h.net < me.net).sum()) + 1; overall = int((A.net > me.net).sum()) + 1
        if len(h) < 12 or not (rank == 1 or low == 1 or (k == 0 and overall <= 3)): continue
        others = now[now.conf != me.conf].conf.head(4).tolist(); verb = "is" if D.live else "was"
        title = f"The {me.conf} {verb} the strongest {'conference anyone has been' if overall == 1 else 'it has been'} since 2006" if rank == 1 else f"The {me.conf} {verb} the weakest it has been since 2006" if low == 1 else f"The {me.conf} is on top again"
        text = f"The average {me.conf} team {verb} {f1(abs(me.net))} points {'better' if me.net > 0 else 'worse'} than an average D1 team per 100 possessions {D.when}, adjusted for schedule. That’s {'the best' if k == 0 else nth(k + 1) + '-best'} in the country {'this' if D.live else 'that'} season" + (f", and the {best(overall)} of any conference in any season we have" if overall <= 10 else "") + f". Its {'next highest' if rank == 1 else 'next lowest' if low == 1 else 'own best'} was {f1((h[h.season != D.S].net.min() if low == 1 else h[h.season != D.S].net.max()))} in {yr(int((h[h.season != D.S].sort_values('net').iloc[0] if low == 1 else h[h.season != D.S].sort_values('net').iloc[-1]).season))}."
        series = [dict(name=c, color=GRAY, pts=[[int(r.season), round(r.net, 1)] for r in A[A.conf == c].itertuples()]) for c in others] + [dict(name=me.conf, color=BLUE, pts=[[int(r.season), round(r.net, 1)] for r in h.itertuples()])]
        yield idea("conference", me.conf, f"{D.S}:{me.conf}", 66 + 8 * (overall <= 3) + 4 * (rank == 1) - 2 * k, title, text, dict(type="lines", x=SEASONS, y=axis("Points better than an average team", [p[1] for s in series for p in s["pts"]]), series=series), [], "Conferences change members over the years.")


def movers(D):
    F = LAST_YEAR(D); A = D.T[D.T.season == D.S].merge(F, on="team_id"); A["jump"] = A.net - A.before
    for sign in (1, -1):
        me = A.loc[(A.jump * sign).idxmax()]; r = int((A.net > me.net).sum()) + 1; rb = int((A.before > me.before).sum()) + 1
        if sign > 0 and r > 120 or sign < 0 and rb > 120: continue
        title = f"{me.team} {'has made' if D.live else 'made'} the biggest leap in the country" if sign > 0 else f"Nobody {'has fallen' if D.live else 'fell'} harder than {me.team}"
        text = f"Last season {me.team} finished {nth(rb)} in our ratings. {'Now it’s' if D.live else 'Then it was'} {nth(r)}. That’s a {'jump' if sign > 0 else 'drop'} of {f1(abs(me.jump))} points per 100 possessions, the biggest {'climb' if sign > 0 else 'fall'} of any team in D1 {D.when}."
        champ = con.execute(f"SELECT count(*) FROM results WHERE season = {D.S - 1} AND team_id = {me.team_id} AND ncaa_finish = 'Champion'").fetchone()[0]
        if champ and sign < 0: text = f"{me.team} won the national title last season. " + text
        pts = [[round(q.before, 1), round(q.net, 1), f"{q.team}: {q.before:+.1f} to {q.net:+.1f}", BLUE if q.team_id == me.team_id else GRAY, int(q.team_id == me.team_id)] for q in A.itertuples()]
        for p in pts:
            if p[4]: p.append(me.team)
        yield idea("mover", me.team_id, f"{D.S}:{sign}:{me.team_id}", (71 if sign > 0 else 68) + 8 * champ, title, text, dict(type="dots", x=axis(f"Rating at the end of {yr(D.S - 1)}", A.before), y=axis(f"Rating {D.when}", A.net), points=pts, trend=[1, 0], legend=["Every D1 team", me.team]), [team_link(me)], "Rating is points better than an average team per 100 possessions. Above the line means better than last year.")
def LAST_YEAR(D):
    q = con.execute(f"SELECT t.team_id, opp_id, off_eff, CASE WHEN coalesce(t.neutral_site, false) THEN 0 WHEN home_away = 'home' THEN 1 ELSE -1 END h FROM team_games t JOIN games x USING (game_id) WHERE t.season = {D.S - 1} AND t.d1_game AND NOT x.ncaa_tourney").fetchnumpy()
    r, _ = rate(q["team_id"], q["opp_id"], q["h"], q["off_eff"]); m = np.mean([a - b for a, b in r.values()]); return pd.DataFrame([(i, a - b - m) for i, (a, b) in r.items()], columns=["team_id", "before"])


SPORT = {"threes": ("Teams have never shot this many threes", "Teams have never shot so few threes", "{v}% of all shots are threes", "Share of shots that are threes", "%"), "fg3": ("Three-point shooting is the best it’s been", "Three-point shooting is the worst it’s been", "teams are making {v}% of their threes", "Three-point percentage", "%"),
         "fg2": ("Nobody has ever finished inside like this", "Two-point shooting is the worst it’s been", "teams are making {v}% of their twos", "Two-point percentage", "%"), "ft": ("The best free throw shooting on record", "The worst free throw shooting on record", "teams are making {v}% of their free throws", "Free throw percentage", "%"),
         "tov": ("Turnovers are at a 20-year high", "Nobody turns it over anymore", "teams lose the ball on {v}% of possessions", "Turnovers per 100 possessions", ""), "orb": ("Crashing the boards is back in a big way", "Offensive rebounding is dying", "teams grab {v}% of their own misses", "Share of own misses rebounded", "%"),
         "ftr": ("Everyone is living at the foul line", "Trips to the foul line are drying up", "teams shoot {v} free throws per 100 shots", "Free throws per 100 shots", ""), "ppg": ("Scoring is the highest it’s been", "Scoring is the lowest it’s been", "the average team scores {v} points a game", "Points per game", ""),
         "pace": ("The fastest college basketball in 20 years", "The slowest college basketball in 20 years", "teams get {v} possessions a game", "Possessions per game", ""), "ortg": ("Offenses have never been this good", "Offenses are the worst they’ve been", "teams score {v} points per 100 possessions", "Points per 100 possessions", ""),
         "assisted": ("The most team ball in 20 years", "Basketball has never been this one-on-one", "{v}% of baskets are assisted", "Share of baskets that are assisted", "%"), "stl": ("Pickpockets are everywhere", "Steals are disappearing", "the average team gets {v} steals a game", "Steals per game", "")}
def sport_wide(D):
    A = D.T.groupby("season")[list(SPORT)].mean()
    for c, (hi, lo, phrase, lab, unit) in SPORT.items():
        v = A[c]; me = v[D.S]; past = v.drop(D.S); up = me > past.max()
        if not (up or me < past.min()) or not D.live or f1(me) == f1(past.max() if up else past.min()): continue
        ref = past.max() if up else past.min(); when = past.idxmax() if up else past.idxmin(); far = past.min() if up else past.max(); fw = past.idxmin() if up else past.idxmax()
        text = f"{D.when[0].upper() + D.when[1:]}, {phrase.format(v=f1(me))}. That’s the {'highest' if up else 'lowest'} on this date in any season we have (the old {'high' if up else 'low'} was {f1(ref)} in {yr(when)}). The other extreme was {f1(far)} in {yr(fw)}."
        yield idea("whole sport", c, f"{D.S}:{c}", 67 + min(abs(me - ref) / past.std() * 6, 8), hi if up else lo, text, dict(type="lines", x=SEASONS, y=axis(lab, v, unit, pad=.15), series=[dict(name="D1 average", color=BLUE, pts=[[int(s), round(q, 1)] for s, q in v.items()])], callouts=[[int(D.S), f1(me) + unit], [int(fw), f1(far) + unit]]), [], "All D1 teams, every season measured on the same date.")


FINDERS = [team_records, player_records, champion_starts, lucky, twins, hot_shooters, conferences, movers, sport_wide]


def main():
    season = con.execute(f"SELECT max(season) FROM team_games WHERE game_date <= DATE '{TODAY}'").fetchone()[0]
    last, n = con.execute(f"SELECT max(game_date), count(*) / count(DISTINCT team_id) FROM team_games WHERE season = {season} AND game_date <= DATE '{TODAY}'").fetchone()
    live = n >= 6 and (TODAY - last).days <= 14 and last.month != 4
    if live: D = Data(season, last)
    else:  # offseason: look back at a random past season (the same one all day)
        done = con.execute("SELECT list(DISTINCT season ORDER BY season) FROM results WHERE ncaa_finish = 'Champion'").fetchone()[0]
        done = [s for s in done if s < season or last.month == 4 or (TODAY - last).days > 14]
        D = Data(int(np.random.default_rng(TODAY.toordinal()).choice([s for s in done if s > 2006])))
    found = [i for f in FINDERS for i in f(D)]
    if not D.live:  # looking back, so the title has to say which season
        for i in found:
            t = i["title"]; i["title"] = f"In {yr(D.S)}, " + (t[0].lower() + t[1:] if t.startswith(("The ", "Nobody ")) else t)
    I = found + [json.loads(p.read_text()) for p in sorted(LIB.glob("*.json"))]
    index = json.loads((DAYS / "index.json").read_text()) if (DAYS / "index.json").exists() else []
    old = [d for d in index if d["date"] < str(TODAY)]
    def score(i):
        s = i["cool"] + (zlib.crc32(f"{TODAY}{i['id']}".encode()) % 100) / 40  # tiny shuffle to break ties
        for d in old:
            ago = (TODAY - dt.date.fromisoformat(d["date"])).days
            if d["id"] == i["id"] and ago < 300: s -= 1000
            if d["kind"] == i["kind"]: s -= {1: 40, 2: 28, 3: 18, 4: 10, 5: 5}.get(ago, 0)
            if d["subject"] == i["subject"] and ago <= 21: s -= 25
        return s
    I = sorted(((score(i), i) for i in I), key=lambda t: -t[0])
    if "--list" in sys.argv:
        for s, i in I[:45]: print(f"{s:6.1f}  {i['kind']:<14} {i['title']}\n{'':24}{i['text']}")
        print(len(I), "ideas"); return
    today = DAYS / f"{TODAY}.json"
    if (not today.exists() or "--redo" in sys.argv) and I and I[0][0] > -500:
        i = I[0][1]; i["date"], i["through"] = str(TODAY), str(last); today.write_text(json.dumps(i, ensure_ascii=False, separators=(",", ":")))
        index = old + [dict(date=str(TODAY), id=i["id"], kind=i["kind"], subject=i["subject"], title=i["title"])]
        (DAYS / "index.json").write_text(json.dumps(index, ensure_ascii=False, indent=0)); print("Today’s trend:", i["title"])
    else: print("Today already has a trend.")
    shutil.rmtree(SITE, ignore_errors=True); shutil.copytree(DAYS, SITE)


if __name__ == "__main__":
    main()
