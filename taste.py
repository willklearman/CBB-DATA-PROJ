"""Will's taste, so the bot looks for what he'd pick. TASTE.md says it in words; this is how the bot uses it.

trends/reactions.json is a list of graphs he's been shown and what he said: 2 loved it, 1 liked it, -1 didn't, -2 hated it.
Each has a few traits. From that the bot works out how many points each trait is worth, and every new idea gets the points
for the traits it has. Adding a reaction to the list is all it takes to teach it something new. No AI, so it's free.

    python taste.py    show what it has learned
"""
import json
from pathlib import Path
import numpy as np

SEEN = Path(__file__).parent / "trends" / "reactions.json"
CAREFUL, WORTH, MOST = 2, 9, 18  # how many reactions it takes to trust a trait, points for each step of liking, and the most taste can add or take away

ONE_GAME = {"comeback", "big night", "upset", "wild game", "dry spell"}
PLAYER = {"player record", "twin", "hot shooter", "heavy load", "rare mix", "duo", "bench", "big night", "point guards"}
INSIDE = {"deep holes", "in front", "shot clock", "shot map", "runs", "whole season", "comeback", "wild game", "dry spell", "point guards"}  # time, distance or the score as it moves, not a box score
SHOTS = {"shot map", "shot clock", "shot making", "shot quality"}
RANKING = {"team record", "mover", "luck", "conference", "balance", "rule breaker"}  # season averages and our own ratings
IMAGINED = {"what if", "champion check"}  # didn't happen, or hasn't yet
TWO_TEAMS = {"chain", "one of a kind", "twin"}  # puts two teams or players together that have nothing to do with each other
LEAGUE = {"deep holes", "in front"}  # everyone in a conference on one graph


def traits(i):
    kind, out = i["kind"], []
    if kind in LEAGUE: out.append("whole league")
    elif kind in PLAYER: out.append("player")
    elif str(i.get("subject", "")).isdigit() and kind not in ONE_GAME: out.append("one team")
    for name, kinds in (("one game", ONE_GAME), ("inside the game", INSIDE), ("shots", SHOTS), ("ranking", RANKING), ("imagined", IMAGINED), ("two teams", TWO_TEAMS)):
        if kind in kinds: out.append(name)
    return out


def learn():
    """Points for each trait. A trait he's only reacted to once counts for less than one he's reacted to ten times."""
    R = json.loads(SEEN.read_text()); names = sorted({t for r in R for t in r["traits"]})
    X = np.array([[t in r["traits"] for t in names] for r in R], float); y = np.array([r["said"] for r in R], float)
    return dict(zip(names, WORTH * np.linalg.solve(X.T @ X + CAREFUL * np.eye(len(names)), X.T @ y)))


try: POINTS = learn()
except Exception as e: POINTS = {}; print("Couldn’t read trends/reactions.json, so picking without taste today:", repr(e))  # never costs us the day
def points(i): return float(np.clip(sum(POINTS.get(t, 0) for t in traits(i)), -MOST, MOST))
def why(i): return f"{points(i):+.0f} for taste ({', '.join(traits(i)) or 'nothing we have a feel for'})"


def problems(i):
    """What he's said a flat no to. The editor turns these down."""
    out, said = [], (i["title"] + " " + i["text"]).lower()
    if i["kind"] in TWO_TEAMS: out.append("puts two teams or players together that have nothing to do with each other")
    if any(w in said for w in ("attendance", "sold out", "sellout", "fans show up")): out.append("is about crowds")
    return out


if __name__ == "__main__":
    for t, p in sorted(POINTS.items(), key=lambda x: -x[1]): print(f"{p:+6.1f}  {t}")
