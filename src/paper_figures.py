"""
T.O.DAY - figures of the paper that combine the four cases.

    convergence_all     mean UDI, sigma UDI and solid share per iteration, all 21 runs,
                        one column per case (Fig. 6)
    random_layouts      sigma UDI against mean UDI: the random layouts of equal openness (R),
                        the optimized skin (O), the chosen louvres (L) and the perforated
                        skin (P), one panel per case (Appendix C)

Reads   results/<case>/log.csv                 (main.py)
        results/<case>/random_layouts.csv      (random_test.py)
        results/random_test.csv                (random_test.py)
        results/louvres.csv                    (louvres_table.py)
        results/<case>/comparison.csv          (comparison_maps.py or report.py)
Writes  results/convergence_all.png / .pdf
        results/random_layouts.png / .pdf

Run from the root of the repository, after random_test.py and louvres_table.py:
    python src/paper_figures.py
Needs matplotlib.
"""
import os
import csv
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # root of the repository
CASES = ["wide_east", "wide_south", "narrow_east", "narrow_south"]     # order of the paper
TITLES = {"wide_east": "Wide room, east", "wide_south": "Wide room, south",
          "narrow_east": "Narrow room, east", "narrow_south": "Narrow room, south"}
ELEMENTS = {"wide_east": 800, "wide_south": 800, "narrow_east": 400, "narrow_south": 400}
UDI_TARGET = 80.0

# style of report.py
INK = "#1a1a1a"
MUTED = "#666666"
LINE = "#1f5f8b"
TARGET = "#b42318"
GRID = "#dddddd"
RANDOM = "#9a9a9a"
LOUVRE = "#c8682a"

plt.rcParams.update({"font.family": "sans-serif", "font.size": 8, "axes.linewidth": 0.6,
                     "axes.edgecolor": MUTED, "xtick.color": MUTED, "ytick.color": MUTED,
                     "axes.titlesize": 8, "axes.labelsize": 8,
                     "xtick.labelsize": 7, "ytick.labelsize": 7, "legend.fontsize": 7,
                     "pdf.fonttype": 42})


def read_table(path):
    with open(path) as f:
        return list(csv.DictReader(f))


def tidy(ax):
    ax.grid(True, color=GRID, lw=0.5)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)


def save(fig, name):
    for ext in ("png", "pdf"):
        fig.savefig(os.path.join(ROOT, "results", name + "." + ext), dpi=300, bbox_inches="tight")
    plt.close(fig)
    print("written: results/%s.png / .pdf" % name)


# ------------------------------------------------------------------
# Fig. 6: convergence of the four cases
# ------------------------------------------------------------------
def convergence_all():
    cases = [c for c in CASES if os.path.exists(os.path.join(ROOT, "results", c, "log.csv"))]
    if not cases:
        print("convergence_all: no results/<case>/log.csv found, skipped")
        return
    fig, axes = plt.subplots(3, len(cases), figsize=(6.5, 5.6), sharey="row", squeeze=False)
    for j, case in enumerate(cases):
        log = read_table(os.path.join(ROOT, "results", case, "log.csv"))
        runs = sorted(set(int(row["run"]) for row in log))
        for r in runs:
            rows = [row for row in log if int(row["run"]) == r]
            k = [int(row["iteration"]) for row in rows]
            axes[0][j].plot(k, [float(row["mean_UDI"]) for row in rows], color=LINE, lw=0.8, alpha=0.5)
            axes[1][j].plot(k, [float(row["sigma_UDI"]) for row in rows], color=LINE, lw=0.8, alpha=0.5)
            axes[2][j].plot(k, [100.0 * int(row["n_solid"]) / ELEMENTS[case] for row in rows],
                            color=LINE, lw=0.8, alpha=0.5)
        axes[0][j].axhline(UDI_TARGET, color=TARGET, lw=1.0, ls="--")
        axes[0][j].set_title(TITLES[case], color=INK)
        axes[2][j].set_xlabel("Iteration")
        for i in range(3):
            tidy(axes[i][j])
            if i < 2:
                axes[i][j].tick_params(labelbottom=False)
    axes[0][0].set_ylabel("Mean UDI (%)")
    axes[1][0].set_ylabel(r"$\sigma_{UDI}$ (%)")
    axes[2][0].set_ylabel("Solid elements (%)")
    axes[0][0].text(0.98, UDI_TARGET, "target", color=TARGET, ha="right", va="top",
                    transform=axes[0][0].get_yaxis_transform(), fontsize=7)
    fig.align_ylabels(axes[:, 0])
    fig.tight_layout(h_pad=0.6, w_pad=0.4)
    save(fig, "convergence_all")


