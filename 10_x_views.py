"""Add up the views on every stat we've posted on X, for the site.

python 10_x_views.py views.json   update that file with the newest numbers

The file has the views on each post, by the number in its link, and the total. x-views.yml runs this a few times a day and keeps the file on its own branch, "tally".
The numbers come from Buffer, which gets them from X. Only posts that went out through Buffer are counted.
"""
import importlib, json, os, re, sys
from pathlib import Path

tweet = importlib.import_module("08_tweet")


def posts():
    """The newest 50 posts that are up on X. Older ones keep their last number. (Buffer allows 1,000 requests a month, so this keeps it to two each time.)"""
    out = []
    for group in tweet.buffer("{ account { organizations { id } } }")["account"]["organizations"]:
        page = tweet.buffer("query($in: PostsInput!) { posts(first: 50, input: $in) { edges { node { externalLink channelService metricsUpdatedAt metrics { type value } } } } }",
                            **{"in": {"organizationId": group["id"], "filter": {"status": ["sent"]}, "sort": [{"field": "dueAt", "direction": "desc"}]}})["posts"]
        out += [e["node"] for e in page["edges"] if e["node"]["channelService"].lower() in ("twitter", "x")]
    return out


def add_up(found, old):
    """X calls views "impressions". Views only go up, so if a number is ever missing or lower, the last good one stays."""
    each, at = {k: v for k, v in old.get("posts", {}).items() if k.isdigit() and v}, ""
    for p in found:
        link = re.search(r"/status/(\d+)", p["externalLink"] or "")
        if not link: continue
        n = next((int(m["value"] or 0) for m in p["metrics"] or [] if m["type"] == "impressions"), 0)
        if not n: continue  # Buffer hasn't heard from X about this one yet, so it says nothing about how fresh the numbers are
        each[link[1]] = max(n, each.get(link[1], 0)); at = max(at, p["metricsUpdatedAt"] or "")
    return dict(views=sum(each.values()), at=at or old.get("at", ""), posts=each)


def main(file):
    if not os.environ.get("BUFFER_KEY"): return print("No Buffer key yet, so no tally.")
    try: old = json.loads(file.read_text())
    except (OSError, ValueError): old = {}
    try:
        found = posts(); new = add_up(found, old)
        for p in found: print(p["externalLink"], {m["type"]: m["value"] for m in p["metrics"] or []})  # likes, reposts and replies, to see why a post did well
    except (SystemExit, Exception) as problem: return print("Kept the last tally:", problem)  # the next try catches up
    file.write_text(json.dumps(new)); print(f"{new['views']:,} views on {len(new['posts'])} posts, as of {new['at']}")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
