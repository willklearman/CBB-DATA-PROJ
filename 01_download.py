"""Step 1: download raw data (one file per season per table).

Source: the sportsdataverse project, which publishes ESPN's men's college
basketball data as free Parquet files. Parquet is like a CSV, but compressed
and much faster to read.

Run:  python 01_download.py            (gets whatever you don't have yet)
      python 01_download.py --refresh  (also re-downloads the current season)
Add --recent-plays to skip play-by-play before 2026. It's 90% of the size, and only
recent seasons have the full shot locations the website uses.
"""
import sys
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

BASE = "https://github.com/sportsdataverse/sportsdataverse-data/releases/download"
# our name -> (folder on GitHub, file prefix)
TABLES = {
    "schedule":   ("espn_mens_college_basketball_schedules", "mbb_schedule"),
    "team_box":   ("espn_mens_college_basketball_team_boxscores", "team_box"),
    "player_box": ("espn_mens_college_basketball_player_boxscores", "player_box"),
    "pbp":        ("espn_mens_college_basketball_pbp", "play_by_play"),
}
# a season is named for the year it ENDS (2027 = 2026-27) and starts in November
FIRST, LAST = 2006, date.today().year + (date.today().month >= 11)
RAW = Path(__file__).parent / "data" / "raw"


def fetch(job):
    table, season = job
    folder, prefix = TABLES[table]
    out = RAW / table / f"{season}.parquet"
    if out.exists() and not ("--refresh" in sys.argv and season == LAST):
        return True
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".part")  # so a half-finished download never looks finished
    try:
        urllib.request.urlretrieve(f"{BASE}/{folder}/{prefix}_{season}.parquet", tmp)
        tmp.rename(out)
        print(f"  {table} {season}: {out.stat().st_size / 1e6:.1f} MB", flush=True)
        return True
    except Exception as e:
        tmp.unlink(missing_ok=True)
        if season == LAST and getattr(e, "code", None) == 404 and not out.exists():
            print(f"  {table} {season}: not published yet", flush=True)
            return True
        print(f"  FAILED {table} {season}: {e}", flush=True)


jobs = [(t, s) for t in TABLES for s in range(FIRST, LAST + 1)
        if not (t == "pbp" and s < 2026 and "--recent-plays" in sys.argv)]
with ThreadPoolExecutor(6) as pool:
    ok = all(list(pool.map(fetch, jobs)))
if not ok:
    sys.exit("Some downloads failed. Run this again to retry them.")
print("Done.")
