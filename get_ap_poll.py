"""Get the final AP Top 25 for each season and save it to extra/ap_final.csv.

Source: College Poll Archive (collegepollarchive.com). Past polls never change, so the
results are saved in the project and this only needs running once a year, in April:

    python get_ap_poll.py 2027

The site asks robots to wait 10 seconds between pages, so we do.
"""
import csv
import html
import re
import sys
import time
import urllib.request
from pathlib import Path

OUT = Path(__file__).parent / "extra" / "ap_final.csv"
URL = "https://www.collegepollarchive.com/basketball/men/ap/seasons.cfm?seasonid={}"
# their name -> ours, where they differ
ALIASES = {"Connecticut": "UConn", "Miami (FL)": "Miami", "Southern California": "USC", "Mississippi": "Ole Miss",
           "Pitt": "Pittsburgh", "Central Florida": "UCF", "Nevada-Las Vegas": "UNLV", "Louisiana State": "LSU",
           "Virginia Commonwealth": "VCU", "Brigham Young": "BYU", "Texas Christian": "TCU", "Southern Methodist": "SMU",
           "St. Mary's": "Saint Mary's", "Saint Mary's (CA)": "Saint Mary's", "St. Joseph's": "Saint Joseph's"}


def read_poll(page):
    """Pull (rank, team, wins, losses) out of the web page's table."""
    title = re.search(r"<h2>(.*?)</h2>", page).group(1)
    if "Final" not in title:
        return []  # the season isn't over
    rows = []
    for tr in re.findall(r"<tr>(.*?)</tr>", page, re.S):
        rank = re.search(r"<strong>(\d+)</strong>", tr)
        team = re.search(r"teamid=\d+\">(.*?)</a>", tr)
        record = re.search(r">\s*(\d+)-(\d+)\s*</td>", tr)
        if rank and team:  # records are missing on some older pages
            name = html.unescape(team.group(1)).strip()
            rows.append((int(rank.group(1)), ALIASES.get(name, name), *(record.groups() if record else ("", ""))))
    return rows


def save(polls):
    """Add or replace these seasons in the CSV."""
    old = list(csv.reader(OUT.open()))[1:] if OUT.exists() else []
    rows = [r for r in old if int(r[0]) not in polls]
    rows += [(s, *r) for s, rs in polls.items() for r in rs]
    with OUT.open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["season", "ap_rank", "team", "wins", "losses"])
        w.writerows(sorted(rows, key=lambda r: (int(r[0]), int(r[1]), r[2])))


if __name__ == "__main__":
    polls = {}
    for i, season in enumerate(map(int, sys.argv[1:])):
        if i:
            time.sleep(10)
        req = urllib.request.Request(URL.format(season), headers={"User-Agent": "Mozilla/5.0"})
        rows = read_poll(urllib.request.urlopen(req, timeout=30).read().decode("utf8", "replace"))
        print(season, len(rows), "teams")
        if rows:
            polls[season] = rows
    save(polls)
