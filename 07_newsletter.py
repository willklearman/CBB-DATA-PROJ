"""Email today's trend to everyone on the newsletter, through Resend (resend.com).

python 07_newsletter.py          add new signups, then schedule today's email for 10 AM Eastern (or right away if it's past 10)
python 07_newsletter.py --everyone-now  send today's to everyone who doesn't have this version yet, right away
python 07_newsletter.py --draft  add new signups and save a draft in Resend, but send nothing
python 07_newsletter.py --me     send the newest email to Will only (add --try for three test versions, or --gmail to send it from the Gmail account)
python 07_newsletter.py --status  say how the latest emails went (counts only)
python 07_newsletter.py --signups  only move new signups into Resend (runs all day, so the list there stays current)

Signups from the website wait in the private "subscribers" folder in Firebase. This moves them into Resend, which
keeps the list from then on and handles unsubscribing. Never print an email address: these logs are public.

Needs two GitHub repository secrets: RESEND_API_KEY and FIREBASE_KEY. Without the first, this does nothing.
"""
import hashlib, html, json, os, re, sys, time, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

SITE, FROM = "https://hoopothesiscbb.com/", "Will at Hoopothesis <will@hoopothesiscbb.com>"
DAYS, LIST = Path(__file__).parent / "trends" / "days", "Newsletter"
ONE_BY_ONE = 90  # Resend's free plan sends 100 single emails a day, so a longer list goes out as a broadcast again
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
    """Written like a normal email, not a flyer: a big headline, buttons, linked pictures and lots of links send it to Gmail's Promotions tab."""
    link, p = f"{SITE}t/{day}/?from=email", lambda words: f"<p>{words}</p>"
    def graph(end, words):  # the tall picture if there is one, then the wide ones
        name = next((n for n in (f"{day}-mail{end}", f"{day}-graph{end}", f"{day}") if (DAYS / f"{n}.png").exists()), day)
        return p(f'<img src="{SITE}data/trends/{name}.png" alt="{html.escape(words)}" width="600" style="width:100%;max-width:600px;height:auto">')
    out = [graph("", trend["title"]), *(p(html.escape(line)) for line in trend["text"].split("\n"))]
    if trend.get("more"): out += [p(html.escape(trend["more"][0]["title"])), graph("2", trend["more"][0]["title"])]
    out += [p(f'Here’s <a href="{link}">how we got it</a>. You can reply to this and it comes straight to me.'), p("Will"),
            f'<p style="font-size:12px;color:#666">If this went to Promotions, move it to Primary and Gmail will keep it there. <a href="{{{{{{RESEND_UNSUBSCRIBE_URL}}}}}}" style="color:#666">Unsubscribe</a></p>']
    return '<div style="font-size:16px;line-height:1.5">' + "\n".join(out) + "</div>"


def letter(trend, day, to):
    """One person's email. Tested with inbox_test.py: a plain "stat is posted" subject and the automatic tag usually reach Gmail's main inbox.
    The stat's title as the subject, an unsubscribe link, or sending it as a Resend broadcast all land in Promotions."""
    page = email(trend, day); page = page[:page.index('<p style="font-size:12px')] + '<p style="font-size:12px;color:#666">Don’t want these? Reply “stop”.</p></div>'
    return {"from": "Hoopothesis <updates@hoopothesiscbb.com>", "to": [to], "subject": f"The {day:%b} {day.day} stat is posted", "html": page,
            "text": trend["text"].replace("\n", "\n\n") + f"\n\n{SITE}t/{day}/\n\nDon’t want these? Reply “stop”.",
            "reply_to": [a for a in (os.environ.get("GMAIL_ADDRESS", "").strip(), "wsk14@duke.edu") if a], "headers": {"Auto-Submitted": "auto-generated"}}


