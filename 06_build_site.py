"""Build the website into _site/: the pages in site/, plus every trend so far.

    python 06_build_site.py                    then: python -m http.server -d _site

Each trend also gets its own page (t/2026-12-26/) and a picture, so a shared link shows
that day's chart in a text or a post. Chrome takes the pictures; if it can't, the site
still works, just without them.
"""
import datetime, email.utils, hashlib, functools
import html
import http.server
import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
from pathlib import Path

from plain import clear

ROOT = Path(__file__).parent
OUT, DAYS, DATA = ROOT / "_site", ROOT / "trends" / "days", ROOT / "_site" / "data" / "trends"
URL = os.environ.get("SITE_URL", "https://hoopothesiscbb.com/")


def picture(chrome, port, day, view="card"):
    """Photograph the #card version of the page, or just the graph for the post on X. mail is the tall one at the top of the email. Days with two graphs also get mail2 and both, one tall picture, for X."""
    out, size = (DAYS / f"{day}.png", "1200,630") if view == "card" else (DAYS / f"{day}-{view}.png", "1200,1500" if view == "both" else "1200,675")
    def run(size, *ask):
        with tempfile.TemporaryDirectory() as profile:
            return subprocess.run([chrome, "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars", f"--user-data-dir={profile}", f"--window-size={size}", "--virtual-time-budget=8000", *ask, f"http://localhost:{port}/#{view}-{day}"], check=True, timeout=60, capture_output=True, text=True).stdout
    if view.startswith("mail"): size = f"1200,{re.search(r'data-tall=.(\d+)', run('1200,1600', '--dump-dom'))[1]}"  # as tall as the graph needs
    run(size, f"--screenshot={out}")
    print("drew", out.name)


def page(template, day, home):
    """The same page with this day's title and picture for link previews."""
    e = html.escape; link = URL if home else f"{URL}t/{day['date']}/"
    tags = {"og:type": "article", "og:site_name": "Hoopothesis", "og:title": day["title"], "og:description": day["text"], "og:url": link}
    if day["img"]: tags |= {"og:image": f"{URL}data/trends/{day['date']}.png", "og:image:width": "1200", "og:image:height": "630", "og:image:alt": day["title"]}
    share = "".join(f'<meta property="{k}" content="{e(v)}">' for k, v in tags.items()) + f'<meta name="description" content="{e(day["text"])}"><meta name="twitter:card" content="summary_large_image"><meta name="twitter:site" content="@hoopothesis">'
    about = {"@context": "https://schema.org", "@type": "Article", "headline": day["title"], "description": day["text"], "datePublished": day["date"], "url": f"{URL}t/{day['date']}/", "author": {"@type": "Person", "name": "Will Klearman"}, "publisher": {"@type": "Organization", "name": "Hoopothesis", "url": URL}}
    if day["img"]: about["image"] = f"{URL}data/trends/{day['date']}.png"
    share += f'<link rel="canonical" href="{e(link)}"><script type="application/ld+json">{json.dumps(about).replace("</", "<" + chr(92) + "/")}</script>'
    out = re.sub(r"<!--share-->.*?<!--/share-->", lambda m: share, template, flags=re.S)
    return out if home else out.replace('<html lang="en"><head>', f'<html lang="en" data-day="{day["date"]}"><head><base href="../../">')


