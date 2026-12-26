"""
T.O.DAY - figures and summary numbers from the results folder.

Runs automatically at the end of main.py, or on its own at any time:
    python report.py

Reads (folder OUT_DIR):  log.csv, runs_summary.csv, design_run{r}.csv,
                         frequency_map.csv, final_design.csv
Writes (same folder), only the figures of the paper:
    convergence.png / .pdf                mean UDI, sigma UDI and solid share per iteration
    frequency_and_uncertainty.png / .pdf  how often every element is void in the R runs,
                                          and how far the runs agree on its final state (Wilson)
    udi_maps_comparison.png / .pdf        fully glazed, perforated, second skin:
                                          facade, UDI, UDI < 100 lx, UDI > 2000 lx (one A4 page)
    comparison.csv                        the numbers of the comparison, one line per facade
    report.txt                            numbers for the paper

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
WORK_PLANE_HEIGHT = 0.75                                  # m, dashed line on the facade drawings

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


def read_values(path):
    values = []
    with open(path) as f:
        for line in f:
            for item in line.strip().split(","):
                if item != "":
                    values.append(float(item))
    return values


METRIC_FILES = ["UDI", "UDI_low", "UDI_up"]          # UDI_.csv, UDI_low_.csv, UDI_up_.csv


def final_metric_paths():
    """The three result files of the simulated final geometry (run 0, iteration 0)."""
    return [os.path.join(config.ARCHIVE_DIR, "%s_r0_k0.csv" % m) for m in METRIC_FILES]


def glazing_metric_paths():
    """The three result files of the fully glazed facade (no second skin),
    exported from Grasshopper to the folder <case>\\glazing."""
    folder = getattr(config, "GLAZING_DIR", os.path.join(config.CASE_DIR, "glazing"))
    return [os.path.join(folder, "%s_.csv" % m) for m in METRIC_FILES]


def perforated_metric_paths():
    """The three result files of the fully perforated facade (every element a void element,
    i.e. a frame), exported from Grasshopper to the folder <case>\\perforated."""
    folder = os.path.join(config.CASE_DIR, "perforated")
    return [os.path.join(folder, "%s_.csv" % m) for m in METRIC_FILES]


def comparison_cases():
    """All facades compared with the same sensors: (label, [UDI, UDI_low, UDI_up paths])."""
    return [("Fully glazed", glazing_metric_paths()),
            ("Perforated", perforated_metric_paths()),
            ("Second skin", final_metric_paths())]


def facade_image(label):
    """Geometry of each compared facade: image[row][col] (1 = solid, 0 = void),
    "glass" for the fully glazed facade, or None if the design file is missing.
      Perforated  -> every element void
      Second skin -> final_design.csv of the results folder"""
    if label == "Fully glazed":
        return "glass"
    if label == "Perforated":
        return [[0] * config.N_COLS for _ in range(config.N_ROWS)]
    path = os.path.join(config.OUT_DIR, "final_design.csv")
    return read_grid(path) if os.path.exists(path) else None


def draw_facade(ax, label):
    """Facade geometry, top left panel of every case in the comparison maps.
    Dimensions in m (no axis labels, to keep the panels large; say it in the caption)."""
    image = facade_image(label)
    ext = facade_extent()
    if image == "glass":
        ax.add_patch(plt.Rectangle((ext[0], ext[2]), ext[1] - ext[0], ext[3] - ext[2],
                                   facecolor="#dbe9f4", edgecolor="none"))
        title = "Facade: no second skin"
    elif image is None:
        ax.text((ext[0] + ext[1]) / 2, (ext[2] + ext[3]) / 2, "design file\nnot found",
                ha="center", va="center", color=MUTED, fontsize=6)
        title = "Facade"
    else:
        ax.imshow(image, origin="lower", extent=ext, cmap=SOLID_VOID, vmin=0, vmax=1,
                  interpolation="nearest")
        s = config.ELEMENT_SIZE                          # thin lines between the elements
        for k in range(config.N_COLS + 1):
            ax.axvline(k * s, color="#c8c8c8", lw=0.2)
        for k in range(config.N_ROWS + 1):
            ax.axhline(k * s, color="#c8c8c8", lw=0.2)
        n_solid = sum(map(sum, image))
        title = "Facade: %d / %d solid" % (n_solid, config.N_ROWS * config.N_COLS)
    ax.axhline(WORK_PLANE_HEIGHT, color=TARGET, lw=0.8, ls="--")
    ax.set_xlim(ext[0], ext[1])
    ax.set_ylim(ext[2], ext[3])
    ax.set_aspect("equal")
    ax.set_title(title, loc="left", color=INK)


def metric_summary(paths):
    """Mean and standard deviation of UDI, mean UDI_low and UDI_up, number of sensors
    below the UDI target and the lowest sensor UDI. None if one of the files does not exist."""
    if not all(os.path.exists(p) for p in paths):
        return None
    udi, low, up = [read_values(p) for p in paths]
    mean = sum(udi) / len(udi)
    sigma = (sum((v - mean) ** 2 for v in udi) / len(udi)) ** 0.5
    below = sum(1 for v in udi if v < config.UDI_TARGET)
    return {"mean": mean, "sigma": sigma,
            "low": sum(low) / len(low), "up": sum(up) / len(up),
            "below": below, "sensors": len(udi), "min": min(udi)}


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
    """Comparison maps as one table, one block per case, the blocks one below the other,
    the name of the case on the left of its block.
    Wide room (maps wider than tall): every case is a block of 2 x 2 panels
        facade geometry   | UDI
        UDI below 100 lx  | UDI above 2000 lx
    Narrow room (deep room, maps taller than wide): every case is one row of 4 panels
        facade geometry | UDI | UDI below 100 lx | UDI above 2000 lx
    the facade at the same scale as the maps, at their bottom edge (the window side).
    Width 6.3 in (text width of an A4 page, portrait). The height is at most PAGE_HEIGHT,
    so the cases (up to four) fit on one full page with room for the caption; if they do not fit at
    full width, the panels become smaller.
    Same colour scale (0-100 %) in all maps, one colour bar for the figure.
    cases = list of (case title, [UDI path, UDI_low path, UDI_up path])."""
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

    # sizes in inches
    PAGE_WIDTH, PAGE_HEIGHT = 6.3, 8.3
    LABEL, TICKS, GAP, BAR = 0.30, 0.25, 0.35, 0.90      # case name, y tick labels, column gap, colour bar
    ROW_GAP, CASE_GAP = 0.05, 0.16                        # between the rows of a block, between cases
    X_TICKS, MARGIN = 0.17, 0.05                          # x tick labels (last row only), page margin
    f = facade_extent()
    facade_ratio = (f[3] - f[2]) / (f[1] - f[0])          # height / width
    map_ratio = (ext[3] - ext[2]) / (ext[1] - ext[0])
    in_one_row = map_ratio > 1                            # narrow room: tall maps, four in a row
    n = len(rows)

    if in_one_row:
        TITLE = 0.30                                      # two-line titles over the narrow maps
        SMALL = 0.10                                      # gap between maps that share the y axis
        GAP = 0.15                                        # facade -> first map
        fixed_width = LABEL + TICKS + (GAP + TICKS) + 2 * SMALL + BAR
        # map width w; map height = facade height = w * map_ratio
        w = (PAGE_WIDTH - fixed_width) / ((f[1] - f[0]) / (ext[1] - ext[0]) + 3)
        block_height = lambda w: TITLE + w * map_ratio + ROW_GAP
    else:
        TITLE = 0.17
        fixed_width = LABEL + 2 * TICKS + GAP + BAR
        w = (PAGE_WIDTH - fixed_width) / 2
        block_height = lambda w: 2 * (TITLE + w * map_ratio + ROW_GAP)

    def figure_height(w):
        return n * block_height(w) + (n - 1) * CASE_GAP + X_TICKS + 2 * MARGIN

    if figure_height(w) > PAGE_HEIGHT:                     # too tall: smaller panels
        free = (PAGE_HEIGHT - (n - 1) * CASE_GAP - X_TICKS - 2 * MARGIN) / n
        rows_per_block = 1 if in_one_row else 2
        w = (free / rows_per_block - TITLE - ROW_GAP) / map_ratio
    h = w * map_ratio                                     # height of every panel
    facade_w = h / facade_ratio                           # width of the facade panel
    facade_h = h
    if in_one_row:                                        # facade at the same scale as the maps,
        scale = w / (ext[1] - ext[0])                     # inches per metre
        facade_w = (f[1] - f[0]) * scale
        facade_h = (f[3] - f[2]) * scale                  # placed at the bottom = the window side
    H = figure_height(w)
    print("  comparison maps: maps %.1f x %.1f cm, facade %.1f x %.1f cm, figure %.1f x %.1f cm"
          % (2.54 * w, 2.54 * h, 2.54 * facade_w, 2.54 * facade_h, 2.54 * PAGE_WIDTH, 2.54 * H))

    # panels of one block: (column left, row, width); row 0 = first row of the block
    if in_one_row:
        used = LABEL + TICKS + facade_w + (GAP + TICKS) + 2 * SMALL + 3 * w + BAR
        x = (PAGE_WIDTH - used) / 2 + LABEL + TICKS
        lefts = [x]
        x = x + facade_w
        for gap in (GAP + TICKS, SMALL, SMALL):          # y tick labels only on the first map
            x = x + gap
            lefts.append(x)
            x = x + w
        panels = [(lefts[0], 0, facade_w), (lefts[1], 0, w), (lefts[2], 0, w), (lefts[3], 0, w)]
        # (the facade panel is facade_w x facade_h, the maps w x h)
        texts = ["UDI\n%.1f %%, $\\sigma$ %.1f", "UDI < 100 lx\n%.1f %%", "UDI > 2000 lx\n%.1f %%"]
    else:
        used = LABEL + 2 * TICKS + GAP + 2 * w + BAR
        x = (PAGE_WIDTH - used) / 2 + LABEL + TICKS
        lefts = [x, x + w + GAP + TICKS]
        panels = [(lefts[0], 0, w), (lefts[1], 0, w), (lefts[0], 1, w), (lefts[1], 1, w)]
        texts = ["UDI: %.1f %%, $\\sigma$ %.1f", "UDI < 100 lx: %.1f %%", "UDI > 2000 lx: %.1f %%"]
    fig = plt.figure(figsize=(PAGE_WIDTH, H))

    def box(left, top, width, height):                     # inches from the top left -> figure fractions
        return [left / PAGE_WIDTH, (H - top - height) / H, width / PAGE_WIDTH, height / H]

    im = None
    top = MARGIN
    last_row = max(row for _, row, _ in panels)
    for i, (title, images, s) in enumerate(rows):
        block_top = top
        values = [(s["mean"], s["sigma"]), (s["low"],), (s["up"],)]
        for k, (left, row, width) in enumerate(panels):
            panel_top = top + TITLE + row * (h + ROW_GAP + TITLE)
            if k == 0:                                     # facade: bottom aligned with the maps
                ax = fig.add_axes(box(left, panel_top + h - facade_h, width, facade_h))
            else:
                ax = fig.add_axes(box(left, panel_top, width, h))
            if k == 0:                                     # the facade itself
                draw_facade(ax, title)
                text = ax.get_title(loc="left")
                if in_one_row:
                    text = text.replace(": ", "\n")
            else:
                im = ax.imshow(images[k - 1], origin="lower", extent=ext, cmap=LADYBUG,
                               vmin=0, vmax=100, interpolation="nearest")
                text = texts[k - 1] % values[k - 1]
            ax.set_title(text, loc="left", color=INK, fontsize=7, pad=2)
            x_ticks = (i == n - 1 and row == last_row and k > 0)   # x tick labels only under the last row
            if not x_ticks:
                ax.tick_params(labelbottom=False)
            if in_one_row and k >= 2:                      # same y axis as the first map
                ax.tick_params(labelleft=False)
        top = top + block_height(w)
        fig.text((lefts[0] - TICKS - LABEL / 2) / PAGE_WIDTH,      # name of the case, left of the block
                 1 - (block_top + top) / 2 / H, title, rotation=90, ha="center", va="center",
                 color=INK, fontsize=9, fontweight="bold")
        if i < n - 1:                                            # thin line between the cases
            y = 1 - (top + CASE_GAP / 2) / H
            fig.add_artist(plt.Line2D([0.02, 1 - BAR / PAGE_WIDTH], [y, y],
                                      color="#d0d0d0", lw=0.5))
            top = top + CASE_GAP

    bar_left = lefts[-1] + w + 0.25
    cax = fig.add_axes([bar_left / PAGE_WIDTH, 0.35, 0.10 / PAGE_WIDTH, 0.30])
    cb = fig.colorbar(im, cax=cax)
    cb.ax.tick_params(labelsize=7, width=0.5, length=2)
    cb.outline.set_linewidth(0.5)
    cb.set_label("% of occupied hours")
    for ext_name in ("png", "pdf"):                          # no tight bbox: keep the page size
        fig.savefig(os.path.join(config.OUT_DIR, name + "." + ext_name), dpi=300)
    plt.close(fig)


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
    - elements whose Wilson interval contains F* (low agreement on their final state)
    - stability: elements that change in the final design between the first half
      of the runs and all runs"""
    designs = read_run_designs()
    R = len(designs)
    if R == 0:
        return None
    n = len(designs[0])
    margin = 1.96 * (0.25 / R) ** 0.5

    # four zones: 0 high agreement void, 1 low agreement void,
    # 2 low agreement solid, 3 high agreement solid
    # (the final state comes from F*, the agreement from the Wilson interval)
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

    # low-agreement band in number of runs: void in band[0] ... band[1] of R runs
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


