"""Find the link to each day's post on X, so the site can send people there to talk about the stat.

python 09_x_link.py         look now, and save any links that are missing
python 09_x_link.py --wait  keep looking for up to 15 minutes, until today's post is up

The links go in trends/days/x.json. Until a day has one, its page has no "Join the conversation" part.
Needs the BUFFER_KEY secret, the same one 08_tweet.py uses to post.
"""
import importlib, json, os, re, sys, time
from datetime import datetime
from zoneinfo import ZoneInfo

tweet = importlib.import_module("08_tweet")
FILE = tweet.DAYS / "x.json"
GROUPS = []


def sent():
    """The newest posts that are up on X: what each one says and its link."""
    out = []; GROUPS[:] = GROUPS or tweet.buffer("{ account { organizations { id } } }")["account"]["organizations"]  # ask once: requests are limited
    for group in GROUPS:
        found = tweet.buffer("query($in: PostsInput!) { posts(first: 50, input: $in) { edges { node { text externalLink } } } }",
                             **{"in": {"organizationId": group["id"], "filter": {"status": ["sent"]}, "sort": [{"field": "dueAt", "direction": "desc"}]}})
        out += [(e["node"]["text"], e["node"]["externalLink"] or "") for e in found["posts"]["edges"]]
    old = os.environ.get("OLD_POST", "").strip()  # a post that got replaced
    return [p for p in out if not old or not p[1].endswith("/" + old)]


def headlines(trend): return (trend["title"], *[m["title"] for m in trend.get("more") or []], *[line for line in [(trend.get("tweet") or "").split("\n")[0]] if line])
def match(posts, days):
    """Which post goes with which day: the one with that day's page in it, or that starts with one of its headlines (the second graph can go out by itself)."""
    links = {}
    for day, titles in days.items():
        for text, link in posts:
            number = re.match(r"https://(?:www\.)?(?:x|twitter)\.com/\w+/status/(\d+)", link)
            if number and (f"/t/{day}" in text or text.startswith(titles)):
                links[day] = f"https://x.com/hoopothesis/status/{number[1]}"; break
    return links


def main(wait=False):
    if not os.environ.get("BUFFER_KEY"):
        return print("No Buffer key yet, so no links.")
    today = f"{datetime.now(ZoneInfo('America/New_York')):%Y-%m-%d}"
    have = json.loads(FILE.read_text()) if FILE.exists() else {}
    days = {p.stem: headlines(json.loads(p.read_text())) for p in tweet.DAYS.glob("2*.json") if p.stem not in have}
    if wait: time.sleep(60)  # give it a minute to go up
    for turn in range(15 if wait else 1):
        posts = sent(); new = match(posts, days)
        if not wait or today in new or today in have: break
        time.sleep(60)
    if new:
        FILE.write_text(json.dumps(dict(sorted({**have, **new}.items())), indent=1) + "\n")
    print("Links found:", ", ".join(sorted(new)) or "none")
    if today not in have and today not in new: print("The newest post Buffer says is up:", posts[0] if posts else "none")


if __name__ == "__main__":
    main("--wait" in sys.argv)
