"""Schedule-adjusted team ratings (used by 03_export.py).

Raw efficiency is unfair: scoring on bad defenses is easy. So we solve one big puzzle
for all teams at once. For each team in each game, assume

  points per 100 possessions = average + my offense - their defense + home bonus

and find the offense and defense numbers that best fit every game together. That is
linear regression. The "ridge" part pulls teams toward average until they've played
enough games to prove otherwise, which matters a lot in November and December.
"""
import numpy as np


def rate(team, opp, home, eff, ridge=4.0):
    """team, opp: ids. home: 1 home, -1 away, 0 neutral. Returns {id: (off, def)}."""
    ids, inv = np.unique(np.r_[team, opp], return_inverse=True)
    n, m = len(ids), len(team)
    X = np.zeros((m, 2 * n + 1))
    r = np.arange(m)
    X[r, inv[:m]] = 1            # my offense
    X[r, n + inv[m:]] = -1       # their defense
    X[:, -1] = home
    avg = eff.mean()
    penalty = np.eye(2 * n + 1) * ridge
    penalty[-1, -1] = 0          # don't shrink the home bonus
    b = np.linalg.solve(X.T @ X + penalty, X.T @ (eff - avg))
    # defense is reported as points ALLOWED per 100, so lower is better
    return {int(i): (avg + b[k], avg - b[n + k]) for k, i in enumerate(ids)}, b[-1]
