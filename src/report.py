"""
T.O.DAY - figures and summary numbers from the results folder.

Runs automatically at the end of main.py, or on its own at any time:
    python report.py

Reads (folder OUT_DIR):  log.csv, runs_summary.csv, design_run{r}.csv,
                         frequency_map.csv, final_design.csv
Writes (same folder):    convergence.png / .pdf      mean UDI, sigma UDI and solid share per iteration
                         frequency_and_final.png / .pdf
                         designs_all_runs.png / .pdf
                         udi_map_final.png / .pdf    only if SENSOR_FILE is set
                         report.txt                  numbers for the paper

Needs matplotlib:  pip install matplotlib
"""
import os
import glob
import config
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap, ListedColormap

INK = "#1a1a1a"
MUTED = "#666666"
LINE = "#1f5f8b"
TARGET = "#b42318"
SEQ = LinearSegmentedColormap.from_list("seq", ["#ffffff", "#c6dbef", "#6baed6", "#2171b5", "#08306b"])
SOLID_VOID = ListedColormap(["#ffffff", "#3a3a3a"])     # 0 = void (white), 1 = solid (dark)

plt.rcParams.update({"font.family": "sans-serif", "font.size": 8, "axes.linewidth": 0.6,
                     "axes.edgecolor": MUTED, "xtick.color": MUTED, "ytick.color": MUTED,
                     "pdf.fonttype": 42})


# ------------------------------------------------------------------
# Reading
# ------------------------------------------------------------------
def read_table(path):
    """CSV with a header line -> list of dictionaries."""
    rows = []
    with open(path) as f:
        header = f.readline().strip().split(",")
        for line in f:
            values = line.strip().split(",")
            if len(values) == len(header):
                rows.append(dict(zip(header, values)))
    return rows


def read_grid(path):
    """Grid file of save_grid (one line per facade column, bottom -> top)
    -> image[row][col] with row 0 at the bottom."""
    columns = []
    with open(path) as f:
        for line in f:
            if line.strip() != "":
                columns.append([float(v) for v in line.strip().split(",")])
    n_cols, n_rows = len(columns), len(columns[0])
    image = []
    for row in range(n_rows):
        image.append([columns[col][row] for col in range(n_cols)])
    return image


def facade_extent():
    s = config.ELEMENT_SIZE
    return [0, config.N_COLS * s, 0, config.N_ROWS * s]


def save(fig, name):
    for ext in ("png", "pdf"):
        fig.savefig(os.path.join(config.OUT_DIR, name + "." + ext), dpi=300, bbox_inches="tight")
    plt.close(fig)


# ------------------------------------------------------------------
# Figures
# ------------------------------------------------------------------
def convergence_figure(log):
    n_elements = config.N_ROWS * config.N_COLS
    runs = sorted(set(int(row["run"]) for row in log))

    fig, axes = plt.subplots(3, 1, figsize=(6.5, 6.0), sharex=True)
    for r in runs:
        rows = [row for row in log if int(row["run"]) == r]
        k = [int(row["iteration"]) for row in rows]
        axes[0].plot(k, [float(row["mean_UDI"]) for row in rows], color=LINE, lw=0.8, alpha=0.5)
        axes[1].plot(k, [float(row["sigma_UDI"]) for row in rows], color=LINE, lw=0.8, alpha=0.5)
        axes[2].plot(k, [100.0 * int(row["n_solid"]) / n_elements for row in rows],
                     color=LINE, lw=0.8, alpha=0.5)

    axes[0].axhline(config.UDI_TARGET, color=TARGET, lw=1.0, ls="--")
    axes[0].text(0.99, config.UDI_TARGET, "target", color=TARGET, ha="right", va="bottom",
                 transform=axes[0].get_yaxis_transform(), fontsize=7)
    axes[0].set_ylabel("Mean UDI (%)")
    axes[1].set_ylabel(r"$\sigma_{UDI}$ (%)")
    axes[2].set_ylabel("Solid elements (%)")
    axes[2].set_xlabel("Iteration")
    for ax in axes:
        ax.grid(True, color="#dddddd", lw=0.5)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
    axes[0].set_title("Convergence of %d runs" % len(runs), loc="left", color=INK, fontsize=9)
    save(fig, "convergence")


