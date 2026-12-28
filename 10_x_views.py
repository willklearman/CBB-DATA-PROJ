"""Add up the views on every stat we've posted on X, for the tally on the site.

python 10_x_views.py views.json   update that file with the newest numbers

x-views.yml runs this every hour and keeps the file on its own branch, "tally", so the site doesn't have to be rebuilt.
The numbers come from Buffer, which gets them from X. Only posts that went out through Buffer are counted.
Buffer allows 1,000 requests a month, and the morning post needs some of them. So this asks one question an hour, about the newest
50 posts (older ones keep their last number), and skips an hour if the morning posts might run short.
"""
import importlib, json, os, sys, time
from pathlib import Path

tweet = importlib.import_module("08_tweet")
NOTES = Path.home() / "buffer" / "notes.json"  # who we are on Buffer and how many requests are left; never published
A_DAY = 8  # requests to set aside for each morning's post and its link


def spare(notes, now):
    """Is there a request to spare? True if we don't know yet, or if the month has started over."""
    if not notes.get("left") or now >= notes["resets"]: return True
    return notes["left"] > A_DAY * (notes["resets"] - now) / 86400 + 20


def posts(notes):
    """The newest 50 posts that are up on X."""
    if not notes.get("groups"): notes["groups"] = [g["id"] for g in tweet.buffer("{ account { organizations { id } } }")["account"]["organizations"]]
    out = []
    for group in notes["groups"]:
        page = tweet.buffer("query($in: PostsInput!) { posts(first: 50, input: $in) { edges { node { id channelService metricsUpdatedAt metrics { type value } } } } }",
                            **{"in": {"organizationId": group, "filter": {"status": ["sent"]}, "sort": [{"field": "dueAt", "direction": "desc"}]}})["posts"]
        out += [e["node"] for e in page["edges"] if e["node"]["channelService"].lower() in ("twitter", "x")]
    return out


def add_up(found, old):
    """X calls views "impressions". Views only go up, so if a number is ever missing or lower, the last good one stays."""
    each, at = dict(old.get("posts", {})), old.get("at", "")
    for p in found:
        n = next((int(m["value"] or 0) for m in p["metrics"] or [] if m["type"] == "impressions"), 0)
        each[p["id"]] = max(n, each.get(p["id"], 0)); at = max(at, p["metricsUpdatedAt"] or "")
    return dict(views=sum(each.values()), at=at, posts=each)


def read(file):
    try: return json.loads(file.read_text())
    except (OSError, ValueError): return {}


def main(file):
    if not os.environ.get("BUFFER_KEY"): return print("No Buffer key yet, so no tally.")
    old, notes = read(file), read(NOTES)
    if not spare(notes, time.time()): return print("Saving the rest of this month's requests for the morning posts.")
    try: new = add_up(posts(notes), old)
    except (SystemExit, Exception) as problem: return print("Kept the last tally:", problem)  # try again in an hour
    left, resets = getattr(tweet.buffer, "left", (None, None))
    if left and resets: notes.update(left=int(left), resets=int(resets))
    NOTES.parent.mkdir(exist_ok=True); NOTES.write_text(json.dumps(notes))
    file.write_text(json.dumps(new)); print(f"{new['views']:,} views on {len(new['posts'])} posts, as of {new['at']}. Requests left this month: {left}")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
