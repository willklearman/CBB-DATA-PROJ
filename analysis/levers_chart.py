"""Chart for levers.py: after a big change, how often did teams do better than expected?

"Expected" means given last year's rating. "Big change" means the 20% of teams that moved
the most in that direction. A coin flip is about 50%.
"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from levers import NAMES, ROOT, changes, levers, net, np, pd

INK, INK2, GRID, BASE, BLUE, GRAY = "#191919", "#666666", "#e7e7e7", "#c2c2c2", "#257de0", "#b5b5b5"
plt.rcParams["font.family"] = ["Liberation Sans", "DejaVu Sans"]
# (column, +1 if we test doing MORE of it, label)
ROWS = [("tov", -1, "Turn the ball over less"), ("forced", 1, "Force more turnovers"), ("experienced", 1, "Give more minutes to players with D1 experience"),
        ("orb", 1, "Get more offensive rebounds"), ("mid", -1, "Take fewer midrange shots"), ("opp_ftr", -1, "Foul less"),
        ("pace", 1, "Play faster"), ("bench", -1, "Play the bench less"), ("top_scorer", 1, "Lean more on the top scorer"), ("threes", 1, "Shoot more threes")]
if __name__ == "__main__":
    L, N = [levers("half = 0"), levers("half = 1")], [net("half = 0"), net("half = 1")]
    cols = [r[0] for r in ROWS]; parts = []
    for h in (0, 1):  # the change is measured in one half of the games, the result in the other
        m = changes(L[h].merge(N[1 - h], on=["season", "team_id"]), cols + ["net"])
        m["beat"] = (m.net - np.polyval(np.polyfit(m.net_p, m.net, 1), m.net_p)) > 0
        parts.append(m)
    m = pd.concat(parts); out = []
    for k, sign, label in ROWS:
        x = (m[k] - m[k + "_p"]).dropna() * sign; q = m.loc[x.index] if x.index.is_unique else m[(m[k] - m[k + "_p"]).notna()]
        lo, hi = np.quantile(x, [.2, .8]); did, opp = x.values >= hi, x.values <= lo
        out.append((label, 100 * q.beat.values[did].mean(), 100 * q.beat.values[opp].mean(), did.sum() // 2, hi * 1.0, x.values[did].mean()))
    R = pd.DataFrame(out, columns=["label", "did", "opposite", "teams", "cutoff", "avg_change"]).assign(gap=lambda d: d.did - d.opposite).sort_values("gap")
    print(R.round(1).to_string(index=False))
    fig, ax = plt.subplots(figsize=(11, 6.6), dpi=200)
    fig.subplots_adjust(left=.40, right=.95, top=.76, bottom=.12)
    y = np.arange(len(R))
    ax.axvline(50, color=INK2, lw=1.5, ls=(0, (4, 2.7)), zorder=1)
    ax.hlines(y, R.opposite, R.did, color=BLUE, alpha=.3, lw=7, zorder=2)
    ax.scatter(R.opposite, y, s=105, color=GRAY, edgecolor="white", lw=1.6, zorder=3, label="Went the opposite way")
    ax.scatter(R.did, y, s=105, color=BLUE, edgecolor="white", lw=1.6, zorder=4, label="Made the change")
    for i, v, o in zip(y, R.did, R.opposite):
        ax.annotate(f"{v:.0f}%", (v, i), (11 if v >= o else -11, 0), textcoords="offset points", ha="left" if v >= o else "right", va="center", fontsize=11.5, fontweight="bold", color=INK)
    ax.set_yticks(y, R.label, fontsize=12, color=INK)
    ax.set_xlim(30, 70); ax.set_ylim(-.6, len(R) - .4); ax.set_xticks([30, 40, 50, 60, 70])
    ax.xaxis.set_major_formatter(lambda v, _: f"{v:.0f}%")
    ax.tick_params(length=0); ax.tick_params(axis="x", labelsize=10.5, labelcolor=INK2)
    ax.grid(axis="x", color=GRID, lw=.8); ax.set_axisbelow(True)
    for s in ax.spines.values(): s.set_visible(False)
    h, l = ax.get_legend_handles_labels()
    fig.legend(h[::-1], l[::-1], loc="upper left", bbox_to_anchor=(.03, .875), ncol=2, frameon=False, fontsize=11.5, labelcolor=INK, handletextpad=.3, columnspacing=1.8)
    fig.text(.04, .94, "What teams changed when they got better", fontsize=18, fontweight="bold", color=INK)
    fig.text(.04, .893, "Share of teams that beat expectations after a big year-to-year change. 50% is a coin flip.", fontsize=12, color=INK2)
    fig.text(.04, .02, "D1 teams, 2007 to 2026, before the NCAA tournament. Expectations are based on last year’s schedule-adjusted rating. Data: ESPN via sportsdataverse.", fontsize=9, color=INK2)
    fig.savefig(ROOT / "analysis" / "charts" / "levers.png")
