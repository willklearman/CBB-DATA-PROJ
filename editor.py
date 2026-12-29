"""The editor: reads every stat before it can go out, the way a picky person would.

05_trend_of_the_day.py finds the stats. This does three things to them, with no AI, so it's free:
    support()   adds one closely related fact, whichever is the most unusual, so the main number isn't alone
    problems()  reads the words and the graph against a list of rules, and says what's wrong (taste.py has the ones about what's interesting)
    drawn()     draws the graph on a phone and a laptop, and says if anything is cut off or overlapping
The bot goes down its list until something has no problems. If nothing is clean, it takes the one with the fewest.
"""
import html
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

import taste
from plain import clear, known, labels, poss

SITE = Path(__file__).parent / "site"


def use(**tools):
    """05_trend_of_the_day.py lends its database connection and helpers."""
    globals().update(tools)


# ---------- one more fact ----------
FACTS = {  # column: (the sentence, unit, is a high number good?)
    "fg3": ("{t} makes {v}% of its threes", "%", 1), "fg2": ("{t} makes {v}% of its twos", "%", 1), "ft": ("{t} makes {v}% of its free throws", "%", 1),
    "threes": ("{v}% of {ts} shots are threes", "%", 0), "assisted": ("{v}% of {ts} baskets come off a pass", "%", 0),
    "orb": ("{t} gets back {v}% of its own misses", "%", 1), "drb": ("{t} grabs {v}% of the other team’s misses", "%", 1),
    "tov": ("{t} turns it over {v} times every 100 trips down the court", "", -1), "forced": ("{t} forces {v} turnovers every 100 trips down the court", "", 1),
    "ofg2": ("Teams make {v}% of their twos against {t}", "%", -1), "oppg": ("{t} gives up {v} points a game", "", -1), "ppg": ("{t} scores {v} points a game", "", 1),
    "blk": ("{t} blocks {v} shots a game", "", 1), "stl": ("{t} gets {v} steals a game", "", 1)}
SHOOTING, GLASS, DEFENSE = {"fg3", "fg2", "threes", "assisted"}, {"orb", "drb"}, {"ofg2", "oppg", "blk", "stl", "forced"}
RELATED = {"shot clock": DEFENSE - {"stl"}, "luck": {"ofg2"}, "balance": {"assisted"}, "mover": set(FACTS) - {"threes", "assisted"}}
BOX = {"pts_g": ("pts", "points"), "reb_g": ("reb", "rebounds"), "ast_g": ("ast", "assists"), "stl_g": ("stl", "steals"), "blk_g": ("blk", "blocks"), "f3m_g": ("fg3m", "threes")}


def team_fact(i, D):
    """The team's most unusual number in something that goes with the story."""
    now = D.T[D.T.season == D.S].set_index("team_id"); t = int(i["subject"]); parts = i["id"].split(":")
    if t not in now.index: return ""
    if i["kind"] == "rule breaker": a, b = parts[2].split("-"); cols = set().union(*(g for g in (SHOOTING, GLASS, DEFENSE) if {a, b} & g)) - {a, b}
    elif i["kind"] == "luck" and parts[1] != "three": return ""
    else: cols = RELATED.get(i["kind"], set())
    want = int(parts[2]) if i["kind"] == "mover" else 0; best = None  # a team that fell needs a reason it fell
    for c in sorted(cols):
        say, unit, good = FACTS[c]; v = now[c][t]; hi, lo = int((now[c] > v).sum()) + 1, int((now[c] < v).sum()) + 1; top = hi < lo
        if want and good * (1 if top else -1) != want: continue
        if best is None or min(hi, lo) < best[0]: best = (min(hi, lo), c, v, "highest" if top else "lowest", say, unit)
    if not best or best[0] > (40 if want else 30): return ""
    r, c, v, word, say, unit = best; name = now.team[t]
    return f"{say.format(t=name, ts=poss(name), v=f1(v))}, the {word if r == 1 else nth(r) + '-' + word} in the country. The average is {f1(now[c].mean())}{unit}."


def player_fact(i, D):
    """How much of his team's total is his, and his best game."""
    parts = i["id"].split(":"); cols = [c for c in (parts[2].split("-") if i["kind"] == "rare mix" else [parts[2]]) if c in BOX]
    if not cols: return ""
    got = []
    for c in cols:
        col, word = BOX[c]
        q = con.execute(f"SELECT p.{col} v, t.v tv, p.opp FROM player_games p JOIN (SELECT game_id, team_id, sum({col}) v FROM player_games WHERE season = {D.S} GROUP BY 1, 2) t USING (game_id, team_id) WHERE p.season = {D.S} AND p.player_id = {int(i['subject'])} AND p.minutes > 0 ORDER BY p.{col} DESC, p.game_date DESC").fetchall()
        team = sum(r[1] or 0 for r in q)
        if team: got.append((100 * sum(r[0] for r in q) / team, word, q[0]))
    if not got: return ""
    share, word, (most, _, opp) = max(got)
    return f"He has {share:.0f}% of his team’s {word} in the games he’s played. His high is {int(most)}, against {opp}."


