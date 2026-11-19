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
from mpl_toolkits.axes_grid1 import make_axes_locatable
from matplotlib.colors import LinearSegmentedColormap, ListedColormap
from matplotlib.patches import Patch
from grasshopper import read_points

INK = "#1a1a1a"
MUTED = "#666666"
LINE = "#1f5f8b"
TARGET = "#b42318"
SEQ = LinearSegmentedColormap.from_list("seq", ["#ffffff", "#c6dbef", "#6baed6", "#2171b5", "#08306b"])
# default ("original") legend colours of Ladybug / Honeybee, used for the UDI maps
LADYBUG = LinearSegmentedColormap.from_list("ladybug", [
    (75 / 255, 107 / 255, 169 / 255), (115 / 255, 147 / 255, 202 / 255),
    (170 / 255, 200 / 255, 247 / 255), (193 / 255, 213 / 255, 208 / 255),
    (245 / 255, 239 / 255, 103 / 255), (252 / 255, 230 / 255, 74 / 255),
    (239 / 255, 156 / 255, 21 / 255), (234 / 255, 123 / 255, 0 / 255),
    (234 / 255, 74 / 255, 0 / 255), (234 / 255, 38 / 255, 0 / 255)])
SOLID_VOID = ListedColormap(["#ffffff", "#3a3a3a"])     # 0 = void (white), 1 = solid (dark)

