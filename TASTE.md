# What makes a good stat here

This is how Will picks stats. `taste.py` and `editor.py` follow it on their own every day. Anyone (or any AI) helping by hand should read it first.

## What he's looking for
**You see the graph, you get it in about two seconds, and you want to find your team.** If it needs explaining, it's not the one.

What the ones he loved have in common:
1. **They come from inside the games.** How long you're ahead, how far behind you've been, how far from the rim you shoot, how long you take to shoot. Not season averages, and not our own ratings.
2. **They're in things people already feel:** minutes, points, feet, seconds.
3. **Everybody in a group is on it,** by logo, and one team clearly sticks out. A whole conference is great. So is the top of the whole country.
4. **It's one idea.** Big, clean, few numbers.

5. **On a graph with logos, put logos all over it,** not just the top 25. Good teams bunch up in one corner. People want to find their team, so show every type of team, from Duke to Northern Arizona (`logos` in `lab.py`).

## What he turns down
- **Two teams with nothing to do with each other.** No twins, no "closest match", no "by this logic A is better than B". One team or the whole group.
- **Things that didn't happen.** What-ifs, odds and predictions.
- **One wild game.** A 35-0 run or a crazy final score is fun, but it isn't a stat of the day.
- **A plain ranking.** "4th in free throws" isn't interesting by itself.
- **Crowds and attendance.** Never.
- **Players**, most of the time. Teams first. The exception he loved is a map of the whole country with players’ faces on it (`faces` graph). About 16 faces at most, or it feels cluttered, and names people know over random small-school players, at the bottom too. Keep Jake West on it.
- **Gimmicks.** Oceans, brick walls, basketballs as dots. Make a normal graph interesting, don't dress it up. When in doubt, use bars.
- **Crowded graphs.** Lots of small charts or labels at once.
- **Cutoffs picked to make a stat work.**

## This season next to the past
He asked for stats that mix old seasons with this one. Keep it about **one team this season**, with its own past as the comparison: something it’s doing now that it hasn’t done in 20 years (`then_and_now` in `lab.py`). Stop every season at the same date. The past is only there to show how different this year is, so don’t name old players or tell the story of an old team. Don’t say “never”, because our games only go back to 2005-06.

## Moving graphs (saved for later)
He thinks **a graph that moves through time** would be cool, and sent this as an example: https://x.com/lakecity47/status/2138319726573187457 (nobody working on the bot has been able to open it yet, so ask him what he liked about it).
- Only when time is the point: a season going night by night, or a game going minute by minute.
- It should end on the finished graph, so it still makes sense to someone who only sees the last second, and in the email.
- On X it would have to go up as a video or GIF. The tweet posts a still picture right now.

## How to think about it
1. **Start with a question a fan would ask out loud,** like "has Indiana even been losing this year?" Then find the number. Don't start from a column in the data.
2. **Look at a lot of ideas, from different parts of the game,** before picking. When he says "keep going" he wants a new kind of idea, not another version of the last one.
3. **When an idea is loved, keep the idea and fix the picture.** The simplest version usually wins.
4. **Check how far the claim goes.** Best in the conference? See if it's best in the country. If it is, compare it with the country.
5. **Two graphs only when both are about the same team and make one point.** The second one has to add something.
6. **The words add to the graph.** They don't read it back. Each line makes sense by itself, and each one has to explain something: why it’s happening, how it’s happening, or how big a change it is. A record split like “6-2 when it gets outrebounded, 3-2 when it doesn’t” reveals nothing, so leave it out.
7. **Mix up the teams.** He likes Big Ten stats, but the same team shouldn't come up again and again.
8. **Check every number a second way,** and say when a game is missing.

## Teaching the bot
`trends/reactions.json` is every idea he's reacted to, from 2 (loved it) to -2 (hated it), with a few traits for each. The bot turns that into points for every trait, and those points go into each new idea's score. Add a line whenever he reacts to something, using the same trait names. `python taste.py` shows what it has learned.

## Headlines
He wants the headlines on both graphs to be **a little witty**, about what everyone’s already thinking. North Carolina can’t rebound and its new coach spent 10 seasons with Jokić, so the headline is about that, not “North Carolina is getting outrebounded”.
- Ask what a fan would joke about first: the coach, a rival, who left, who they lost to. Then make sure it’s true.
- The joke goes in the headline. The first line under the graph says the stat plainly.
- The joke stays a joke. Don’t turn it into a stat under the graph (no Jokić rebound numbers). Every number is about the team the stat is about.
- One joke, short. No puns that need explaining, nothing mean about a player.
- Write these by hand in `trends/picks.json`: `title`, `title2`, `hook` (opens the tweet) and `lines`.
- Never explain something you can see, like “the logo is who they played”.

## Tweets

- Don’t just repeat the headline and read off numbers. Open with the part that makes someone stop, say it like a person would, then back it up in a line or two.
- Short lines with space between them. No hype, no bragging.
- A stat can bring its own wording with `tweet` (see `point_guards` in `lab.py`).