def support(i, D):
    """Add the extra fact to stories that need one. Safe to run on anything."""
    try: fact = player_fact(i, D) if i["kind"] in ("player record", "rare mix") else team_fact(i, D) if i["kind"] in {"rule breaker", *RELATED} else ""
    except Exception as e: print("No extra fact for", i["id"], repr(e)); fact = ""
    if fact and fact not in i["text"]: i["text"] += "\n" + fact
    return i


# ---------- the rules ----------
VAGUE = [  # words that made people ask "what does that mean?"
    (r"\bthis team\b", "says “this team” without saying who"), (r"\bpossessions?\b", "says possessions instead of trips down the court"), (r"\bpercentile|efficiency|regress|variance|standard deviation|correlat|expected value", "uses a stats word"),
    (r"tends to even out|expect it to come down|[Ss]ome of that is|bad luck more than", "has a filler line about luck"), (r"\bthe graph (has|shows)|\bas you can see\b", "tells people to look at the graph"), (r"\bNaN\b|\bnan\b|\bNone%|\bNone\.|\{|\}", "has a blank where a number goes")]
words = lambda s: len(s.split())
def shows(v, text):
    """Is this number in the words, however it was rounded?"""
    return any(re.search(rf"(?<![\d.]){re.escape(s)}(?![\d]|\.\d)", text.replace(",", "")) for s in {f"{abs(v) + d:.1f}" for d in (-.02, 0, .02)} | {f"{abs(v):.0f}", f"{abs(v):.2f}"})


def plotted(c):
    """Every number a reader can already see on the graph."""
    if c["type"] == "lines": q = [v for s in c["series"] for p in s["pts"] for v in p[:2]]
    elif c["type"] in ("bars", "pairs"): q = [v for row in c["rows"] for k, v in row.items() if k in "vab" and isinstance(v, (int, float))]
    elif c["type"] == "dots": q = [v for p in c["points"] if p[3] == 1 and p[4] for v in p[:2]]
    else: q = []
    return {s for v in q for s in (f"{abs(v):.0f}", f"{abs(v):.1f}", f"{abs(v):.2f}")}
def read_off(i):
    """Lines under the main one that only repeat the graph. They should add something: a ranking, or a related number."""
    on, rows = plotted(i["chart"]), [r for r in i["text"].split("\n") if r.strip()]
    if len(rows) == 1: rows = re.split(r"(?<=[.?!]) (?=[A-Z])", rows[0]); rows = [" ".join(rows[:2]), *rows[2:]] if rows[0].endswith("?") else rows
    out = []
    for row in rows[1:]:
        n = re.findall(r"\d+(?:\.\d+)?(?:st|nd|rd|th|%)?", re.sub(r"\b(?:19|20)\d\d(?:-\d\d)?\b|\b\d+ (?:trips|minutes|seconds|points up)\b|\b(?:[Uu]p|top) \d+|\b\d+-point", "", row).replace(",", ""))
        if re.search(r"\b(?:home|road|neutral) (?:teams?|courts?|games?)\b", row, re.I) and "home" not in str(i["chart"]).lower(): continue  # split a way the graph isn't, so matching numbers are a coincidence
        if n and all(("." in v or v.endswith("%")) and v.rstrip("%") in on for v in n): out.append(row)
    return out, len(rows) - 1 - len(out)
def problems(i):
    """Everything wrong with a stat, in words. An empty list means it's good to go."""
    out, c, text = [], i["chart"], i["text"]; rows = [r for r in text.split("\n") if r.strip()]; p = clear(c)
    axes = [p.get("xlabel", ""), p.get("xsmall", "")] if "xlabel" in p else [p[k][w] for k in "xy" for w in ("label", "small") if p.get(k, {}).get(w)] if c["type"] != "court" else []
    seen = " ".join([i["title"], text, *axes, c.get("linename") or "", *[z or "" for z in c.get("corners") or []]])
    out += taste.problems(i) + [say for pattern, say in VAGUE if re.search(pattern, seen, re.I)]
    if len(i["title"]) > 75: out.append("the title is too long")
    if len(rows) < 2 and words(text) < 30: out.append("has nothing to back up the main number")
    again, new = read_off(i)
    if again and len(again) >= new: out.append(f"just reads numbers off the graph: {again[0][:60]}")
    if words(rows[0]) > 45: out.append("the first line is too long")
    if words(text) > 125: out.append("is too long to read")
    if c["type"] != "court" and not all(known(w) for w in labels(c)): out.append("an axis isn’t explained")
    for w in axes[::2]:
        if len(w) > 72: out.append(f"an axis name is too long: {w}")
    if c["type"] == "dots":
        star = [q for q in c["points"] if q[3] == 1 and q[4]]
        if len(star) == 1 and i["kind"] not in ("champion check",):
            x, y = star[0][:2]; said = text + " " + i["title"] + " " + str(star[0][5] if len(star[0]) > 5 else star[0][2])
            if not shows(y, said) and (c["x"].get("season") or not shows(x, said)): out.append("the words never say the number on the graph")
            if c.get("trend"):  # the line, the words and the distance between them all have to agree
                line = c["trend"][0] * x + c["trend"][1]
                if not shows(x, said): out.append(f"it’s at {x:.1f} on the bottom axis, but the words never say that")
                if not shows(line, text): out.append(f"the line is at {line:.1f} there, but the words don’t say so")
                if not c.get("gap"): out.append("doesn’t show how far it is from the line")
                elif abs(abs(y - line) - float(c["gap"])) > (.6 if "." not in c["gap"] else .16): out.append("the distance on the graph is wrong")
        if c.get("trend") and not c.get("linename"): out.append("the line has no name")
        if sum(len(q) > 6 for q in c["points"]) > 32: out.append("has too many logos")
    return out