plt.rcParams.update({"font.family": "sans-serif", "font.size": 8, "axes.linewidth": 0.6,
                     "axes.edgecolor": MUTED, "xtick.color": MUTED, "ytick.color": MUTED,
                     "axes.titlesize": 8, "axes.labelsize": 8,
                     "xtick.labelsize": 7, "ytick.labelsize": 7, "legend.fontsize": 7,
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


def side_colorbar(fig, im, ax):
    """Colour bar next to a map, exactly as high as the map."""
    cax = make_axes_locatable(ax).append_axes("right", size="3%", pad=0.06)
    cb = fig.colorbar(im, cax=cax)
    cb.ax.tick_params(labelsize=7, width=0.5, length=2)
    cb.outline.set_linewidth(0.5)
    return cb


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
    axes[0].set_title("Convergence of %d runs" % len(runs), loc="left", color=INK)
    save(fig, "convergence")


def frequency_and_final_figure():
    F = read_grid(os.path.join(config.OUT_DIR, "frequency_map.csv"))
    X = read_grid(os.path.join(config.OUT_DIR, "final_design.csv"))
    ext = facade_extent()

    fig, axes = plt.subplots(1, 2, figsize=(6.5, 3.4))
    im = axes[0].imshow(F, origin="lower", extent=ext, cmap=SEQ, vmin=0, vmax=1,
                        interpolation="nearest")
    axes[0].set_title("(a) Void frequency $F_e$", loc="left", color=INK)
    cb = side_colorbar(fig, im, axes[0])
    cb.set_label("$F_e$")
    cb.outline.set_linewidth(0.5)

    axes[1].imshow(X, origin="lower", extent=ext, cmap=SOLID_VOID, vmin=0, vmax=1,
                   interpolation="nearest")
    axes[1].set_title("(b) Final geometry ($F^* = %.2f$)" % config.F_STAR,
                      loc="left", color=INK)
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
    points = read_points(config.SENSOR_FILE)
    xs = [round(x, 3) for x, y in points]
    ys = [round(y, 3) for x, y in points]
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

    fig, ax = plt.subplots(figsize=(4.5, 3.0))
    im = ax.imshow(image, origin="lower", extent=ext, cmap=LADYBUG, vmin=0, vmax=100,
                   interpolation="nearest")
    cb = side_colorbar(fig, im, ax)
    cb.set_label("UDI (%)")
    cb.outline.set_linewidth(0.5)
    ax.set_title(title, loc="left", color=INK)
    ax.set_xlabel("x (m)")
    ax.set_ylabel("y (m)")
    save(fig, name)


# ------------------------------------------------------------------
# UDI, UDI_low, UDI_up maps (final geometry and fully glazed facade)
# ------------------------------------------------------------------
METRIC_FILES = ["UDI", "UDI_low", "UDI_up"]
METRIC_LABELS = ["UDI (%)", "UDI below 100 lx (%)", "UDI above 2000 lx (%)"]


def final_metric_paths():
    """The three result files of the simulated final geometry (run 0, iteration 0)."""
    return [os.path.join(config.ARCHIVE_DIR, "%s_r0_k0.csv" % m) for m in METRIC_FILES]


def glazing_metric_paths():
    """The three result files of the fully glazed facade (no second skin),
    exported from Grasshopper to the folder <case>\\glazing."""
    folder = getattr(config, "GLAZING_DIR", os.path.join(config.CASE_DIR, "glazing"))
    return [os.path.join(folder, "%s_.csv" % m) for m in METRIC_FILES]


def metric_summary(paths):
    """Mean and standard deviation of UDI, and mean UDI_low and UDI_up.
    None if one of the files does not exist."""
    if not all(os.path.exists(p) for p in paths):
        return None
    udi, low, up = [read_values(p) for p in paths]
    mean = sum(udi) / len(udi)
    sigma = (sum((v - mean) ** 2 for v in udi) / len(udi)) ** 0.5
    return {"mean": mean, "sigma": sigma,
            "low": sum(low) / len(low), "up": sum(up) / len(up)}


def sensor_image(values):
    """Values in sensor order -> image on the work plane (from SENSOR_FILE)."""
    points = read_points(config.SENSOR_FILE)
    xs = [round(x, 3) for x, y in points]
    ys = [round(y, 3) for x, y in points]
    if len(values) != len(xs):
        return None, None
    x_levels = sorted(set(xs))
    y_levels = sorted(set(ys))
    image = [[float("nan")] * len(x_levels) for _ in y_levels]
    for x, y, value in zip(xs, ys, values):
        image[y_levels.index(y)][x_levels.index(x)] = value
    half_x = (x_levels[1] - x_levels[0]) / 2 if len(x_levels) > 1 else 0.5
    half_y = (y_levels[1] - y_levels[0]) / 2 if len(y_levels) > 1 else 0.5
    ext = [x_levels[0] - half_x, x_levels[-1] + half_x, y_levels[0] - half_y, y_levels[-1] + half_y]
    return image, ext


def metric_maps_figure(cases, name):
    """One row of three maps (UDI, UDI_low, UDI_up) for every case.
    cases = list of (row title, [UDI path, UDI_low path, UDI_up path]).
    Same colour scale (0-100 %) in all maps, so the rows can be compared."""
    rows = []
    for title, paths in cases:
        images = []
        for p in paths:
            image, ext = sensor_image(read_values(p))
            if image is None:
                print("UDI maps skipped: sensor coordinates and %s do not match" % p)
                return
            images.append(image)
        rows.append((title, images, metric_summary(paths)))

    fig, axes = plt.subplots(len(rows), 3, figsize=(9.0, 1.9 * len(rows) + 0.2), squeeze=False)
    for i, (title, images, s) in enumerate(rows):
        values = [s["mean"], s["low"], s["up"]]
        for j in range(3):
            ax = axes[i][j]
            im = ax.imshow(images[j], origin="lower", extent=ext, cmap=LADYBUG, vmin=0, vmax=100,
                           interpolation="nearest")
            text = "%s: mean %.1f %%" % (METRIC_LABELS[j].replace(" (%)", ""), values[j])
            if j == 0:
                text += ", $\\sigma$ %.1f" % s["sigma"]
            ax.set_title(text, loc="left", color=INK)
            ax.set_xlabel("x (m)")
            if j == 0:
                ax.set_ylabel("%s\ny (m)" % title)
            if j == 2:
                cb = side_colorbar(fig, im, ax)          # bar only at the end of the row
                cb.set_label("% of hours")
            else:                                        # same space, so all maps are equal
                make_axes_locatable(ax).append_axes("right", size="3%", pad=0.06).axis("off")
    fig.tight_layout()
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

    # four zones: 0 certainly void, 1 uncertain void, 2 uncertain solid, 3 certainly solid
    # (the final state comes from F*, the certainty from the Wilson interval)
    uncertain = []
    zones = []
    for e in range(n):
        k = sum(1 for d in designs if d[e] == 0)       # runs in which e is void
        low, high = wilson_interval(k, R)
        is_uncertain = low <= config.F_STAR <= high
        is_void = k / R >= config.F_STAR
        uncertain.append(is_uncertain)
        if is_void:
            zones.append(1 if is_uncertain else 0)
        else:
            zones.append(2 if is_uncertain else 3)
    zone_counts = [zones.count(z) for z in range(4)]

    # uncertainty band in number of runs: void in band[0] ... band[1] of R runs
    band_runs = [k for k in range(R + 1)
                 if wilson_interval(k, R)[0] <= config.F_STAR <= wilson_interval(k, R)[1]]
    band = (band_runs[0], band_runs[-1]) if band_runs else None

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
            "uncertain_share": 100.0 * sum(uncertain) / n, "stability": stability,
            "zones": zones, "zone_counts": zone_counts, "band": band}


ZONE_NAMES = ["certainly void", "uncertain void", "uncertain solid", "certainly solid"]
ZONE_COLOURS = ["#ffffff", "#f3c58f", "#c8682a", "#3a3a3a"]


def uncertainty_figure(stats):
    """Facade map of the four zones: certainly void, uncertain void, uncertain solid,
    certainly solid. Final state from F*, certainty from the Wilson interval."""
    n_rows, n_cols = config.N_ROWS, config.N_COLS
    image = [[0] * n_cols for _ in range(n_rows)]
    for col in range(n_cols):
        for row in range(n_rows):
            e = col * n_rows + row
            image[row][col] = stats["zones"][e]
    fig, ax = plt.subplots(figsize=(5.5, 3.4))
    ax.imshow(image, origin="lower", extent=facade_extent(), cmap=ListedColormap(ZONE_COLOURS),
              vmin=0, vmax=3, interpolation="nearest")
    n = len(stats["zones"])
    handles = []
    for name, colour, count in zip(ZONE_NAMES, ZONE_COLOURS, stats["zone_counts"]):
        handles.append(Patch(facecolor=colour, edgecolor=MUTED, linewidth=0.5,
                             label="%s: %d (%.1f %%)" % (name, count, 100.0 * count / n)))
    ax.legend(handles=handles, loc="upper left", bbox_to_anchor=(1.02, 1.0), frameon=False,
              fontsize=7)
    title = "Certainty of the final state, R = %d" % stats["R"]
    if stats["band"] is not None:
        title += "\nuncertain: void in %d to %d of %d runs (95 %% Wilson)" % (
            stats["band"][0], stats["band"][1], stats["R"])
    ax.set_title(title, loc="left", color=INK)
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
            if stats["band"] is not None:
                lines.append("Uncertainty band (Wilson 95 %%): void in %d to %d of %d runs"
                             % (stats["band"][0], stats["band"][1], stats["R"]))
            lines.append("Uncertain elements (Wilson 95 %% interval contains F* = %.2f): %.1f %%"
                         % (config.F_STAR, stats["uncertain_share"]))
            for name, count in zip(ZONE_NAMES, stats["zone_counts"]):
                lines.append("    %-16s %4d elements (%.1f %%)"
                             % (name + ":", count, 100.0 * count / n_elements))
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

    # comparison with the fully glazed facade (same metrics, same sensors)
    for label, paths in (("Final geometry", final_metric_paths()),
                         ("Fully glazed facade", glazing_metric_paths())):
        s = metric_summary(paths)
        if s is not None:
            lines.append("%s: mean UDI %.1f %%, sigma UDI %.1f, below 100 lx %.1f %%, "
                         "above 2000 lx %.1f %%" % (label, s["mean"], s["sigma"], s["low"], s["up"]))
        else:
            lines.append("%s: result files not found" % label)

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

    # UDI, UDI_low, UDI_up maps: final geometry, fully glazed facade, and both together
    if os.path.exists(config.SENSOR_FILE):
        cases = []
        if metric_summary(glazing_metric_paths()) is not None:
            cases.append(("Fully glazed", glazing_metric_paths()))
            metric_maps_figure([cases[-1]], "udi_maps_glazing")
        if metric_summary(final_metric_paths()) is not None:
            cases.append(("Second skin", final_metric_paths()))
            metric_maps_figure([cases[-1]], "udi_maps_final")
        if len(cases) == 2:
            metric_maps_figure(cases, "udi_maps_comparison")
    else:
        print("UDI maps skipped: SENSOR_FILE not found (%s)" % config.SENSOR_FILE)
    write_report(log, summary)


if __name__ == "__main__":
    make_report()