def extras(index):
    """Things for search engines and feed readers, and the page people see on a broken link."""
    e = html.escape; days = index[::-1]
    (OUT / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {URL}sitemap.xml\n")
    urls = [(URL, days[0]["date"])] + [(f"{URL}t/{d['date']}/", d["date"]) for d in days]
    (OUT / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + "".join(f"<url><loc>{e(u)}</loc><lastmod>{day}</lastmod></url>" for u, day in urls) + "</urlset>")
    items = "".join(f"<item><title>{e(d['title'])}</title><link>{URL}t/{d['date']}/</link><guid>{URL}t/{d['date']}/</guid><pubDate>{email.utils.format_datetime(datetime.datetime.fromisoformat(d['date'] + 'T12:00:00+00:00'))}</pubDate><description>{e(d['text'])}</description></item>" for d in days[:30])
    (OUT / "feed.xml").write_text(f'<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel><title>Hoopothesis</title><link>{URL}</link><description>One cool college hoops stat a day.</description>{items}</channel></rss>')
    fonts = re.search(r'<link rel="stylesheet" href="https://fonts[^>]*>', (OUT / "index.html").read_text())[0]
    (OUT / "404.html").write_text(f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><base href="{URL}"><title>Air ball · Hoopothesis</title><meta name="viewport" content="width=device-width,initial-scale=1"><link rel="icon" href="mark.svg">{fonts}<link rel="stylesheet" href="style.css"></head><body class="lost"><img src="mark.svg" alt="" width="150" height="160"><h1>Air ball</h1><p>There’s no page here.</p><a class="go" href="{URL}">Go to today’s stat</a></body></html>')


def main():
    shutil.rmtree(OUT, ignore_errors=True); shutil.copytree(ROOT / "site", OUT); shutil.copytree(DAYS, DATA)
    for f in (ROOT / "trends" / "library").glob("*.csv"): shutil.copy(f, DATA)  # full rows behind the ready-made trends
    index = json.loads((DAYS / "index.json").read_text())
    links = json.loads((DAYS / "x.json").read_text()) if (DAYS / "x.json").exists() else {}  # each day's post on X, from 09_x_link.py
    for d in index:  # every graph gets its plain-English labels here, so old days read the same way as new ones
        file = DATA / f"{d['date']}.json"; t = json.loads(file.read_text()); t["chart"] = clear(t["chart"])
        for part in [t.get("proof"), *t.get("more", [])]:
            if part: part["chart"] = clear(part["chart"])
        if d["date"] in links: t["x"] = links[d["date"]]
        file.write_text(json.dumps(t, ensure_ascii=False, separators=(",", ":"))); d["two"] = bool(t.get("more"))
    missing = [d["date"] for d in index if not (DAYS / f"{d['date']}.png").exists()]
    chrome = next(filter(None, map(shutil.which, ["google-chrome", "chromium", "chrome"])), None)
    newest = index[-1]["date"]; graphs = {v: DAYS / f"{newest}-{v}.png" for v in (["graph", "graph2", "both", "mail", "mail2"] if index[-1]["two"] else ["graph", "mail"])}; todo = [v for v, f in graphs.items() if not f.exists()]
    if (missing or todo) and chrome:
        class Quiet(http.server.SimpleHTTPRequestHandler):
            def log_message(self, *a): pass
        server = http.server.ThreadingHTTPServer(("localhost", 0), functools.partial(Quiet, directory=str(OUT))); threading.Thread(target=server.serve_forever, daemon=True).start()
        for day in missing:
            try: picture(chrome, server.server_port, day)
            except Exception as err: print("no picture for", day, "-", err)
        for view in todo:
            try: picture(chrome, server.server_port, newest, view)
            except Exception as err: print("no", view, "for", newest, "-", err)
        server.shutdown()
    for d in index:
        png = DAYS / f"{d['date']}.png"; d["img"] = png.exists(); d["text"] = json.loads((DAYS / f"{d['date']}.json").read_text())["text"].replace("\n", " ")
        if d["img"]: shutil.copy(png, DATA)
    for f in graphs.values():
        if f.exists(): shutil.copy(f, DATA)
    # Stamp each file with a code that changes when it does, so browsers never show an old saved copy
    shell = (OUT / "index.html").read_text()
    for f in ("style.css", "charts.js", "app.js", "intro.js", "mark.svg"): shell = shell.replace(f'"{f}"', f'"{f}?{hashlib.md5((OUT / f).read_bytes()).hexdigest()[:8]}"')
    (OUT / "index.html").write_text(shell)
    template = (OUT / "index.html").read_text(); (OUT / "index.html").write_text(page(template, index[-1], True))
    for d in index: p = OUT / "t" / d["date"]; p.mkdir(parents=True); (p / "index.html").write_text(page(template, d, False))
    extras(index)
    (DATA / "index.json").write_text(json.dumps([dict(date=d["date"], title=d["title"], img=d["img"]) for d in index], ensure_ascii=False))
    print(f"built {len(index)} trend pages in _site/")


if __name__ == "__main__":
    main()
