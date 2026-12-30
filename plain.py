"""What the words on every graph mean, for someone who has never looked at basketball stats.

The bot labels a graph with the exact stat. Just before the site is built, clear() swaps in plain words, puts the
exact meaning under them in small print. Everything the site has ever
shown goes through here, so changing a line below changes every graph that uses it.
"""
import re

poss = lambda name: name + ("’" if name.endswith("s") else "’s")

TRIPS = "Per 100 trips down the court. A game is about 70"
TRUE = "True shooting: extra credit for threes and free throws"
SAME_SHOTS = "On 100 of the same shots each team takes"
WORDS = {  # the exact label: (plain words that say what the number is, small print)
    # how good a team is
    "Points better than an average team, per 100 possessions": ("Points better than an average team", TRIPS),
    "Offense: points better than average per 100 possessions": ("Offense: points better than average", TRIPS),
    "Offense: points above average per 100 possessions": ("Offense: points better than average", TRIPS),
    "Defense: points better than average per 100 possessions": ("Defense: points better than average", TRIPS),
    "Points better than an average D1 team, per 100 possessions": ("Points better than an average D1 team", TRIPS),
    "Average scoring margin, in points per game": ("Points they win by, on average", "Below 0 means they usually lose"),
    "Share of games won": ("Percent of games they win", ""),
    "Better or worse than last year’s rating predicts (points per 100 possessions)": ("Points better or worse than expected", "Per 100 trips down the court, going by last year"),
    "How much better or worse they were later (points per 100 possessions)": ("Points better or worse after that", "Per 100 trips down the court"),
    # shooting
    "Points per 100 shots an average team would score on the same shots": ("Points an average D1 team would score", SAME_SHOTS),
    "Points per 100 shots the average top 25 team would score on the same shots": ("Shot quality", "Points the average top 25 team would score on 100 of each team’s shots, based on where they’re taken"),
    "Points scored per 100 shots": ("Points", "Scored on 100 shots, not counting free throws"),
    "Shot quality (points per 100 shots), up to this date last season": ("Points an average team would score on their shots, by this date", "Last season, on 100 shots"),
    "Shot quality (points per 100 shots), rest of the season": ("Points an average team would score on their shots, after that", "On 100 shots"),
    "Shot making (points per 100 shots), up to this date last season": ("Points above or below an average team, by this date", "Last season, on 100 shots"),
    "Shot making (points per 100 shots), rest of the season": ("Points above or below an average team, after that", "On 100 shots"),
    "Extra shots per game, compared with the opponent": ("Extra shots they get per game", "Their shots minus the other team’s, counting trips to the line"),
    "Shooting edge: points per 100 shots, compared with the opponent": ("Extra points they get on 100 shots", "Their points on 100 shots minus the other team’s"),
    "Share of shots that are threes": ("Percent of their shots that are threes", ""),
    "Two-point percentage": ("Percent of twos they make", ""),
    "Three-point percentage": ("Percent of threes they make", ""),
    "Three-point % by opponents": ("Percent of threes the other team makes", "Lower is better"),
    "Three-point % by opponents, up to this date": ("Percent of threes the other team made by this date", ""),
    "Three-point % by opponents, rest of the season": ("Percent of threes the other team made after that", ""),
    "Opponents’ three-point % compared with average, past seasons": ("Percent of threes the other team made, compared with average", "Teams from past seasons, grouped by how they started"),
    "Free throw percentage": ("Percent of free throws they make", ""),
    "Free throws per 100 shots": ("Free throws they take for every 100 shots", ""),
    "Share of baskets that are assisted": ("Percent of baskets that come off a pass", ""),
    "Free throw % this year": ("Percent of free throws made this year", ""),
    "Three-point % next year": ("Percent of threes made next year", ""),
    "Three-point % the rest of the season": ("Percent of threes made after that", "The rest of the season"),
    "Share of all D1 shots": ("Percent of all D1 shots", ""),
    "Attempts per game": ("Shots per game", "The average team, makes and misses"),
    # everything else a team does
    "Share of its own misses a team rebounds": ("Percent of their own misses they get back", "Offensive rebounds"),
    "Turnovers per 100 possessions": ("Turnovers per 100 trips down the court", ""),
    "Turnovers forced per 100 possessions": ("Turnovers they force", "Per 100 trips down the court"),
    "Pace: possessions per game": ("Trips down the court per game", "More trips means a faster team"),
    "Possessions per game": ("Trips down the court per game", "More trips means faster games"),
    "Points per 100 possessions": ("Points per 100 trips down the court", "A game is about 70 trips"),
    "How long a team takes to shoot, in seconds": ("Seconds they take to shoot", "The average shot"),
    "How long its opponents take to shoot, in seconds": ("Seconds the other team takes to shoot", "The average shot"),
    "Seconds opponents waited, up to this date": ("Seconds the other team took, by this date", "Before the average shot"),
    "Seconds opponents waited, rest of the season": ("Seconds the other team took after that", "Before the average shot"),
    "10-0 runs per game": ("10-0 runs they go on per game", "10 or more points in a row"),
    "10-0 runs allowed per game (lower is better)": ("10-0 runs they give up per game", "Lower is better"),
    "Conference games won by the home team": ("Percent of games the home team wins", "Conference games"),
    "Share of minutes played by transfers": ("Percent of minutes played by transfers", "The average team"),
    # players
    "Share of his team’s trips that end with him (shot, free throws or turnover)": ("Percent of his team’s plays that end with him", "His shot, free throws or turnover, while he’s in the game"),
    "True shooting %: scoring per shot, counting threes and free throws": ("Shooting percentage", TRUE),
    "Game Score: the whole box score in one number (10 is solid, 20 is star level)": ("Game Score", "His whole box score in one number. 10 is solid, 20 is a star"),
    "Baskets one player set up for the other": ("Baskets together", "One passed, the other scored"),
    "Baskets he set up": ("Baskets he set up", "His assists, by who scored"),
    "Share of the team’s points from its top scorer": ("Percent of the team’s points from its top scorer", "Farther left means they share the scoring"),
    # one game at a time
    "Every game this season, in order": ("Every game so far, in order", ""),
    "Points the winner should have won by": ("Points the winner should have won by", "Going by both teams’ seasons and who was at home. Below 0 means it should have lost"),
    "Points the winner did win by": ("Points the winner really won by", ""),
    "Points they won by": ("Points they won by", ""),
    "Share of games with that many lead changes": ("Percent of games", "By how many times the lead changed hands"),
    "Points won or lost by": ("Points they won or lost by", "Below 0 is a loss"),
    "Points scored per 100 possessions": ("Points per 100 trips down the court", "A game is about 70 trips"),
    "Points better than average per 100 possessions, at each end": ("Points better than an average team", TRIPS),
    "Points in a row": ("Points in a row", "Without the other team scoring"),
    "Points": ("Points", "In that game"), "Rebounds": ("Rebounds", "In that game"), "Assists": ("Assists", "In that game"), "Steals": ("Steals", "In that game"), "Blocks": ("Blocks", "In that game"), "Threes made": ("Threes made", "In that game"),
    "Minutes played": ("Minutes into the game", "Halftime is at 20"),
    "Minutes behind per second half": ("Minutes behind in the average second half", ""), "Minutes behind per game": ("Minutes behind in the average game", ""),
    "Minutes into every game this season": ("Minutes into the game", "Each row is one game. Darker means by more points"),
    "Games won, by the most the team was ever down": ("Percent of games they still won", "By the most points they were ever down"),
    "Wins against D1 teams this season": ("Wins", "Against D1 teams this season"),
    "Points ahead or behind at halftime": ("Points ahead or behind at halftime", "Below 0 means they were losing"),
    "Points ahead or behind with 5 minutes left": ("Points ahead or behind with 5 minutes left", "Below 0 means they were losing"),
    "Points ahead or behind without free throws": ("Points won or lost by, without free throws", "Below 0 is a loss"),
    "Points ahead or behind with threes worth two": ("Points won or lost by, with threes worth two", "Below 0 is a loss"),
    "Games won, by the longest a team went without scoring": ("Percent of games they won", "By the longest they went without scoring in the game"),
    # the tests, and the big questions
    "Shot making, points per 100 shots": ("Points above or below an average team", "On 100 of the same shots"),
    "Shot quality, compared with the average team": ("How good the shots are, compared with average", "Points an average team would score on 100 of them"),
    "Percent of shots that come from here": ("Percent of all their shots", ""),
    "Points per 100 shots, by how long the team had the ball": ("Points per 100 shots", "By how long they had the ball before shooting"),
    "Percentile among D1 teams this season (100 is the most)": ("Where they rank in D1", "0 is the least of any team, 50 is the middle, 100 is the most"),
    "Percentile among D1 rotation players this season (100 is the most)": ("Where they rank in D1", "0 is the least of any player, 50 is the middle, 100 is the most"),
    "Percentile among D1 rotation players that season (100 is the most)": ("Where they ranked in D1", "0 is the least of any player, 50 is the middle, 100 is the most"),
    "Points better or worse than the opponent over the next 3 minutes": ("Points won or lost by, over the next 3 minutes", "On average"),
    "Points gained by calling timeout": ("Points gained by calling timeout", "Over the next 3 minutes. 0 means it did nothing"),
    "Seconds left in the half when the shot goes up": ("Seconds left in the half when they shoot", ""),
    "Points better than the opponent by halftime": ("Points won by, from there to halftime", "On average"),
    "Points gained by going early, each season": ("Points gained by shooting early", "Compared with teams that waited"),
    "Points better after halftime, in odd-numbered games": ("Points better after halftime: games 1, 3, 5…", ""),
    "Points better after halftime, in even-numbered games": ("Points better after halftime: games 2, 4, 6…", ""),
    "Link between odd and even games (1 is perfect)": ("How well half their games predict the other half", "0 is pure luck, 1 is a perfect match"),
    "Minutes left in the second half": ("Minutes left in the game", ""),
    "Chance the leading team wins": ("Percent of games the team ahead won", "Since 2006"),
    "Chance of beating an equally good team with an edge in this (50% is a coin flip)": ("Percent of games won by the team with more of this", "NCAA tournament, against a team that’s just as good. 50% is a coin flip"),
    "How often teams that did this beat expectations (50% is a coin flip)": ("Percent of teams that were better than expected", "50% is a coin flip"),
    "How well this year predicts next year (0 is random, 100 is perfect)": ("How well this year predicts next year", "0 is random, 100 is a perfect match"),
    "Average true shooting %, by share of trips that end with the player": ("Shooting percentage, by how many of the team’s plays end with him", TRUE),
    "Share of teams that reached the Sweet 16, by 10-0 run gap on this date": ("Percent that reached the Sweet 16", "Teams grouped by 10-0 runs they went on minus runs they gave up"),
    "Chance of making the Final Four": ("Chance of making the Final Four", ""), "Share of those teams that made the Final Four": ("Percent that made the Final Four", "Teams at that rank on this date"),
    "Season by season": ("Season", ""),
    "Rebounds against each opponent": ("Rebounds compared with the opponent", ""),
    "Rebounds against its opponents": ("Rebounds compared with its opponents", "Per game, at this point in each season"),
    "Steals a season": ("Steals", "Per game, at this point in each season"),
    "Threes taken a season": ("Threes it takes", "Per game, at this point in each season"),
    "Points ahead a season": ("Points it wins by", "Per game, at this point in each season"),
    "Free throws a season": ("Free throws it takes", "Per game, at this point in each season"),
    "Points he scores": ("Points he scores", "Per game"),
    "Points off his passes": ("Points teammates score off his passes", "Per game"),
    "Minutes ahead per 40 minutes": ("Minutes they’re ahead in an average game", "A full circle is all 40 minutes"),
    "Minutes ahead per 40 minutes, top 12 in the country": ("Minutes they’re ahead in an average game", "A full circle is all 40 minutes"),
    "Biggest deficit at any moment this season": ("Most points they’ve been down by", "At any moment in any game this season"),
    "Season": ("Season", ""),
}
OBVIOUS = {"Assists per game", "Steals per game", "Blocks per game", "Rebounds per game", "Points per game", "Threes per game", "Threes made per game"}  # these already say it
PATTERNS = [  # labels with a date, a season or a team inside
    (r"Every (.+) team", lambda m: (m[0], "")),
    (r"(.+)’s lead", lambda m: (f"{poss(m[1])} lead, in points", "Below 0 means they’re behind")),
    (r"End of (\S+): points better than an average team, per 100 possessions", lambda m: ("Points better than average last season", f"Per 100 trips down the court, at the end of {m[1]}")),
    (r"(Through .+): points better than an average team, per 100 possessions", lambda m: ("Points better than average now", f"Per 100 trips down the court, {m[1][0].lower() + m[1][1:]}")),
    (r"(.+): points better than an average team, per 100 possessions", lambda m: ("Points better than average a year later", "Per 100 trips down the court")),
    (r"Three-point % (.+)", lambda m: ("Percent of threes made so far", f"{m[1][0].upper() + m[1][1:]}")),
    (r"(.+), compared with that season’s average", lambda m: (plain(m[1])[0], "Above or below that season’s average")),
]
READ = {  # one line only where the graph means something you can't see from its labels, by what's on the bottom and the side
    ("Points better after halftime: games 1, 3, 5…", "Points better after halftime: games 2, 4, 6…"): "If some teams really were second-half teams, the dots would climb from the lower left to the upper right.",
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
    """The line above a graph, or nothing. Most graphs don't need one."""
    return c["hint"] if "hint" in c else READ.get((c["x"]["label"], c["y"]["label"]), "") if "x" in c else ""


def clear(chart):
    """Put a graph in plain words. Safe to run twice."""
    if chart["type"] == "court" or chart.get("read") is not None: return chart | {"read": reading(chart)}
    c = dict(chart)
    if "xlabel" in c: c["xlabel"], c["xsmall"] = plain(c["xlabel"])
    else:
        for k in "xy": big, small = plain(c[k]["label"]); c[k] = c[k] | {"label": big, "small": small}
    return c | {"read": reading(c)}