def stops(people):
    """Take anyone who replied "stop" off the list. Replies come to the site's Gmail, and a star there means it's been handled."""
    import email as mail, email.policy, email.utils, imaplib
    if not (os.environ.get("GMAIL_ADDRESS") and os.environ.get("GMAIL_PASSWORD")): return set()
    box = imaplib.IMAP4_SSL("imap.gmail.com", timeout=30); box.login(os.environ["GMAIL_ADDRESS"].strip(), os.environ["GMAIL_PASSWORD"].replace(" ", "")); gone = set()
    for folder in ("INBOX", '"[Gmail]/Spam"'):
        box.select(folder)
        for n in box.search(None, '(UNFLAGGED SUBJECT "stat is posted")')[1][0].split():
            note = mail.message_from_bytes(box.fetch(n, "(BODY.PEEK[])")[1][0][1], policy=mail.policy.default); who = mail.utils.parseaddr(str(note["From"]))[1].lower()
            body = note.get_body(("plain", "html")); words = re.sub(r"<[^>]+>", " ", body.get_content() if body else "").strip().lower()
            if who in people and re.match(r"\W*(please\s+)?(stop|unsubscribe)\b", words):
                resend(f"/contacts/{urllib.parse.quote(who, safe='@')}", {"unsubscribed": True}, "PATCH"); box.store(n, "+FLAGS", "\\Flagged"); gone.add(who)
    box.logout(); print("Took off the list:", len(gone)); return gone