def frequency_and_final_figure():
    F = read_grid(os.path.join(config.OUT_DIR, "frequency_map.csv"))
    X = read_grid(os.path.join(config.OUT_DIR, "final_design.csv"))
    ext = facade_extent()

    fig, axes = plt.subplots(1, 2, figsize=(6.5, 3.4))
    im = axes[0].imshow(F, origin="lower", extent=ext, cmap=SEQ, vmin=0, vmax=1,
                        interpolation="nearest")
    axes[0].set_title("(a) Void frequency $F_e$", loc="left", color=INK, fontsize=9)
    cb = fig.colorbar(im, ax=axes[0], fraction=0.046, pad=0.03)
    cb.set_label("$F_e$")
    cb.outline.set_linewidth(0.5)

    axes[1].imshow(X, origin="lower", extent=ext, cmap=SOLID_VOID, vmin=0, vmax=1,
                   interpolation="nearest")
    axes[1].set_title("(b) Final geometry ($F^* = %.2f$)" % config.F_STAR,
                      loc="left", color=INK, fontsize=9)
    for ax in axes:
        ax.set_xlabel("Width (m)")
        ax.set_ylabel("Height (m)")
    fig.tight_layout()
    save(fig, "frequency_and_final")


def all_designs_figure():
    files = glob.glob(os.path.join(config.OUT_DIR, "design_run*.csv"))
    files.sort(key=lambda p: int(os.path.basename(p)[len("design_run"):-4]))
    if not files:
        return
    n = len(files)
    n_cols = min(10, n)
    n_rows = (n + n_cols - 1) // n_cols
    ext = facade_extent()
    aspect = (ext[3] - ext[2]) / (ext[1] - ext[0])

    fig, axes = plt.subplots(n_rows, n_cols, figsize=(1.0 * n_cols, 1.0 * n_rows * aspect + 0.3),
                             squeeze=False)
    for i in range(n_rows * n_cols):
        ax = axes[i // n_cols][i % n_cols]
        ax.set_xticks([])
        ax.set_yticks([])
        if i < n:
            ax.imshow(read_grid(files[i]), origin="lower", extent=ext, cmap=SOLID_VOID,
                      vmin=0, vmax=1, interpolation="nearest")
            ax.set_title("run %d" % (i + 1), fontsize=6, color=MUTED, pad=2)
        else:
            ax.axis("off")
    save(fig, "designs_all_runs")


def read_values(path):
    values = []
    with open(path) as f:
        for line in f:
            for item in line.strip().split(","):
                if item != "":
                    values.append(float(item))
    return values


def udi_map_figure(udi_path, name, title):
    """UDI map on the work plane. The position of every value comes from the
    sensor coordinates (SENSOR_FILE), so the order of the sensors does not matter,
    as long as the coordinates and the UDI file have the same order."""
    xs, ys = [], []
    with open(config.SENSOR_FILE) as f:
        for line in f:
            parts = [p for p in line.strip().split(",") if p != ""]
            if len(parts) >= 2:
                xs.append(round(float(parts[0]), 3))
                ys.append(round(float(parts[1]), 3))
    udi = read_values(udi_path)
    if len(udi) != len(xs):
        print("UDI map skipped: %d sensor coordinates but %d UDI values" % (len(xs), len(udi)))
        return

    x_levels = sorted(set(xs))
    y_levels = sorted(set(ys))
    image = [[float("nan")] * len(x_levels) for _ in y_levels]
    for x, y, value in zip(xs, ys, udi):
        image[y_levels.index(y)][x_levels.index(x)] = value

    half_x = (x_levels[1] - x_levels[0]) / 2 if len(x_levels) > 1 else 0.5
    half_y = (y_levels[1] - y_levels[0]) / 2 if len(y_levels) > 1 else 0.5
    ext = [x_levels[0] - half_x, x_levels[-1] + half_x, y_levels[0] - half_y, y_levels[-1] + half_y]

    fig, ax = plt.subplots(figsize=(4.0, 4.0))
    im = ax.imshow(image, origin="lower", extent=ext, cmap=SEQ, vmin=0, vmax=100,
                   interpolation="nearest")
    cb = fig.colorbar(im, ax=ax, fraction=0.046, pad=0.03)
    cb.set_label("UDI (%)")
    cb.outline.set_linewidth(0.5)
    ax.set_title(title, loc="left", color=INK, fontsize=9)
    ax.set_xlabel("x (m)")
    ax.set_ylabel("y (m)")
    save(fig, name)


# ------------------------------------------------------------------
# Numbers for the paper
# ------------------------------------------------------------------
def run_diversity():
    """Share of elements that differ between two runs, averaged over all pairs.
    0 % means that all runs gave the same design."""
    files = glob.glob(os.path.join(config.OUT_DIR, "design_run*.csv"))
    designs = []
    for path in files:
        flat = []
        for row in read_grid(path):
            flat.extend(row)
        designs.append(flat)
    if len(designs) < 2:
        return None
    total, pairs = 0.0, 0
    for i in range(len(designs)):
        for j in range(i + 1, len(designs)):
            different = 0
            for a, b in zip(designs[i], designs[j]):
                if a != b:
                    different = different + 1
            total = total + 100.0 * different / len(designs[i])
            pairs = pairs + 1
    return total / pairs


def read_run_designs():
    """Designs of all runs, in run order, each as a flat list (element order)."""
    files = glob.glob(os.path.join(config.OUT_DIR, "design_run*.csv"))
    files.sort(key=lambda p: int(os.path.basename(p)[len("design_run"):-4]))
    designs = []
    for path in files:
        image = read_grid(path)                     # image[row][col]
        n_rows, n_cols = len(image), len(image[0])
        flat = []
        for col in range(n_cols):                   # element order: column by column,
            for row in range(n_rows):               # bottom to top
                flat.append(image[row][col])
        designs.append(flat)
    return designs


def wilson_interval(k, n, z=1.96):
    """95 % Wilson score interval of a proportion k/n (Wilson, 1927)."""
    if n == 0:
        return 0.0, 1.0
    p = k / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / (1 + z * z / n)
    return centre - half, centre + half


def frequency_statistics():
    """Statistics of the frequency map:
    - worst-case margin of error of F_e (95 %)
    - elements whose Wilson interval contains F* (their final state is uncertain)
    - stability: elements that change in the final design between the first half
      of the runs and all runs"""
    designs = read_run_designs()
    R = len(designs)
    if R == 0:
        return None
    n = len(designs[0])
    margin = 1.96 * (0.25 / R) ** 0.5

    uncertain = []
    for e in range(n):
        k = sum(1 for d in designs if d[e] == 0)       # runs in which e is void
        low, high = wilson_interval(k, R)
        uncertain.append(low <= config.F_STAR <= high)

    def final(ds):
        out = []
        for e in range(n):
            f = sum(1 for d in ds if d[e] == 0) / len(ds)
            out.append(0 if f >= config.F_STAR else 1)
        return out

    stability = None
    if R >= 4:
        half = final(designs[:R // 2])
        full = final(designs)
        changed = sum(1 for a, b in zip(half, full) if a != b)
        stability = (R // 2, R, 100.0 * changed / n)

    return {"R": R, "margin": margin, "uncertain": uncertain,
            "uncertain_share": 100.0 * sum(uncertain) / n, "stability": stability}


def uncertainty_figure(stats):
    """Facade map: certainly void, certainly solid, uncertain (Wilson interval contains F*)."""
    X = read_grid(os.path.join(config.OUT_DIR, "final_design.csv"))
    n_rows, n_cols = len(X), len(X[0])
    image = [[0] * n_cols for _ in range(n_rows)]
    for col in range(n_cols):
        for row in range(n_rows):
            e = col * n_rows + row
            if stats["uncertain"][e]:
                image[row][col] = 1                   # uncertain
            elif X[row][col] == 1:
                image[row][col] = 2                   # solid
            else:
                image[row][col] = 0                   # void
    cmap = ListedColormap(["#ffffff", "#e08a2e", "#3a3a3a"])
    fig, ax = plt.subplots(figsize=(4.5, 3.4))
    ax.imshow(image, origin="lower", extent=facade_extent(), cmap=cmap, vmin=0, vmax=2,
              interpolation="nearest")
    ax.set_title("Final state: void (white), solid (dark), uncertain (orange)\n"
                 "%.1f %% uncertain, R = %d" % (stats["uncertain_share"], stats["R"]),
                 loc="left", color=INK, fontsize=8)
    ax.set_xlabel("Width (m)")
    ax.set_ylabel("Height (m)")
    save(fig, "uncertainty")


def write_report(log, summary):
    n_elements = config.N_ROWS * config.N_COLS
    lines = []
    R = len(summary)
    iterations = [int(s["iterations"]) for s in summary]
    met = [s for s in summary if s["target_met"] == "1"]
    seconds = [float(row["seconds"]) for row in log]

    lines.append("T.O.DAY report")
    lines.append("Runs: %d" % R)
    lines.append("Runs that met the UDI target (%.0f%%): %d of %d" % (config.UDI_TARGET, len(met), R))
    lines.append("Iterations per run (K): mean %.1f, min %d, max %d"
                 % (sum(iterations) / R, min(iterations), max(iterations)))
    lines.append("Optimization simulations: %d (plus %d pre-runs)" % (len(log), n_elements))
    if seconds:
        lines.append("Time per optimization simulation: mean %.1f min"
                     % (sum(seconds) / len(seconds) / 60.0))
        lines.append("Total optimization time: %.1f h" % (sum(seconds) / 3600.0))
    means = [float(s["mean_UDI"]) for s in summary]
    sigmas = [float(s["sigma_UDI"]) for s in summary]
    lines.append("Chosen designs: mean UDI %.1f-%.1f %%, sigma UDI %.1f-%.1f %%"
                 % (min(means), max(means), min(sigmas), max(sigmas)))
    diversity = run_diversity()
    if diversity is not None:
        lines.append("Run diversity (elements that differ between two runs): %.1f %%" % diversity)
        if diversity == 0:
            lines.append("WARNING: all runs gave the same design; the frequency map adds no information.")
    X = read_grid(os.path.join(config.OUT_DIR, "final_design.csv"))
    solid = sum(sum(row) for row in X)
    lines.append("Final geometry: %d solid of %d elements (%.1f %% solid material)"
                 % (solid, n_elements, 100.0 * solid / n_elements))
    stats = frequency_statistics()
    if stats is not None:
        lines.append("Frequency map: worst-case margin of error of F_e (95 %%): +/- %.2f"
                     % stats["margin"])
        if stats["R"] >= 4:
            lines.append("Uncertain elements (Wilson 95 %% interval contains F* = %.2f): %.1f %%"
                         % (config.F_STAR, stats["uncertain_share"]))
        else:
            lines.append("Uncertain elements: not computed, at least 4 runs are needed")
        if stats["stability"] is not None:
            h, R_all, changed = stats["stability"]
            lines.append("Stability: final design with %d runs vs %d runs, elements that change: %.1f %%"
                         % (h, R_all, changed))
    final_path = os.path.join(config.OUT_DIR, "final_evaluation.csv")
    if os.path.exists(final_path):
        final = read_table(final_path)[0]
        lines.append("Final geometry, simulated: mean UDI %.1f %%, sigma UDI %.1f %%, target met: %s"
                     % (float(final["mean_UDI"]), float(final["sigma_UDI"]),
                        "yes" if final["target_met"] == "1" else "no"))
    else:
        lines.append("Final geometry, simulated: not evaluated")

    text = "\n".join(lines)
    with open(os.path.join(config.OUT_DIR, "report.txt"), "w") as f:
        f.write(text + "\n")
    print(text)


def make_report():
    log = read_table(os.path.join(config.OUT_DIR, "log.csv"))
    summary = read_table(os.path.join(config.OUT_DIR, "runs_summary.csv"))
    convergence_figure(log)
    frequency_and_final_figure()
    all_designs_figure()
    stats = frequency_statistics()
    if stats is not None and stats["R"] >= 4:     # with fewer than 4 runs no element can be certain
        uncertainty_figure(stats)
    final_udi = os.path.join(config.OUT_DIR, "udi_final.csv")
    if os.path.exists(config.SENSOR_FILE) and os.path.exists(final_udi):
        udi_map_figure(final_udi, "udi_map_final", "UDI of the final geometry")
    write_report(log, summary)


if __name__ == "__main__":
    make_report()
