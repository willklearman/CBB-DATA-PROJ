"""Charts for champions.py: how national champions have changed since 2006."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from champions import ID, ROOT, X, champ, np, spearmanr, t

INK, INK2, GRID, BASE, BLUE, GRAY = "#191919", "#666666", "#e7e7e7", "#c2c2c2", "#257de0", "#8a8a8a"
plt.rcParams["font.family"] = ["Liberation Sans", "DejaVu Sans"]
OUT = ROOT / "analysis" / "charts"
OUT.mkdir(exist_ok=True)
SHORT = {"North Carolina": "UNC"}


def chart(v, title, sub, file, first=2006, unit="", top=None, labels=(), avg_dy=0):
    d = ID.assign(v=v)[ID.season >= first]
    c = d[d.ncaa_finish == "Champion"].sort_values("season")
    avg = d.groupby("season").v.mean()
    fig, ax = plt.subplots(figsize=(11, 6.2), dpi=200)
    fig.subplots_adjust(left=.06, right=.9, top=.8, bottom=.2)
    for lo, hi in ((first, 2019), (2021, 2026)):  # no champion in 2020: leave a gap
        a, b = avg.loc[lo:hi], c[c.season.between(lo, hi)]
        ax.plot(a.index, a, color=GRAY, lw=2, solid_capstyle="round", zorder=2)
        ax.plot(b.season, b.v, color=BLUE, lw=2, solid_capstyle="round", solid_joinstyle="round", zorder=3)
    ax.scatter(c.season, c.v, s=75, color=BLUE, edgecolor="white", lw=1.6, zorder=4, clip_on=False)
    for s, dx, dy, ha in labels:
        y = c.v[c.season == s].iloc[0]
        ax.annotate(f"{y:.0f}{unit}", (s, y), (dx, dy), textcoords="offset points", ha=ha, va="center", fontsize=11.5, color=INK, fontweight="bold", zorder=5)
    ax.annotate("Champion", (2026, c.v.iloc[-1]), (12, 0), textcoords="offset points", va="center", fontsize=11.5, color=INK, fontweight="bold")
    ax.annotate("D1 average", (2026, avg.iloc[-1]), (12, avg_dy), textcoords="offset points", va="center", fontsize=11.5, color=INK2)
    names = dict(zip(c.season, c.team.replace(SHORT)))
    xs = range(first, 2027)
    ax.set_xticks(xs, [f"{names.get(s, 'canceled')}  ’{s % 100:02d}" for s in xs], rotation=45, ha="right", rotation_mode="anchor", fontsize=10.5, color=INK2)
    ax.set_xlim(first - .5, 2026.4)
    ax.set_ylim(0, top)
    ax.yaxis.set_major_formatter(lambda y, _: f"{y:.0f}{unit}")
    ax.tick_params(length=0, labelsize=10.5, labelcolor=INK2)
    ax.grid(axis="y", color=GRID, lw=.8)
    ax.set_axisbelow(True)
    for k, s in ax.spines.items():
        s.set_visible(k == "bottom"); s.set_color(BASE)
    fig.text(.04, .935, title, fontsize=18, fontweight="bold", color=INK)
    fig.text(.04, .885, sub, fontsize=12, color=INK2)
    fig.text(.04, .02, "Games before the NCAA tournament only. The 2020 tournament was canceled. Data: ESPN via sportsdataverse.", fontsize=9, color=INK2)
    fig.savefig(OUT / file)
    print(file, "rho", round(spearmanr(c.season, c.v)[0], 2), "| rho of gap", round(spearmanr(c.season, c.v.values - avg.loc[c.season].values)[0], 2),
          "| champ", dict(zip(c.season.tolist(), c.v.round(1).tolist())), "| avg", avg.round(1).to_dict())


pg = t.fg3a / t.g
chart(pg, "Title teams went from about 18 three-point attempts a game to about 24", "Three-point attempts per game. Averages compare the first five champions shown with the last five.",
      "champions_threes.png", top=35, labels=[(2006, 0, 16, "center"), (2012, 0, -16, "center"), (2018, 0, 16, "center"), (2025, 0, 16, "center")])
chart(X["Minutes from transfers %"], "Transfers went from zero to most of the minutes on title teams", "Share of the team's minutes played by players who came from another D1 school",
      "champions_transfers.png", first=2010, unit="%", top=80, labels=[(2010, 0, 14, "center"), (2021, 0, 16, "center"), (2022, 0, -16, "center"), (2026, 0, 16, "center")])
v = pg[champ].groupby(ID.season[champ]).first(); print("first5", v.iloc[:5].mean(), "last5", v.iloc[-5:].mean(), "last4", v.iloc[-4:].mean())
