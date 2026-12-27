"""What the words on every graph mean, for someone who has never looked at basketball stats.

The bot labels a graph with the exact stat. Just before the site is built, clear() swaps in plain words, puts the
exact meaning under them in small print, and adds one line on how to read the graph. Everything the site has ever
shown goes through here, so changing a line below changes every graph that uses it.
"""
import re

poss = lambda name: name + ("’" if name.endswith("s") else "’s")

TRIPS = "over 100 trips down the court each. A game is about 70"
WORDS = {  # the exact label: (plain words, small print)
    # how good a team is
    "Points better than an average team, per 100 possessions": ("How good the team is", f"Points it would beat an average team by {TRIPS}"),
    "Offense: points better than average per 100 possessions": ("How good the offense is", "Points it would score above an average team in 100 trips down the court. A game is about 70"),
    "Offense: points above average per 100 possessions": ("How good the offense is", "Points it would score above an average team in 100 trips down the court. A game is about 70"),
    "Defense: points better than average per 100 possessions": ("How good the defense is", "Points it would give up below an average team in 100 trips down the court. A game is about 70"),
    "Points better than an average D1 team, per 100 possessions": ("How good the conference is", f"Points its average team would beat an average D1 team by {TRIPS}"),
    "Average scoring margin, in points per game": ("How much they win by", "Points scored minus points allowed, per game. Below 0 means they usually lose"),
    "Share of games won": ("How often they win", "Percent of games won"),
    "Better or worse than last year’s rating predicts (points per 100 possessions)": ("Better or worse than expected", "Points per 100 trips down the court, compared with what last year’s rating predicted"),
    "How much better or worse they were later (points per 100 possessions)": ("Better or worse the rest of the season", "Points per 100 trips down the court, compared with their rating at the time"),
    # shooting
    "Shot quality: points an average team would score on 100 of the same shots": ("How good their shots are", "Points an average team would score on 100 shots from the same spots"),
    "Shot making: points above or below an average team on the same 100 shots": ("How well they make them", "Points above or below what an average team would score on those 100 shots"),
    "Shot quality (points per 100 shots), up to this date last season": ("How good their shots were by this date", "Last season. Points an average team would score on 100 of them"),
    "Shot quality (points per 100 shots), rest of the season": ("How good their shots were after that", "Points an average team would score on 100 of them"),
    "Shot making (points per 100 shots), up to this date last season": ("How well they made shots by this date", "Last season. Points above or below average on the same 100 shots"),
    "Shot making (points per 100 shots), rest of the season": ("How well they made shots after that", "Points above or below average on the same 100 shots"),
    "Extra shots per game, compared with the opponent": ("Extra shots they get", "Shots they take minus shots the other team takes, per game. Trips to the free throw line count too"),
    "Shooting edge: points per 100 shots, compared with the opponent": ("How much better they shoot", "Points they score on 100 shots minus what the other team scores on 100"),
    "Share of shots that are threes": ("How many threes they shoot", "Out of every 100 shots, how many are threes"),
    "Two-point percentage": ("Two-point shooting", "Percent of twos that go in"),
    "Three-point percentage": ("Three-point shooting", "Percent of threes that go in"),
    "Free throw percentage": ("Free throw shooting", "Percent of free throws that go in"),
    "Free throws per 100 shots": ("How often they get to the line", "Free throws taken for every 100 shots"),
    "Share of baskets that are assisted": ("How often baskets come off a pass", "Out of every 100 baskets, how many had an assist"),
    "Free throw % this year": ("Free throw shooting this year", "Percent of free throws that went in"),
    "Three-point % next year": ("Three-point shooting next year", "Percent of threes that went in"),
    "Three-point % the rest of the season": ("Three-point shooting after that", "Percent of threes that went in the rest of the season"),
    "Share of all D1 shots": ("Where shots come from", "Percent of all D1 shots"),
    "Attempts per game": ("Shots taken per game", "By the average team, counting makes and misses"),
    # everything else a team does
    "Share of its own misses a team rebounds": ("Offensive rebounding", "When they miss, how often they get the ball back"),
    "Turnovers per 100 possessions": ("How often they lose the ball", "Turnovers in 100 trips down the court"),
    "Turnovers forced per 100 possessions": ("How often they take the ball away", "Turnovers they force in 100 trips down the court"),
    "Pace: possessions per game": ("How fast they play", "Trips down the court per game"),
    "Possessions per game": ("How fast teams play", "Trips down the court per game"),
    "Points per 100 possessions": ("How well teams score", "Points in 100 trips down the court. A game is about 70"),
    "How long a team takes to shoot, in seconds": ("How long they take to shoot", "Seconds on the clock before the average shot"),
    "How long its opponents take to shoot, in seconds": ("How long they make the other team take", "Seconds before the other team’s average shot"),
    "Seconds opponents waited, up to this date": ("How long opponents took by this date", "Seconds before the average shot"),
    "Seconds opponents waited, rest of the season": ("How long opponents took after that", "Seconds before the average shot"),
    "10-0 runs per game": ("10-0 runs they go on", "Per game. That’s 10 or more points in a row"),
    "10-0 runs allowed per game (lower is better)": ("10-0 runs they give up", "Per game. Lower is better"),
    "Conference games won by the home team": ("How often the home team wins", "Percent of conference games"),
    "Share of minutes played by transfers": ("How much transfers play", "Percent of the average team’s minutes"),
    # players
    "Share of his team’s trips that end with him (shot, free throws or turnover)": ("How much his team relies on him", "Percent of trips down the court that end with his shot, free throws or turnover"),
    "True shooting %: scoring per shot, counting threes and free throws": ("How well he shoots", "True shooting: shooting percentage with extra credit for threes and free throws"),
    "Game Score: the whole box score in one number (10 is solid, 20 is star level)": ("Game Score", "His whole box score in one number. 10 is solid, 20 is a star"),
    # one game at a time
    "Every game this season, in order": ("Every game so far, in order", "The logo is the team they played"),
    "Points won or lost by": ("How much they won or lost by", "Points. Bars under 0 are losses"),
    "Points scored per 100 possessions": ("How well they scored", "Points in 100 trips down the court. A game is about 70"),
    "Points better than average per 100 possessions, at each end": ("How good they are at each end", "Points better than an average team in 100 trips down the court"),
    "Points in a row": ("Longest run", "Points in a row without the other team scoring"),
    "Points": ("Points", "In that game"), "Rebounds": ("Rebounds", "In that game"), "Assists": ("Assists", "In that game"), "Steals": ("Steals", "In that game"), "Blocks": ("Blocks", "In that game"), "Threes made": ("Threes made", "In that game"),
    "Minutes played": ("Minutes played", "Halftime is at 20"),
    "Games won, by the most the team was ever down": ("How often they came back to win", "Percent of games won, by the most points they were ever down"),
    # the tests, and the big questions
    "Shot making, points per 100 shots": ("How well teams made their shots", "Points above or below an average team on the same 100 shots"),
    "Shot quality, compared with the average team": ("How good teams’ shots were", "Points per 100 shots, compared with the average team"),
    "Percent of shots that come from here": ("Where their shots come from", "Percent of all their shots"),
    "Points per 100 shots, by how long the team had the ball": ("How much a shot is worth", "Points per 100 shots, by how long the team had the ball first"),
    "Percentile among D1 teams this season (100 is the most)": ("Where they rank in D1", "0 is the least of any team, 50 is the middle, 100 is the most"),
    "Percentile among D1 rotation players this season (100 is the most)": ("Where they rank in D1", "0 is the least of any player, 50 is the middle, 100 is the most"),
    "Percentile among D1 rotation players that season (100 is the most)": ("Where they ranked in D1", "0 is the least of any player, 50 is the middle, 100 is the most"),
    "Points better or worse than the opponent over the next 3 minutes": ("Who won the next 3 minutes", "Points scored minus points allowed, on average"),
    "Points gained by calling timeout": ("Points gained by calling timeout", "Over the next 3 minutes. 0 means it did nothing"),
    "Seconds left in the half when the shot goes up": ("When they shoot", "Seconds left in the half"),
    "Points better than the opponent by halftime": ("How the rest of the half goes", "Points scored minus points allowed, on average"),
    "Points gained by going early, each season": ("Points gained by shooting early", "Compared with teams that waited"),
    "Points better after halftime, in odd-numbered games": ("Better after halftime in half their games", "Points. Games 1, 3, 5 and so on"),
    "Points better after halftime, in even-numbered games": ("Better after halftime in the other half", "Points. Games 2, 4, 6 and so on"),
    "Link between odd and even games (1 is perfect)": ("How well half their games predict the other half", "0 is pure luck, 1 is a perfect match"),
    "Minutes left in the second half": ("Time left", "Minutes left in the second half"),
    "Chance the leading team wins": ("How often the team ahead wins", "Percent of games since 2006"),
    "Chance of beating an equally good team with an edge in this (50% is a coin flip)": ("How often the team with more of this wins", "In the NCAA tournament, against a team that’s just as good. 50% is a coin flip"),
    "How often teams that did this beat expectations (50% is a coin flip)": ("How often they were better than expected", "50% is a coin flip"),
    "How well this year predicts next year (0 is random, 100 is perfect)": ("How well this year predicts next year", "0 is random, 100 is a perfect match"),
    "Average true shooting %, by share of trips that end with the player": ("How well players shoot, by how much their team relies on them", "True shooting: shooting percentage with extra credit for threes and free throws"),
    "Share of teams that reached the Sweet 16, by 10-0 run gap on this date": ("How often they reached the Sweet 16", "Teams grouped by 10-0 runs they went on minus runs they gave up"),
    "Chance of making the Final Four": ("Chance of making the Final Four", ""), "Share of those teams that made the Final Four": ("How often they made the Final Four", "Percent of teams at that rank on this date"),
    "Season": ("Season", "’27 means 2026-27"),
}
OBVIOUS = {"Assists per game", "Steals per game", "Blocks per game", "Rebounds per game", "Points per game", "Threes per game", "Threes made per game"}  # these already say it
PATTERNS = [  # labels with a date, a season or a team inside
    (r"(.+)’s lead", lambda m: (f"{poss(m[1])} lead", "In points. Under 0 means they’re behind")),
    (r"End of (\S+): points better than an average team, per 100 possessions", lambda m: ("How good they were last season", f"Rating at the end of {m[1]}: points better than an average team in 100 trips down the court")),
    (r"(Through .+): points better than an average team, per 100 possessions", lambda m: ("How good they are now", f"The same rating, {m[1][0].lower() + m[1][1:]}")),
    (r"(.+): points better than an average team, per 100 possessions", lambda m: ("How good they were this season", "The same rating, a year later")),
    (r"Three-point % (.+)", lambda m: ("Three-point shooting so far", f"Percent of threes that went in {m[1]}")),
    (r"(.+), compared with that season’s average", lambda m: (plain(m[1])[0], "Above or below that season’s average")),
]
READ = {  # how to read a scatter plot, by what's on the bottom and the side
    ("How good their shots are", "How well they make them"): "Every dot and logo is a team. Farther right means better shots. Higher means more of them are going in.",
    ("Extra shots they get", "How much better they shoot"): "Every dot and logo is a team. Farther right means they get more shots than the other team. Higher means they make more of them.",
    ("10-0 runs they go on", "10-0 runs they give up"): "Every dot and logo is a team. The best spot is the lower right: lots of runs, and not many given up.",
    ("How much his team relies on him", "How well he shoots"): "Every logo is a star player on that team. Farther right means he does more. Higher means he shoots better.",
    ("How good the offense is", "How good the defense is"): "Every dot and logo is a team. Farther right is a better offense. Higher is a better defense.",
    ("How long they take to shoot", "How long they make the other team take"): "Every dot and logo is a team. Farther right means they take their time. Higher means they make the other team take longer.",
    ("How much they win by", "How often they win"): "Every dot and logo is a team. The dashed line is how often teams usually win at that margin. Above it is lucky, below it is unlucky.",
    ("Better after halftime in half their games", "Better after halftime in the other half"): "Every dot is one team in one season. If some teams really were second-half teams, the dots would climb from the lower left to the upper right.",
    ("Three-point shooting so far", "Three-point shooting after that"): "Every dot is a player who started about this hot. Below the dashed line means he cooled off.",
    "How good they were last season": "Every dot and logo is a team. On the dashed line, it’s just as good as last season. Above it is better, below it is worse.",
    "How good the conference is": "Every line is a conference. Higher is better.", "How often the team ahead wins": "Pick a lead, then follow its line to the right as time runs out.",
    "Three-point shooting next year": "Both lines go up, so better free throw shooters make more threes the next year whether they were hot or cold.",
    "How well teams made their shots": "Orange is how last season’s teams started. Blue is how they did after that, and it’s closer to 0.",
    "How good teams’ shots were": "Orange is how last season’s teams started. Blue is how they did after that, and it’s closer to 0.",
    "Where they rank in D1": "The farther right the dot, the more of it they do. The closer two dots are, the more alike they are.",
    "Where they ranked in D1": "The farther right the dot, the more of it they did. The closer two dots are, the more alike they were.",
}


