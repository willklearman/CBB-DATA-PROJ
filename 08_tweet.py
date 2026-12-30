"""Post today's stat on X, with just its graph (or both in one picture, on days with two), through Buffer (buffer.com, free plan).
To post only one of the two graphs, put "tweet": 1 or "tweet": 2 on that day in trends/picks.json.

python 08_tweet.py          set today's post for 10 AM Eastern (or a couple of minutes from now if it's past 10)
python 08_tweet.py --draft  save the newest trend as a draft in Buffer, but post nothing
python 08_tweet.py --show   print the last few posts here, but send nothing

Needs a GitHub repository secret called BUFFER_KEY. Without it, this does nothing. The morning job only runs this
when the day's trend is brand new, so nothing gets posted twice.
"""
import json, os, re, sys, urllib.error, urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

SITE, DAYS = "https://hoopothesiscbb.com/", Path(__file__).parent / "trends" / "days"
MOST, LINK = 280, 23  # X's limit, and what any link counts as


def size(text):
    """How long X says it is: most letters count as 1, unusual symbols and emoji as 2."""
    return sum(1 if ord(c) <= 0x10FF or 0x2000 <= ord(c) <= 0x200D or 0x2010 <= ord(c) <= 0x201F or 0x2032 <= ord(c) <= 0x2037 else 2 for c in text)


def sentences(text):
    out = []
    for piece in re.split(r"(?<=[.?!”])\s+(?=[A-Z0-9“])", text):
        if out and re.search(r"\b(St|Mt|Ft|Jr|Sr|Dr|vs|No|[A-Z])\.$", out[-1]):
            out[-1] += " " + piece  # "St. John's" is one name, not two sentences
        else:
            out.append(piece)
    return out


def words(trend, day):
    """A stat can bring its own wording (`tweet`). Otherwise it's the headline and as much of the write-up as fits."""
    own = trend["tweet"].split("\n\n") if trend.get("tweet") else []
    while own and size("\n\n".join(own)) + 2 + LINK > MOST: own.pop()  # too long? the last part goes
    if own: return "\n\n".join([*own, f"{SITE}t/{day}/"])
    room, body = MOST - LINK - 4 - size(trend["title"]), ""
    for sentence in sentences(trend["text"]):
        if size(f"{body} {sentence}".strip()) > room:
            break
        body = f"{body} {sentence}".strip()
    return "\n\n".join(part for part in (trend["title"], body, f"{SITE}t/{day}/") if part)


def picked(trend, day):
    """Which graph was picked for the post: 1, 2 or nothing. Only counts if the picked stat is the one that went out."""
    try: pick = json.loads((DAYS.parent / "picks.json").read_text()).get(day, {})
    except (OSError, ValueError): return None
    return pick.get("tweet") if pick.get("id") == trend["id"] else None
def only_second(trend, day):
    """The second graph as its own post, if that's what was picked."""
    more = (trend.get("more") or [{}])[0]
    return more if picked(trend, day) == 2 and more.get("text") and (DAYS / f"{day}-graph2.png").exists() else None


def buffer(query, **variables):
    request = urllib.request.Request("https://api.buffer.com", json.dumps({"query": query, "variables": variables}).encode(),
        {"Authorization": "Bearer " + os.environ["BUFFER_KEY"], "Content-Type": "application/json", "User-Agent": "daily-post/1.0"})
    try:
        with urllib.request.urlopen(request, timeout=30) as reply:
            answer = json.loads(reply.read())
    except urllib.error.HTTPError as problem:
        sys.exit("Buffer didn't accept the key. Make a new one and update BUFFER_KEY." if problem.code == 401 else f"Buffer had a problem ({problem.code}).")
    if answer.get("errors"):
        sys.exit("Buffer said no: " + answer["errors"][0].get("message", "no reason given"))
    return answer["data"]


def x_account():
    seen = []
    for group in buffer("{ account { organizations { id } } }")["account"]["organizations"]:
        for channel in buffer("query($id: OrganizationId!) { channels(input: {organizationId: $id}) { id service isDisconnected } }", id=group["id"])["channels"]:
            seen.append(channel["service"])
            if channel["service"].lower() in ("twitter", "x"):
                if channel["isDisconnected"]:
                    sys.exit("Buffer got logged out of X. Reconnect it at publish.buffer.com.")
                return channel["id"]
    sys.exit("No X account is connected in Buffer yet. Connected: " + (", ".join(seen) or "nothing"))


def main(draft=False, now=None):
    if not os.environ.get("BUFFER_KEY"):
        return print("No Buffer key yet, so no post.")
    now = now or datetime.now(ZoneInfo("America/New_York"))
    day = max(p.stem for p in DAYS.glob("2*.json")) if draft else f"{now:%Y-%m-%d}"
    file = DAYS / f"{day}.json"
    if not file.exists():
        return print("No trend for today, so no post.")
    trend = json.loads(file.read_text())
    second = only_second(trend, day)
    pictures = [f"{day}-graph2.png"] if second else [n for n in (f"{day}-both.png" if picked(trend, day) != 1 else "", f"{day}-graph.png", f"{day}.png") if n and (DAYS / n).exists()][:1]
    post = {"channelId": x_account(), "text": words(second or trend, day), "schedulingType": "automatic", "needsApproval": False,
            "assets": [{"image": {"url": f"{SITE}data/trends/{n}"}} for n in pictures]}
    if draft:
        post |= {"mode": "addToQueue", "saveToDraft": True}
    else:
        at = max(now.replace(hour=10, minute=0, second=0, microsecond=0), now + timedelta(minutes=2))
        post |= {"mode": "customScheduled", "dueAt": at.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")}
    done = buffer("mutation($input: CreatePostInput!) { createPost(input: $input) { ... on PostActionSuccess { post { id status } } ... on MutationError { message } } }", input=post)["createPost"]
    if not done.get("post"):
        sys.exit("Buffer said no: " + done.get("message", "no reason given"))
    print("Saved a draft in Buffer. Nothing was posted." if draft else f"Post set for {at:%H:%M} Eastern.")


if __name__ == "__main__":
    if "--show" in sys.argv:
        for file in sorted(DAYS.glob("2*.json"))[-40:]:
            trend = json.loads(file.read_text()); text = words(only_second(trend, file.stem) or trend, file.stem)
            print(size(text.rsplit("\n", 1)[0]) + 1 + LINK, text, "-" * 60, sep="\n")
    else:
        main("--draft" in sys.argv)
