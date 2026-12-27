"""Email today's trend to everyone on the newsletter, through Kit (kit.com).

python 07_newsletter.py          schedule today's email for 7 AM Eastern (or right away if it's past 7)
python 07_newsletter.py --draft  save a draft in Kit and send nothing, to see how it looks

Needs KIT_API_KEY, which lives in the GitHub repository's secrets. Without it, this does nothing.
"""
import html, json, os, sys, urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

API = os.environ.get("KIT_API", "https://api.kit.com/v4")
SITE = "https://hoopothesiscbb.com/"
DAYS = Path(__file__).parent / "trends" / "days"


def kit(path, body=None):
    request = urllib.request.Request(
        API + path, data=json.dumps(body).encode() if body else None,
        headers={"X-Kit-Api-Key": os.environ["KIT_API_KEY"], "Content-Type": "application/json", "Accept": "application/json"})
    with urllib.request.urlopen(request, timeout=30) as reply:
        return json.load(reply)


def email(trend, day):
    link, title = f"{SITE}t/{day}/", html.escape(trend["title"])
    font = "font-family:Helvetica,Arial,sans-serif;color:#1a1433"
    return f"""<p style="{font};font-size:14px;color:#4a37b0"><strong>{day:%A, %B} {day.day}</strong></p>
<h1 style="font-family:Georgia,serif;color:#1a1433;font-size:32px;line-height:1.15;margin:0 0 14px">{title}</h1>
<p style="{font};font-size:17px;line-height:1.55">{html.escape(trend["text"])}</p>
<p><a href="{link}"><img src="{SITE}data/trends/{day}.png" alt="Chart: {title}" width="600" style="width:100%;max-width:600px;height:auto;border:0"></a></p>
<p style="{font};font-size:17px"><a href="{link}" style="color:#4a37b0"><strong>See the full chart and the data</strong></a></p>"""


def main(draft=False, now=None):
    if not os.environ.get("KIT_API_KEY"):
        return print("No newsletter key yet, so no email.")
    now = now or datetime.now(ZoneInfo("America/New_York"))
    day = now.date()
    if draft:
        day = datetime.strptime(max(p.stem for p in DAYS.glob("2*.json")), "%Y-%m-%d").date()
    file = DAYS / f"{day}.json"
    if not file.exists():
        return print("No trend for today, so no email.")
    trend, name = json.loads(file.read_text()), f"Hoopothesis {day}"
    body = {"subject": trend["title"], "preview_text": trend["text"][:140], "description": name,
            "content": email(trend, day), "public": False}
    if draft:
        kit("/broadcasts", {**body, "description": "DRAFT " + name})
        return print("Saved a draft in Kit. Nothing was sent.")
    if now.hour >= 12:
        return print("It's past noon, so no email today.")
    # If this check fails the script stops, because no email is better than two
    if any(b.get("description") == name for b in kit("/broadcasts?per_page=50")["broadcasts"]):
        return print("Today's email already went out.")
    at = max(now.replace(hour=7, minute=0, second=0, microsecond=0), now + timedelta(minutes=2))
    kit("/broadcasts", {**body, "send_at": at.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")})
    print(f"Email set for {at:%H:%M} Eastern.")


if __name__ == "__main__":
    main("--draft" in sys.argv)
