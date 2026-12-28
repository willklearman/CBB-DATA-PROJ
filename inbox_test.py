"""Which Gmail tab does each version of the email land in? Run by hand from the "Inbox test" workflow.

Sends several versions of the newest email to the site's own test Gmail and nobody else, waits, then looks up where each one went.
Prints only the version's name and the tab, because these logs are public.
"""
import base64, imaplib, importlib, json, os, re, sys, time, urllib.error
from datetime import date

news = importlib.import_module("07_newsletter")
LOOK = os.environ.get("LOOK", "").strip()  # an earlier run's number: look its emails up again and send nothing
TAG = LOOK or os.environ.get("GITHUB_RUN_NUMBER", "0")
INBOX = os.environ.get("GMAIL_ADDRESS", "").strip()


def versions():
    day = max(p.stem for p in news.DAYS.glob("2*.json"))
    trend = json.loads((news.DAYS / f"{day}.json").read_text()); full = news.email(trend, date.fromisoformat(day))
    foot = full.index('<p style="font-size:12px'); note = full[:foot] + "</div>"  # the same email without the small print
    picture = re.search(r"<p><img[^>]*></p>\n?", note)[0]; words = note.replace(picture, "")
    name = re.search(r"data/trends/([\w-]+\.png)", picture)[1]; plain = trend["text"].replace("\n", "\n\n")
    inside = {"attachments": [{"filename": "graph.png", "content": base64.b64encode((news.DAYS / name).read_bytes()).decode(), "content_id": "graph"}]}
    site, nolink = news.FROM, re.sub(r"<p>Here’s <a.*?</p>\n?", "", note, flags=re.S)
    unsub = {"headers": {"List-Unsubscribe": f"<{news.SITE}>", "List-Unsubscribe-Post": "List-Unsubscribe=One-Click"}}
    small = '<p style="font-size:12px;color:#666">Unsubscribe</p></div>'
    a_list = {"List-Id": "Hoopothesis stat of the day <daily.hoopothesiscbb.com>", "List-Post": "NO", "List-Archive": f"<{news.SITE}#past>", "List-Help": f"<{news.SITE}#about>", "Precedence": "list"}
    unlist = {"List-Unsubscribe": "<mailto:wsk14@duke.edu?subject=stop>"}; when = f"{date.fromisoformat(day):%b} {int(day[-2:])}"
    if os.environ.get("ROUND") == "2": return {  # does Gmail file it under Forums or Updates if it's told plainly that this is a mailing list or an automatic update?
        "1 marked as a list, graph": (site, "[Hoopothesis] Duke at the rim", {"html": note, "headers": a_list}),
        "2 marked as a list, with a way out": (site, "[Hoopothesis] Duke and easy shots", {"html": note, "headers": a_list | unlist}),
        "3 marked as a list, plain words": (site, "[Hoopothesis] Why Duke is missing", {"text": plain + "\n\nWill", "headers": a_list | unlist}),
        "4 list, other address": ("Hoopothesis <daily@hoopothesiscbb.com>", "[Hoopothesis] Duke good looks", {"html": note, "headers": a_list | unlist}),
        "5 automatic update, graph": ("Hoopothesis <updates@hoopothesiscbb.com>", f"The {when} stat is posted", {"html": note, "headers": {"Auto-Submitted": "auto-generated"}}),
        "6 automatic update, plain words": ("Hoopothesis <updates@hoopothesiscbb.com>", f"Hoopothesis: new stat for {when}", {"text": f"The {when} stat is up: {trend['title']}.\n\n{plain}\n\n{news.SITE}", "headers": {"Auto-Submitted": "auto-generated"}}),
    }
    auto, bot = {"Auto-Submitted": "auto-generated"}, "Hoopothesis <updates@hoopothesiscbb.com>"
    stop = lambda page, words: page[:-6] + f'<p style="font-size:12px;color:#666">{words}</p></div>'; bye = 'Don’t want these? Reply “stop”.'
    if os.environ.get("ROUND") == "3":  # which part gets it into Primary, does it work for another day's stat, and can it still have a way out?
        old = sorted(p.stem for p in news.DAYS.glob("2*.json"))[-2]; o = json.loads((news.DAYS / f"{old}.json").read_text()); page = news.email(o, date.fromisoformat(old))
        page = page[:page.index('<p style="font-size:12px')] + "</div>"; was = f"{date.fromisoformat(old):%b} {int(old[-2:])}"
        return {
            "1 another day, same style": (bot, f"The {was} stat is posted", {"html": page, "headers": auto}),
            "2 no automatic tag": (bot, f"{when} stat is posted", {"html": note}),
            "3 stat's title as subject": (bot, "Duke gets great shots. They just don't fall", {"html": note, "headers": auto}),
            "4 date and title": (bot, f"{when} stat: Duke gets great shots", {"html": note, "headers": auto}),
            "5 from will@": (site, f"Stat for {when} is posted", {"html": note, "headers": auto}),
            "6 reply stop": (bot, f"Your {when} stat is posted", {"html": stop(note, bye), "headers": auto}),
            "7 unsubscribe link": (bot, f"Today's stat is posted, {when}", {"html": stop(note, f'<a href="{news.SITE}">Unsubscribe</a>'), "headers": auto | unlist}),
        }
    if os.environ.get("ROUND") == "real":  # what the list really gets, on the last three days
        out = {}
        for d in sorted(p.stem for p in news.DAYS.glob("2*.json"))[-3:]:
            mail = news.letter(json.loads((news.DAYS / f"{d}.json").read_text()), date.fromisoformat(d), INBOX); out[f"real one, {d}"] = (mail["from"], mail["subject"], {k: mail[k] for k in ("html", "text", "headers", "reply_to")})
        return out
    if os.environ.get("ROUND") == "5":  # the automatic tag and the updates@ address together, on three days, then changing one thing at a time
        def real(day, words=True):
            trend = json.loads((news.DAYS / f"{day}.json").read_text()); page = news.email(trend, date.fromisoformat(day)); page = page[:page.index('<p style="font-size:12px')] + "</div>"
            return trend["title"], f"{date.fromisoformat(day):%b} {int(day[-2:])}", stop(page, bye) if words else page
        days = sorted(p.stem for p in news.DAYS.glob("2*.json"))[-3:]; out = {}
        for i, one in enumerate(days, 1):
            title, on, page = real(one); out[f"{i} updates@ and tag, {on}"] = (bot, f"The {on} stat is posted", {"html": page, "headers": auto})
        out["4 same, from will@"] = (site, f"{on} stat is posted", {"html": page, "headers": auto})
        out["5 same, no tag"] = (bot, f"Your {on} stat is posted", {"html": page})
        out["6 same, no stop line"] = (bot, f"Stat for {on} is posted", {"html": real(days[-1], False)[2], "headers": auto})
        out["7 same, bold title first"] = (bot, f"Hoopothesis: {on} stat is posted", {"html": page.replace("<p>", f"<p><strong>{title}</strong></p>\n<p>", 1), "headers": auto})
        return out
    if os.environ.get("ROUND") == "4":  # the exact email for the list, on three different days, plus two ways to get the stat's title into the subject
        def real(day):
            trend = json.loads((news.DAYS / f"{day}.json").read_text()); page = news.email(trend, date.fromisoformat(day))
            return trend["title"], f"{date.fromisoformat(day):%b} {int(day[-2:])}", stop(page[:page.index('<p style="font-size:12px')] + "</div>", bye)
        days = sorted(p.stem for p in news.DAYS.glob("2*.json"))[-3:]; out = {}
        for i, one in enumerate(days, 1):
            title, on, page = real(one); out[f"{i} final, {on}"] = (site, f"The {on} stat is up", {"html": page})
        title, on, page = real(days[-1])
        out["4 title after"] = (site, f"The {on} stat is posted: Duke gets great shots, they just don't fall", {"html": page})
        out["5 title in the first line"] = (site, f"Hoopothesis stat for {on} is posted", {"html": page.replace("<p>", f"<p><strong>{title}</strong></p>\n<p>", 1)})
        out["6 title under the graph"] = (site, f"{on}: the stat is posted", {"html": page.replace("</p>\n<p>", f"</p>\n<p><strong>{title}</strong></p>\n<p>", 1)})
        return out
    return {  # name: (from, subject, what's in it)
        "1 like today's newsletter": (site, trend["title"], {"html": note[:-6] + small, **unsub}),
        "2 no list tag": (site, "Duke at the rim this season", {"html": note}),
        "3 graph inside the email": (site, "Duke and the easy shots", {"html": note.replace(f"{news.SITE}data/trends/{name}", "cid:graph"), **inside}),
        "4 graph, no links": (site, "Why Duke keeps missing", {"html": nolink}),
        "5 words and one link": (site, "Duke gets good looks", {"html": words}),
        "6 plain words only": (site, "Duke is missing a lot", {"text": plain + "\n\nWill"}),
        "7 other address, graph": ("Will Klearman <stats@hoopothesiscbb.com>", "Duke shooting numbers", {"html": note}),
        "8 other address, plain words": ("Will Klearman <stats@hoopothesiscbb.com>", "Something odd about Duke", {"text": plain + "\n\nWill"}),
    }