ZONE_NAMES = ["high agreement void", "low agreement void", "low agreement solid", "high agreement solid"]
ZONE_COLOURS = ["#ffffff", "#f3c58f", "#c8682a", "#3a3a3a"]


def frequency_and_uncertainty_figure(stats):
    """(a) void frequency F_e of every element over the R runs
       (b) agreement of the runs on the final state, four zones: high agreement void, low agreement
           void, low agreement solid, high agreement solid. Final state from F*, agreement from the
           95 % Wilson interval of F_e. The final geometry itself is in the comparison maps."""
    F = read_grid(os.path.join(config.OUT_DIR, "frequency_map.csv"))
    ext = facade_extent()
    n_rows, n_cols = config.N_ROWS, config.N_COLS
    zones = [[0] * n_cols for _ in range(n_rows)]
    for col in range(n_cols):
        for row in range(n_rows):
            zones[row][col] = stats["zones"][col * n_rows + row]

    title_loc = "center" if config.ROOM == "narrow" else "left"   # the title (b) is wider than the narrow facade
    fig, axes = plt.subplots(1, 2, figsize=(6.5, 2.7))
    im = axes[0].imshow(F, origin="lower", extent=ext, cmap=SEQ, vmin=0, vmax=1,
                        interpolation="nearest")
    axes[0].set_title("(a) Void frequency $F_e$, R = %d" % stats["R"], loc=title_loc, color=INK)
    cb = side_colorbar(fig, im, axes[0])
    cb.set_label("$F_e$")

    axes[1].imshow(zones, origin="lower", extent=ext, cmap=ListedColormap(ZONE_COLOURS),
                   vmin=0, vmax=3, interpolation="nearest")
    axes[1].set_title("(b) Element Agreement (low/high) of the final state", loc=title_loc, color=INK)
    spacer = make_axes_locatable(axes[1]).append_axes("right", size="3%", pad=0.06)
    spacer.axis("off")                                   # same width as panel (a) with its colour bar
    for ax in axes:
        ax.axhline(WORK_PLANE_HEIGHT, color=TARGET, lw=0.8, ls="--")
        ax.set_xlabel("Width (m)")
        ax.set_ylabel("Height (m)")

    n = len(stats["zones"])
    handles = []
    for name, colour, count in zip(ZONE_NAMES, ZONE_COLOURS, stats["zone_counts"]):
        handles.append(Patch(facecolor=colour, edgecolor=MUTED, linewidth=0.5,
                             label="%s: %d (%.1f %%)" % (name, count, 100.0 * count / n)))
    legend_title = None
    if stats["band"] is not None:
        legend_title = "low agreement = void in %d to %d of %d runs (95 %% Wilson interval contains $F^*$ = %.2f)" % (
            stats["band"][0], stats["band"][1], stats["R"], config.F_STAR)
    fig.tight_layout(rect=[0, 0.16, 1, 1])               # room for the legend under the panels
    legend = fig.legend(handles=handles, loc="lower center", bbox_to_anchor=(0.5, 0.0), ncol=4,
                        frameon=False, fontsize=7, title=legend_title, title_fontsize=7,
                        handlelength=1.2, columnspacing=1.2)
    legend.get_title().set_color(INK)
    save(fig, "frequency_and_uncertainty")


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
                lines.append("Low-agreement band (Wilson 95 %%): void in %d to %d of %d runs"
                             % (stats["band"][0], stats["band"][1], stats["R"]))
            lines.append("Low-agreement elements (Wilson 95 %% interval contains F* = %.2f): %.1f %%"
                         % (config.F_STAR, stats["uncertain_share"]))
            for name, count in zip(ZONE_NAMES, stats["zone_counts"]):
                lines.append("    %-21s %4d elements (%.1f %%)"
                             % (name + ":", count, 100.0 * count / n_elements))
        else:
            lines.append("Low-agreement elements: not computed, at least 4 runs are needed")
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

    # comparison: fully glazed, perforated and final geometry (same metrics, same sensors)
    # also saved as comparison.csv, one line per facade, for the table of the paper
    rows = []
    for label, paths in comparison_cases():
        s = metric_summary(paths)
        if s is not None:
            lines.append("%s: mean UDI %.1f %%, sigma UDI %.2f, below 100 lx %.1f %%, "
                         "above 2000 lx %.1f %%, sensors below %.0f %%: %d of %d, lowest sensor %.1f %%"
                         % (label, s["mean"], s["sigma"], s["low"], s["up"],
                            config.UDI_TARGET, s["below"], s["sensors"], s["min"]))
            rows.append("%s,%.2f,%.3f,%.2f,%.2f,%d,%d,%.2f"
                        % (label, s["mean"], s["sigma"], s["low"], s["up"],
                           s["below"], s["sensors"], s["min"]))
        else:
            lines.append("%s: result files not found" % label)
    if rows:
        with open(os.path.join(config.OUT_DIR, "comparison.csv"), "w") as f:
            f.write("facade,mean_UDI,sigma_UDI,below_100lx,above_2000lx,"
                    "sensors_below_target,sensors,lowest_sensor_UDI\n")
            f.write("\n".join(rows) + "\n")

    text = "\n".join(lines)
    with open(os.path.join(config.OUT_DIR, "report.txt"), "w") as f:
        f.write(text + "\n")
    print(text)


def make_report():
    log = read_table(os.path.join(config.OUT_DIR, "log.csv"))
    summary = read_table(os.path.join(config.OUT_DIR, "runs_summary.csv"))

    # 1. convergence
    convergence_figure(log)

    # 2. void frequency and agreement of the final state
    stats = frequency_statistics()
    if stats is not None and stats["R"] >= 4:     # with fewer than 4 runs no element can have high agreement
        frequency_and_uncertainty_figure(stats)

    # 3. comparison: fully glazed, perforated, second skin (the final geometry)
    if os.path.exists(config.SENSOR_FILE):
        cases = [(label, paths) for label, paths in comparison_cases()
                 if metric_summary(paths) is not None]
        if cases:
            metric_maps_figure(cases, "udi_maps_comparison")
    else:
        print("UDI maps skipped: SENSOR_FILE not found (%s)" % config.SENSOR_FILE)

    write_report(log, summary)


if __name__ == "__main__":
    make_report()
