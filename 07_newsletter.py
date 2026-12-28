"""Email today's trend to everyone on the newsletter, through Resend (resend.com).

python 07_newsletter.py          add new signups, then schedule today's email for 10 AM Eastern (or right away if it's past 10)
python 07_newsletter.py --draft  add new signups and save a draft in Resend, but send nothing
python 07_newsletter.py --status  say how the latest emails went (counts only)
python 07_newsletter.py --signups  only move new signups into Resend (runs all day, so the list there stays current)

Signups from the website wait in the private "subscribers" folder in Firebase. This moves them into Resend, which
keeps the list from then on and handles unsubscribing. Never print an email address: these logs are public.

Needs two GitHub repository secrets: RESEND_API_KEY and FIREBASE_KEY. Without the first, this does nothing.
"""
import html, json, os, sys, time, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

SITE, FROM = "https://hoopothesiscbb.com/", "Hoopothesis <will@hoopothesiscbb.com>"
DAYS, LIST = Path(__file__).parent / "trends" / "days", "Newsletter"
MOST = 300  # new signups to add in one morning, so a spam bot can't fill the list


def call(url, headers, body=None, method=None):
    request = urllib.request.Request(url, data=json.dumps(body).encode() if body is not None else None, method=method,
                                     headers={"Content-Type": "application/json", "User-Agent": "newsletter/1.0", **headers})
    with urllib.request.urlopen(request, timeout=30) as reply:
        return json.loads(reply.read() or b"{}")


def resend(path, body=None, method=None):
    time.sleep(0.6)  # Resend allows a couple of requests a second
    return call("https://api.resend.com" + path, {"Authorization": "Bearer " + os.environ["RESEND_API_KEY"]}, body, method)


def firebase():
    """A function that reads and clears the signup folder."""
    from google.auth.transport.requests import Request
    from google.oauth2 import service_account
    info = json.loads(os.environ["FIREBASE_KEY"])
    login = service_account.Credentials.from_service_account_info(info, scopes=["https://www.googleapis.com/auth/datastore"])
    login.refresh(Request())
    base = "https://firestore.googleapis.com/v1/"
    folder = f"projects/{info['project_id']}/databases/(default)/documents/subscribers"
    return lambda path=folder + f"?pageSize={MOST}", method=None: call(base + path, {"Authorization": "Bearer " + login.token}, method=method)


def newsletter_list():
    found = [s["id"] for s in resend("/segments")["data"] if s["name"] == LIST]
    return found[0] if found else resend("/segments", {"name": LIST})["id"]


def add_signups(store, segment):
    added = bad = 0
    for signup in store().get("documents", []):
        address = signup["fields"]["email"]["stringValue"].strip().lower()
        if address.endswith("@example.com"):  # a test, never a real person
            store(signup["name"], "DELETE")
            print("Cleared a test signup.")
            continue
        person = "/contacts/" + urllib.parse.quote(address, safe="@")
        try:
            try:
                resend("/contacts", {"email": address, "unsubscribed": False, "segments": [{"id": segment}]})
            except urllib.error.HTTPError as problem:
                if problem.code not in (400, 409, 422):
                    raise
                # Already known: they're signing up again, so turn their emails back on
                resend(person, {"unsubscribed": False}, "PATCH")
                resend(f"{person}/segments/{segment}", {}, "POST")
            added += 1
        except urllib.error.HTTPError as problem:
            if problem.code not in (400, 404, 409, 422):
                raise
            bad += 1  # not a real address
        store(signup["name"], "DELETE")
    print(f"New signups: {added}. Skipped: {bad}.")


def email(trend, day):
    link, title = f"{SITE}t/{day}/?from=email", html.escape(trend["title"])
    font = "font-family:Helvetica,Arial,sans-serif;color:#111"
    story = "\n".join(f'<p style="{font};font-size:17px;line-height:1.55;margin:0 0 12px">{html.escape(line)}</p>' for line in trend["text"].split("\n"))
    second = f'<p style="{font};font-size:18px;margin:24px 0 0"><strong>{html.escape(trend["more"][0]["title"])}</strong></p>\n<p><a href="{link}"><img src="{SITE}data/trends/{day}-graph2.png" alt="The second graph" width="600" style="width:100%;max-width:600px;height:auto;border:0"></a></p>\n' if (DAYS / f"{day}-graph2.png").exists() else ""
    return f"""<div style="max-width:600px;margin:0 auto;padding:8px 4px">
<p style="{font};font-size:15px;margin:0 0 6px"><strong>Stat of the day</strong> {day:%A, %B} {day.day}</p>
<h1 style="{font};font-size:28px;line-height:1.2;margin:0 0 12px">{title}</h1>
{story}
<p><a href="{link}"><img src="{SITE}data/trends/{day}.png" alt="Chart: {title}" width="600" style="width:100%;max-width:600px;height:auto;border:0"></a></p>
{second}<p style="{font};font-size:17px"><a href="{link}" style="color:#111">See it on the site and how we got it</a></p>
<p style="{font};font-size:13px;color:#666;margin-top:36px">You signed up for this at <a href="{SITE}?from=email" style="color:#666">hoopothesiscbb.com</a>. <a href="{{{{{{RESEND_UNSUBSCRIBE_URL}}}}}}" style="color:#666">Unsubscribe</a></p></div>"""


