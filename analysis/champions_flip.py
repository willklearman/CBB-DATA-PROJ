"""Chart two related stats together: do champions take more threes or more free throws?

Both are ways to score without a normal two-point basket: shoot from outside, or drive and
get fouled. About 25 related pairs were compared; this one had the steadiest change.
"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from champions import ID, ROOT, spearmanr, t

INK, INK2, GRID, BASE, BLUE, ORANGE = "#191919", "#666666", "#e7e7e7", "#c2c2c2", "#257de0", "#f47230"
plt.rcParams["font.family"] = ["Liberation Sans", "DejaVu Sans"]
d = ID.assign(threes=t.fg3a / t.g, fts=t.fta / t.g)
c = d[d.ncaa_finish == "Champion"].sort_values("season")
avg = d.groupby("season")[["threes", "fts"]].mean()
more3 = c.threes > c.fts
print(c.assign(more3=more3)[["season", "team", "threes", "fts", "more3"]].round(1).to_string(index=False))
print("trend of (threes - free throws):", round(spearmanr(c.season, c.threes - c.fts)[0], 2))
print("D1 average took more threes in:", avg.index[avg.threes > avg.fts].tolist())

fig, ax = plt.subplots(figsize=(11, 6.6), dpi=200)
fig.subplots_adjust(left=.06, right=.97, top=.76, bottom=.19)
for s, a, b in zip(c.season, c.threes, c.fts):
    ax.plot([s, s], [a, b], color=BLUE if a > b else ORANGE, alpha=.35, lw=7, solid_capstyle="butt", zorder=2)
ax.scatter(c.season, c.fts, s=105, color=ORANGE, edgecolor="white", lw=1.6, zorder=3, label="Free throw attempts per game")
ax.scatter(c.season, c.threes, s=105, color=BLUE, edgecolor="white", lw=1.6, zorder=4, label="Three-point attempts per game")
ax.axvline(2015.5, color=BASE, lw=1, zorder=1)
ax.text(2010.5, 31.2, "More free throws: 10 of 10", ha="center", fontsize=13, fontweight="bold", color=INK)
ax.text(2021, 31.2, "More threes: 9 of 10", ha="center", fontsize=13, fontweight="bold", color=INK)
names = dict(zip(c.season, c.team.replace({"North Carolina": "UNC"})))
xs = range(2006, 2027)
ax.set_xticks(xs, [f"{names.get(s, 'canceled')}  ’{s % 100:02d}" for s in xs], rotation=45, ha="right", rotation_mode="anchor", fontsize=10.5, color=INK2)
ax.set_xlim(2005.4, 2026.6)
ax.set_ylim(12, 33)
ax.set_yticks([15, 20, 25, 30])
ax.tick_params(length=0, labelsize=10.5, labelcolor=INK2)
ax.grid(axis="y", color=GRID, lw=.8)
ax.set_axisbelow(True)
for k, s in ax.spines.items():
    s.set_visible(k == "bottom"); s.set_color(BASE)
h, l = ax.get_legend_handles_labels()
fig.legend(h[::-1], l[::-1], loc="upper left", bbox_to_anchor=(.03, .875), ncol=2, frameon=False, fontsize=11.5, labelcolor=INK, handletextpad=.3, columnspacing=1.8)
fig.text(.04, .94, "Champions used to take more free throws than threes. Then it flipped.", fontsize=18, fontweight="bold", color=INK)
fig.text(.04, .893, "Which did each title team take more of? The bar between the dots is the gap.", fontsize=12, color=INK2)
fig.text(.04, .02, "Scale starts at 12. Games before the NCAA tournament only. The 2020 tournament was canceled. Data: ESPN via sportsdataverse.", fontsize=9, color=INK2)
assert (~more3[c.season <= 2015]).sum() == 10 and more3[c.season >= 2016].sum() == 9
fig.savefig(ROOT / "analysis" / "charts" / "champions_threes_vs_free_throws.png")