def one_by_one(trend, day, people, at):
    """Send each person their own email. Safe to run twice: anyone who already has today's is skipped."""
    subject = letter(trend, day, "")["subject"]
    inbox = lambda a: a.lower() if not a.lower().endswith("@gmail.com") else a.lower().split("@")[0].split("+")[0].replace(".", "") + "@gmail.com"  # Gmail ignores dots
    have = {inbox(a) for e in resend("/emails?limit=100")["data"] if e.get("subject") == subject and str(e.get("created_at"))[:10] >= str(day) for a in e.get("to") or []}
    todo, missed = [p for p in people if inbox(p) not in have], 0
    for person in todo:
        try:
            time.sleep(0.6)
            call("https://api.resend.com/emails", {"Authorization": "Bearer " + os.environ["RESEND_API_KEY"], "Idempotency-Key": hashlib.sha256(f"{day}{person}".encode()).hexdigest()},
                 letter(trend, day, person) | {"scheduled_at": at.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")})
        except urllib.error.HTTPError as problem:
            if problem.code != 409: missed += 1  # 409 means this person's copy was already set
    print(f"Email set for {at:%H:%M} Eastern, one by one, to {len(todo) - missed} people. Already had it: {len(people) - len(todo)}. Didn't go: {missed}."); return missed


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


def from_gmail(body, day, people):
    """Send one normal email per person from the site's own Gmail account, with the graph inside the email itself."""
    import smtplib
    from email.message import EmailMessage
    from email.utils import formataddr, make_msgid
    account = os.environ["GMAIL_ADDRESS"].strip()
    page = body["html"][:body["html"].index('<p style="font-size:12px')] + '<p>If you don’t want these anymore, just reply “stop”.</p></div>'
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=30) as post:
        post.login(account, os.environ["GMAIL_PASSWORD"].replace(" ", ""))
        for person in people:
            letter = EmailMessage(); letter["Subject"], letter["From"], letter["To"] = body["subject"], formataddr(("Will at Hoopothesis", account)), person
            letter.set_content(body["text"].split("\n\nUnsubscribe")[0] + "\n\nIf you don’t want these anymore, just reply “stop”.")
            mine, pictures = page, []
            for name in re.findall(re.escape(SITE) + r"data/trends/([\w-]+\.png)", page):
                tag = make_msgid(domain="gmail.com"); mine = mine.replace(f"{SITE}data/trends/{name}", "cid:" + tag[1:-1]); pictures.append((name, tag))
            letter.add_alternative(mine, subtype="html")
            for name, tag in pictures:
                letter.get_payload()[1].add_related((DAYS / name).read_bytes(), "image", "png", cid=tag, filename=name, disposition="inline")
            post.send_message(letter); time.sleep(1)
    print(f"Sent from Gmail to {len(people)} person." if len(people) == 1 else f"Sent from Gmail to {len(people)} people.")


def check_gmail():
    """Did the site's Gmail send, and did anything bounce? Looks only at sent mail and bounce notices, and prints no addresses."""
    import email as mail, imaplib
    account, me = os.environ["GMAIL_ADDRESS"].strip().lower(), os.environ.get("MY_EMAIL", "").strip().lower()
    same = lambda a: a.split("@")[0].split("+")[0].replace(".", "") + "@" + a.split("@")[-1]
    print("GMAIL is Will's own address:", same(account) == same(me))
    box = imaplib.IMAP4_SSL("imap.gmail.com", timeout=30); box.login(account, os.environ["GMAIL_PASSWORD"].replace(" ", ""))
    box.select('"[Gmail]/Sent Mail"', readonly=True); sent = box.search(None, "ALL")[1][0].split()
    for n in sent[-3:]:
        head = mail.message_from_bytes(box.fetch(n, "(BODY.PEEK[HEADER.FIELDS (DATE TO)])")[1][0][1])
        print("GMAIL sent:", head["Date"], "| to the saved address:", me in (head["To"] or "").lower())
    box.select("INBOX", readonly=True); bounces = box.search(None, '(FROM "mailer-daemon")')[1][0].split()
    print("GMAIL bounces:", len(bounces))
    for n in bounces[-3:]:
        words = box.fetch(n, "(BODY.PEEK[])")[1][0][1].decode(errors="replace")
        print("GMAIL bounce codes:", sorted(set(re.findall(r"\b[45]\.\d\.\d{1,3}\b", words)))[:5])
    box.logout()


def only_me(body, day):
    """Send the newest email to Will alone, at the private address in the MY_EMAIL secret, to see which tab it lands in."""
    me = os.environ.get("MY_EMAIL", "").strip().lower()
    if not me:
        sys.exit("There's no MY_EMAIL secret, so nothing was sent.")
    print("Going to an address at", me.split("@")[-1])  # only the part after the @, because these logs are public
    if "--real" in sys.argv:  # exactly what everyone on the list gets
        resend("/emails", letter(json.loads((DAYS / f"{day}.json").read_text()), day, me)); return print("Sent the real one to 1 person.")
    if "--gmail" in sys.argv:
        if not (os.environ.get("GMAIL_ADDRESS") and os.environ.get("GMAIL_PASSWORD")):
            sys.exit("The Gmail secrets aren't there yet, so nothing was sent.")
        return from_gmail(body, day, [me])
    segment = next((s["id"] for s in resend("/segments")["data"] if s["name"] == "Only Will"), None) or resend("/segments", {"name": "Only Will"})["id"]
    try:
        resend("/contacts", {"email": me, "segments": [{"id": segment}]})
    except urllib.error.HTTPError as problem:
        if problem.code not in (400, 409, 422):
            raise
    try:
        resend(f"/contacts/{urllib.parse.quote(me, safe='@')}/segments/{segment}", {}, "POST")
    except urllib.error.HTTPError as problem:
        if problem.code not in (400, 409, 422):
            raise
    people = [p["email"].lower() for p in resend(f"/segments/{segment}/contacts")["data"]]
    if people != [me]:
        sys.exit(f"That list has {len(people)} people on it instead of just Will, so nothing was sent.")
    if "--try" not in sys.argv:
        resend("/broadcasts", {**body, "segment_id": segment, "name": "ONLY WILL " + body["name"], "send": True})
        return print("Sent to 1 person.")
    # Three versions, each missing one more thing, to find out what Gmail reacts to
    foot = body["html"].index('<p style="font-size:12px'); plain = body["html"][:foot] + "</div>"; words = re.sub(r"<p><img[^>]*></p>\n?", "", plain)
    out = '<p style="font-size:12px;color:#666"><a href="{{{RESEND_UNSUBSCRIBE_URL}}}" style="color:#666">Unsubscribe</a></p></div>'
    text = body["text"].split("\n\nUnsubscribe")[0]; one = {"from": body["from"], "to": [me], "reply_to": body["reply_to"], "text": text}
    resend("/broadcasts", {**body, "segment_id": segment, "name": "ONLY WILL test A", "subject": "A: Duke and the easy shots", "html": body["html"][:foot] + out, "send": True})
    resend("/emails", {**one, "subject": "B: Duke at the rim", "html": plain})  # not sent as a newsletter, so Gmail isn't told it's a list
    resend("/emails", {**one, "subject": "C: Why Duke is missing", "html": words})  # and no picture
    print("Sent 3 tests to 1 person.")


def check_me():
    """Is the address in MY_EMAIL one that signed up, or a typo? Says yes or no, never the address."""
    import difflib
    me = os.environ.get("MY_EMAIL", "").strip().lower()
    people = [p["email"].lower() for p in resend(f"/segments/{newsletter_list()}/contacts?limit=100")["data"]]
    print("CHECK on the newsletter list:", me in people)
    print("CHECK looks like an address:", bool(re.fullmatch(r"[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]+", me)))
    if me not in people:
        same = lambda a: a.split("@")[0].split("+")[0].replace(".", "") + "@" + a.split("@")[-1]
        print("CHECK almost the same as one on the list:", bool(difflib.get_close_matches(me, people, 1, 0.9)))
        print("CHECK the same inbox as one on the list:", me.endswith("@gmail.com") and same(me) in map(same, people))
    same = lambda a: a.lower() if not a.lower().endswith("@gmail.com") else a.lower().split("@")[0].split("+")[0].replace(".", "") + "@gmail.com"  # Gmail ignores dots and anything after a +
    kind = lambda a: next((k for k in ("gmail.com", "duke.edu") if a.lower().endswith(k)), "another kind of address"); mail = resend("/emails?limit=100")["data"]
    for e in mail:
        for a in e.get("to") or []:
            if same(a) in (same(me), "wsk14@duke.edu"): print("CHECK", "MINE" if same(a) == same(me) else "DUKE", e.get("created_at"), "|", e.get("subject"), "|", e.get("last_event"))
    for e in mail:  # ones that didn't land, and why. Only what kind of address it is, never whose
        if e.get("last_event") not in ("delivered", "opened", "clicked"):
            more = resend(f"/emails/{e['id']}"); why = {k: v for k, v in more.items() if k not in ("to", "from", "cc", "bcc", "reply_to", "html", "text", "subject", "id", "object", "headers", "tags") and v}
            print("CHECK didn't land:", e.get("subject"), "|", kind((e.get("to") or [""])[0]), "|", re.sub(r"[\w.+-]+@[\w.-]+", "(address)", json.dumps(why))[:400])


def main(draft=False, now=None):
    if not os.environ.get("RESEND_API_KEY"):
        return print("No newsletter key yet, so no email.")
    if "--signups" in sys.argv:
        return signups_only()
    if "--check-gmail" in sys.argv:
        return check_gmail()
    if "--check-me" in sys.argv:
        return check_me()
    if "--status" in sys.argv:
        return status()
    now = now or datetime.now(ZoneInfo("America/New_York"))
    day = now.date()
    me = "--me" in sys.argv
    if draft or me:
        day = datetime.strptime(max(p.stem for p in DAYS.glob("2*.json")), "%Y-%m-%d").date()
    file = DAYS / f"{day}.json"
    if not file.exists():
        return print("No trend for today, so no email.")
    if "--everyone-now" in sys.argv:  # by hand only, when the morning email needs to go out again. Anyone who already got this version is skipped
        trend, segment = json.loads(file.read_text()), newsletter_list()
        people = [p["email"].lower() for p in resend(f"/segments/{segment}/contacts?limit=100")["data"] if not p.get("unsubscribed")]
        if len(people) > ONE_BY_ONE:
            sys.exit("The list is too long to send one by one, so nothing was sent.")
        gone = stops(people); missed = one_by_one(trend, day, [p for p in people if p not in gone], now + timedelta(minutes=2))
        return sys.exit(f"{missed} emails didn't go.") if missed else None
    trend, name, segment = json.loads(file.read_text()), f"Hoopothesis {day}", newsletter_list()
    body = {"segment_id": segment, "from": FROM, "subject": trend["title"], "preview_text": trend["text"].replace("\n", " ")[:140],
            "name": name, "html": email(trend, day), "text": trend["text"].replace("\n", "\n\n") + f"\n\n{SITE}t/{day}/\n\nUnsubscribe: {{{{{{RESEND_UNSUBSCRIBE_URL}}}}}}"}
    body["reply_to"] = [os.environ.get("REPLY_TO") or "wsk14@duke.edu"]  # the address that's on the About page
    if me:
        return only_me(body, day)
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
    people = [p["email"].lower() for p in resend(f"/segments/{segment}/contacts?limit=100")["data"] if not p.get("unsubscribed")]
    if not people:
        return print("Nobody has signed up yet, so no email.")
    try:
        gone = stops(people); people = [p for p in people if p not in gone]
    except Exception as problem:
        trouble = trouble or type(problem).__name__
    at = max(now.replace(hour=10, minute=0, second=0, microsecond=0), now + timedelta(minutes=2))
    if len(people) <= ONE_BY_ONE:
        missed = one_by_one(trend, day, people, at)
        if missed or trouble:
            sys.exit(f"Something needs a look: {missed} emails didn't go, sign-ups or stop replies: {trouble or 'fine'}.")
        return
    resend("/broadcasts", {**body, "send": True, "scheduled_at": at.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")})
    print(f"Email set for {at:%H:%M} Eastern.")
    if trouble:
        sys.exit(f"New signups weren't all added ({trouble}). They'll be tried again tomorrow.")


if __name__ == "__main__":
    main("--draft" in sys.argv)
