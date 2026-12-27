"""Build the website into _site/: the pages in site/, plus every trend so far.

    python 06_build_site.py                    then: python -m http.server -d _site

Each trend also gets its own page (t/2026-12-26/) and a picture, so a shared link shows
that day's chart in a text or a post. Chrome takes the pictures; if it can't, the site
still works, just without them.
"""
import functools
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

ROOT = Path(__file__).parent
OUT, DAYS, DATA = ROOT / "_site", ROOT / "trends" / "days", ROOT / "_site" / "data" / "trends"
owner, repo = os.environ.get("GITHUB_REPOSITORY", "willklearman/CBB-DATA-PROJ").split("/")
URL = os.environ.get("SITE_URL", f"https://{owner}.github.io/{repo}/")


def picture(chrome, port, day):
    """Photograph the #card version of the page."""
    out = DAYS / f"{day}.png"
    with tempfile.TemporaryDirectory() as profile:
        subprocess.run([chrome, "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars", f"--user-data-dir={profile}", "--window-size=1200,630", "--virtual-time-budget=8000", f"--screenshot={out}", f"http://localhost:{port}/#card-{day}"], check=True, timeout=60, capture_output=True)
    print("drew", out.name)


def page(template, day, home):
    """The same page with this day's title and picture for link previews."""
    e = html.escape; link = URL if home else f"{URL}t/{day['date']}/"
    tags = {"og:type": "article", "og:site_name": "One Shining Stat", "og:title": day["title"], "og:description": day["text"], "og:url": link}
    if day["img"]: tags |= {"og:image": f"{URL}data/trends/{day['date']}.png", "og:image:width": "1200", "og:image:height": "630", "og:image:alt": day["title"]}
    share = "".join(f'<meta property="{k}" content="{e(v)}">' for k, v in tags.items()) + f'<meta name="description" content="{e(day["text"])}"><meta name="twitter:card" content="summary_large_image">'
    out = re.sub(r"<!--share-->.*?<!--/share-->", lambda m: share, template, flags=re.S)
    return out if home else out.replace('<html lang="en"><head>', f'<html lang="en" data-day="{day["date"]}"><head><base href="../../">')


def main():
    shutil.rmtree(OUT, ignore_errors=True); shutil.copytree(ROOT / "site", OUT); shutil.copytree(DAYS, DATA)
    for f in (ROOT / "trends" / "library").glob("*.csv"): shutil.copy(f, DATA)  # full rows behind the ready-made trends
    index = json.loads((DAYS / "index.json").read_text())
    missing = [d["date"] for d in index if not (DAYS / f"{d['date']}.png").exists()]
    chrome = next(filter(None, map(shutil.which, ["google-chrome", "chromium", "chrome"])), None)
    if missing and chrome:
        class Quiet(http.server.SimpleHTTPRequestHandler):
            def log_message(self, *a): pass
        server = http.server.ThreadingHTTPServer(("localhost", 0), functools.partial(Quiet, directory=str(OUT))); threading.Thread(target=server.serve_forever, daemon=True).start()
        for day in missing:
            try: picture(chrome, server.server_port, day)
            except Exception as err: print("no picture for", day, "-", err)
        server.shutdown()
    for d in index:
        png = DAYS / f"{d['date']}.png"; d["img"] = png.exists(); d["text"] = json.loads((DAYS / f"{d['date']}.json").read_text())["text"]
        if d["img"]: shutil.copy(png, DATA)
    template = (OUT / "index.html").read_text(); (OUT / "index.html").write_text(page(template, index[-1], True))
    for d in index: p = OUT / "t" / d["date"]; p.mkdir(parents=True); (p / "index.html").write_text(page(template, d, False))
    (DATA / "index.json").write_text(json.dumps([dict(date=d["date"], title=d["title"], img=d["img"]) for d in index], ensure_ascii=False))
    print(f"built {len(index)} trend pages in _site/")


if __name__ == "__main__":
    main()