def known(label):
    return label in WORDS or label in OBVIOUS or any(re.fullmatch(p, label) for p, _ in PATTERNS)
def plain(label):
    """Plain words and small print for one label."""
    if label in WORDS: return WORDS[label]
    for pattern, say in PATTERNS:
        if m := re.fullmatch(pattern, label): return say(m)
    return label, ""
def labels(chart):
    """Every label a graph uses, as the bot wrote it."""
    return [] if chart["type"] == "court" else [chart["xlabel"]] if "xlabel" in chart else [chart["x"]["label"], chart["y"]["label"]]


def reading(c):
    """One line on how to read it, or nothing if it's obvious."""
    if c["type"] == "court": return "This is half the court, with the basket at the top. A bigger hexagon means more shots from that spot. Orange spots are better than average, blue spots are worse."
    if "hint" in c: return c["hint"]
    if c["type"] == "cols": return ""
    if "xlabel" in c: return READ.get(c["xlabel"], "")
    x, y, stars = c["x"]["label"], c["y"]["label"], [p for p in c.get("points", []) if p[3] == 1]
    if c["type"] == "dots" and c["x"].get("season"): return f"Every column is a season, and the gray dots are its top 12{' players' if 'teams' not in c.get('legend', [''])[0] else ' teams'}. Higher is better."
    if (x, y) in READ: return READ[x, y]
    if x in READ or y in READ: return READ.get(x) or READ[y]
    if c["type"] != "dots": return ""
    who = "Every dot is a player" if not any(len(p) > 6 for p in c["points"] if p[3] != 1) else "Every dot and logo is a team"
    if c.get("trend") and len(stars) == 1: return f"{who}. The dashed line is what’s normal, and {stars[0][5]} is way off it."
    return "" if c.get("trend") else f"{who}. Farther right and higher up means more of both."


def clear(chart):
    """Put a graph in plain words. Safe to run twice."""
    if chart["type"] == "court" or chart.get("read") is not None: return chart | {"read": reading(chart)}
    c = dict(chart)
    if "xlabel" in c: c["xlabel"], c["xsmall"] = plain(c["xlabel"])
    else:
        for k in "xy": big, small = plain(c[k]["label"]); c[k] = c[k] | {"label": big, "small": small}
    return c | {"read": reading(c)}