# ---------- the look ----------
AUDIT = """
const out=[],q=e=>{const b=e.getBoundingClientRect(),up=e.getAttribute('transform')?3:0;return{l:b.left+up,r:b.right-up,t:b.top+3-up,b:b.bottom-3+up,s:e.textContent}},hit=(a,b)=>a.l<b.r-1&&b.l<a.r-1&&a.t<b.b&&b.t<a.b;
for(const box of document.querySelectorAll('.try')){const svg=box.querySelector('.plot svg'),W=box.getBoundingClientRect(),where=box.dataset.w<500?'on a phone':'on a laptop',say=t=>out.push(t+' '+where);
 if(!svg||!svg.querySelector('text')){say('the graph didn’t draw');continue}
 const ax=[...svg.querySelectorAll('.ax,.fine')].map(q),o=[...svg.querySelectorAll('text:not(.ax):not(.fine)')].map(q),all=[...ax,...o];
 if(!ax.length)say('the axes have no names');
 if(o.length>40)say('there are too many words and numbers on it ('+o.length+')');
 for(const e of svg.querySelectorAll('image')){if(+e.getAttribute('width')<13){say('the logos are too small to read');break}}
 for(const a of all)if(a.l<W.left-14||a.r>W.right+14)say('“'+a.s+'” is cut off');
 for(let i=0;i<all.length;i++)for(let j=i+1;j<all.length;j++)if(hit(all[i],all[j]))say('“'+all[i].s+'” overlaps “'+all[j].s+'”');
 for(const a of ax)for(const e of svg.querySelectorAll('image,rect')){const b=e.getBoundingClientRect();if(b.width>12&&a.l<b.right&&b.left<a.r&&a.t<b.bottom&&b.top<a.b)say('“'+a.s+'” overlaps a picture')}}
document.body.innerHTML='<pre id="found"></pre>';document.getElementById('found').textContent=JSON.stringify([...new Set(out)]);
"""
def drawn(i):
    """Draw the graph at each size and look at it. No Chrome, no opinion: this never costs us the stat."""
    chrome = next(filter(None, map(shutil.which, ["google-chrome", "chromium", "chrome"])), None)
    if not chrome: return []
    font = re.search(r'<link rel="stylesheet" href="https://fonts[^>]*>', (SITE / "index.html").read_text()); spec = json.dumps([clear(c) for c in [i["chart"], *[m["chart"] for m in i.get("more") or [] if isinstance(m, dict)]]]).replace("</", "<\\/")
    page = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><base href="{SITE.as_uri()}/">{font[0] if font else ''}<link rel="stylesheet" href="style.css"><script src="charts.js"></script></head><body><script>
for(const spec of {spec})for(const w of [320,358,1080]){{const b=document.createElement('div');b.className='try';b.dataset.w=w;b.style.cssText='width:'+w+'px;margin:0 0 40px';document.body.append(b);b.append(chart(spec,''))}}
setTimeout(()=>{{{AUDIT}}},2500)</script></body></html>"""
    try:
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "look.html").write_text(page)
            got = subprocess.run([chrome, "--headless=new", "--no-sandbox", "--disable-gpu", "--allow-file-access-from-files", f"--user-data-dir={d}/p", "--window-size=1300,900", "--virtual-time-budget=6000", "--dump-dom", (Path(d) / "look.html").as_uri()], check=True, timeout=60, capture_output=True, text=True).stdout
        return json.loads(html.unescape(re.search(r'<pre id="found">(.*?)</pre>', got, re.S)[1]))
    except Exception as e: print("Couldn’t look at the graph:", repr(e)[:200]); return []


def review(i):
    """Read it, and if the words are fine, look at it too."""
    return problems(i) or drawn(i)