def signups_only():
    """Move new signups over without sending anything."""
    if not os.environ.get("FIREBASE_KEY"):
        return print("No Firebase key yet, so signups can't be added.")
    try:
        segment = newsletter_list(); add_signups(firebase(), segment)
        print("On the list in Resend:", len(resend(f"/segments/{segment}/contacts?limit=100")["data"]), "(counts up to 100)")
    except urllib.error.HTTPError as problem:  # which service and what it said, never who
        sys.exit(f"Signups weren't added: {urllib.parse.urlparse(problem.url).netloc} answered {problem.code}.")


def status():
    """Say how the latest emails went: counts only, never who."""
    segment = newsletter_list(); people = resend(f"/segments/{segment}/contacts?limit=100")["data"]
    print(f"On the list: {len(people)} ({sum(bool(p.get('unsubscribed')) for p in people)} unsubscribed)")
    try:  # rewritten links and hidden pixels make mail look like an ad
        for d in resend("/domains")["data"]: d = resend(f"/domains/{d['id']}"); print(" | ".join(f"{k}: {d.get(k)}" for k in ("name", "status", "open_tracking", "click_tracking")), "|", [(r.get("record"), r.get("type"), r.get("status")) for r in d.get("records", [])])
    except urllib.error.HTTPError as problem: print("Couldn't look at the domain:", problem.code)
    for b in resend("/broadcasts?limit=5")["data"]:
        b = resend(f"/broadcasts/{b['id']}")
        print(" | ".join(f"{k}: {b.get(k)}" for k in ("name", "status", "scheduled_at", "sent_at")), "| goes to this list:", segment in (b.get("segment_id"), b.get("audience_id")))
    try:
        sent = resend("/emails?limit=100")["data"]; count = {}
        for e in sent:
            key = (str(e.get("created_at"))[:13], e.get("subject"), e.get("last_event")); count[key] = count.get(key, 0) + 1
        for key, n in sorted(count.items(), key=str): print(n, *key, sep=" | ")
    except urllib.error.HTTPError as problem:
        print("Couldn't look at single emails:", problem.code)


def main(draft=False, now=None):
    if not os.environ.get("RESEND_API_KEY"):
        return print("No newsletter key yet, so no email.")
    if "--signups" in sys.argv:
        return signups_only()
    if "--status" in sys.argv:
        return status()
    now = now or datetime.now(ZoneInfo("America/New_York"))
    day = now.date()
    if draft:
        day = datetime.strptime(max(p.stem for p in DAYS.glob("2*.json")), "%Y-%m-%d").date()
    file = DAYS / f"{day}.json"
    if not file.exists():
        return print("No trend for today, so no email.")
    trend, name, segment = json.loads(file.read_text()), f"Hoopothesis {day}", newsletter_list()
    body = {"segment_id": segment, "from": FROM, "subject": trend["title"], "preview_text": trend["text"].replace("\n", " ")[:140],
            "name": name, "html": email(trend, day), "text": trend["text"].replace("\n", "\n\n") + f"\n\n{SITE}t/{day}/\n\nUnsubscribe: {{{{{{RESEND_UNSUBSCRIBE_URL}}}}}}"}
    if os.environ.get("REPLY_TO"):
        body["reply_to"] = [os.environ["REPLY_TO"]]
    if draft:
        if os.environ.get("FIREBASE_KEY"):
            add_signups(firebase(), segment)
        else:
            print("No Firebase key yet, so signups can't be added.")
        resend("/broadcasts", {**body, "name": "DRAFT " + name, "send": False})
        return print("Saved a draft in Resend. Nothing was sent.")
    if now.hour >= 12:
        print("It's past noon, so no email today.")
        return signups_only()
    # If this check fails the script stops, because no email is better than two
    if any(b.get("name") == name for b in resend("/broadcasts?limit=100")["data"]):
        return print("Today's email already went out.")
    trouble = None
    try:
        if os.environ.get("FIREBASE_KEY"):
            add_signups(firebase(), segment)
    except Exception as problem:  # everyone already on the list still gets today's email
        trouble = type(problem).__name__
    if not resend(f"/segments/{segment}/contacts")["data"]:
        return print("Nobody has signed up yet, so no email.")
    at = max(now.replace(hour=10, minute=0, second=0, microsecond=0), now + timedelta(minutes=2))
    resend("/broadcasts", {**body, "send": True, "scheduled_at": at.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")})
    print(f"Email set for {at:%H:%M} Eastern.")
    if trouble:
        sys.exit(f"New signups weren't all added ({trouble}). They'll be tried again tomorrow.")


if __name__ == "__main__":
    main("--draft" in sys.argv)