# ------------------------------------------------------------------
# Appendix C: random layouts, optimized skin, louvres and perforated skin
# ------------------------------------------------------------------
def random_layouts():
    test_file = os.path.join(ROOT, "results", "random_test.csv")
    if not os.path.exists(test_file):
        print("random_layouts: results/random_test.csv not found (run random_test.py first), skipped")
        return
    tests = {row["case"]: row for row in read_table(test_file)}
    louvres = {}
    louvre_file = os.path.join(ROOT, "results", "louvres.csv")
    if os.path.exists(louvre_file):
        for row in read_table(louvre_file):
            if row["chosen"] == "1":
                louvres[row["case"]] = row
    cases = [c for c in CASES if c in tests
             and os.path.exists(os.path.join(ROOT, "results", c, "random_layouts.csv"))]
    if not cases:
        print("random_layouts: no results/<case>/random_layouts.csv found, skipped")
        return

    fig, axes = plt.subplots(2, 2, figsize=(6.5, 5.4), squeeze=False)
    for n, case in enumerate(cases):
        ax = axes[n // 2][n % 2]
        R = read_table(os.path.join(ROOT, "results", case, "random_layouts.csv"))
        t = tests[case]
        rx = [float(r["sigma_UDI"]) for r in R]
        ry = [float(r["mean_UDI"]) for r in R]
        points = [("O", float(t["O_sigma_UDI"]), float(t["O_mean_UDI"]))]
        if case in louvres:
            points.append(("L", float(louvres[case]["sigma_UDI"]), float(louvres[case]["mean_UDI"])))

        # limits from R, O and L; the perforated skin is drawn only if it is near them
        xs = rx + [p[1] for p in points]
        ys = ry + [p[2] for p in points]
        x0, x1 = min(xs), max(xs)
        y0, y1 = min(ys), max(ys)
        dx, dy = 0.08 * (x1 - x0), 0.08 * (y1 - y0)
        x0, x1, y0, y1 = x0 - dx, x1 + dx, y0 - dy, y1 + dy
        perforated = None
        comparison = os.path.join(ROOT, "results", case, "comparison.csv")
        if os.path.exists(comparison):
            for row in read_table(comparison):
                if row["facade"].startswith("Perforated"):
                    perforated = (float(row["sigma_UDI"]), float(row["mean_UDI"]))

        ax.scatter(rx, ry, s=12, color=RANDOM, edgecolors="none", alpha=0.8,
                   label="R: random layouts (%d)" % len(R), zorder=2)
        ax.scatter([points[0][1]], [points[0][2]], s=46, color=LINE, edgecolors="white", linewidths=0.8,
                   marker="o", label="O: optimized second skin", zorder=4)
        if len(points) > 1:
            ax.scatter([points[1][1]], [points[1][2]], s=46, color=LOUVRE, edgecolors="white",
                       linewidths=0.8, marker="s", label="L: chosen louvres", zorder=4)
        if perforated is not None and x0 <= perforated[0] <= x1 and y0 <= perforated[1] <= y1:
            ax.scatter([perforated[0]], [perforated[1]], s=46, color=INK, edgecolors="white",
                       linewidths=0.8, marker="^", label="P: perforated skin", zorder=4)
        elif perforated is not None:
            ax.text(0.98, 0.97, "P (outside the plot): $\\sigma$ %.1f, mean UDI %.1f %%" % perforated,
                    transform=ax.transAxes, ha="right", va="top", color=MUTED, fontsize=6.5)
        for name, x, y in points:
            ax.annotate(name, (x, y), xytext=(5, 4), textcoords="offset points", color=INK, fontsize=7)
        ax.set_xlim(x0, x1)
        ax.set_ylim(y0, y1)
        ax.set_title("%s   (p = %s, Z = %s)" % (TITLES[case], t["p"], t["Z"]), color=INK, loc="left")
        ax.set_xlabel(r"$\sigma_{UDI}$ (%)")
        ax.set_ylabel("Mean UDI (%)")
        tidy(ax)

    handles, labels = [], []
    for ax in axes.flat:
        for h, l in zip(*ax.get_legend_handles_labels()):
            key = l.split(" (")[0]
            if key not in [x.split(" (")[0] for x in labels]:
                handles.append(h)
                labels.append(l.split(" (")[0] if l.startswith("R:") else l)
    fig.tight_layout(rect=[0, 0.06, 1, 1], h_pad=1.2, w_pad=1.0)
    fig.legend(handles, labels, loc="lower center", ncol=len(labels), frameon=False, fontsize=7)
    save(fig, "random_layouts")


def main():
    convergence_all()
    random_layouts()


if __name__ == "__main__":
    main()