def send():
    out = {}
    for name, (sender, subject, parts) in versions().items():
        subject = f"{subject} ({TAG})"
        try: news.resend("/emails", {"from": sender, "to": [INBOX], "reply_to": ["wsk14@duke.edu"], "subject": subject, **parts}); out[name] = subject
        except urllib.error.HTTPError as problem: print("TAB", name, "| not sent, error", problem.code)
    return out


def tabs():
    """The exact subject of every email from us in the test Gmail, and its tab. Gmail's own subject search is loose, so read the subjects instead."""
    import email, email.policy
    box = imaplib.IMAP4_SSL("imap.gmail.com", timeout=30); box.login(INBOX, os.environ["GMAIL_PASSWORD"].replace(" ", "")); found = {}
    folders = [("[Gmail]/Spam", "SPAM", ""), *(("[Gmail]/All Mail", c.upper(), f" category:{c}") for c in ("primary", "promotions", "updates", "social", "forums")), ("[Gmail]/All Mail", "ARRIVED, no tab", "")]
    for folder, tab, extra in folders:
        box.select(f'"{folder}"', readonly=True); ids = box.uid("SEARCH", None, "X-GM-RAW", f'"from:hoopothesiscbb.com{extra}"')[1][0].split()
        if not ids: continue
        for part in box.uid("FETCH", b",".join(ids), "(BODY.PEEK[HEADER.FIELDS (SUBJECT)])")[1]:
            if isinstance(part, tuple): found.setdefault(" ".join(str(email.message_from_bytes(part[1], policy=email.policy.default)["Subject"]).split()), []).append(tab)
    box.logout(); return {s: " and ".join(sorted(set(t))) for s, t in found.items()}


def where(sent):
    have = tabs(); return {name: have[subject] for name, subject in sent.items() if subject in have}


if __name__ == "__main__":
    if not INBOX or not INBOX.endswith("@gmail.com"): sys.exit("No test Gmail, so nothing was sent.")
    if LOOK == "all":
        for subject, tab in sorted(tabs().items(), key=lambda x: (x[0][-3:], x[0])): print("TAB", tab, "|", subject)
        sys.exit()
    sent, found = {n: f"{v[1]} ({TAG})" for n, v in versions().items()} if LOOK else send(), {}
    for _ in range(1 if LOOK else 6):
        time.sleep(0 if LOOK else 8); found = where(sent)
        if len(found) == len(sent): break
    for name in sent: print("TAB", name, "|", found.get(name, "not there yet"))
