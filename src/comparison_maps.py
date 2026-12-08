"""
T.O.DAY - comparison maps of the four facades of every case (Section 3.4 of the paper):
    G  fully glazed facade, no second skin       data/<case>/glazing/
    P  fully perforated second skin               data/<case>/perforated/
    L  fixed louvres, the variation chosen by louvres_table.py (Appendix B)   data/<case>/louvre/
    O  optimized second skin (final design)       data/<case>/results/archive/*_r0_k0.csv
For every facade, on one A4 page: facade elevation | UDI | UDI < 100 lx | UDI > 2000 lx.
Same colour scale (0-100 %) in all maps, the Ladybug colours, as report.py.

Sensor order
    All maps are drawn in the sensor order of the pre-runs (data/<case>/precalc/sensors.csv).
    The archive keeps the results of the optimized skin (r0_k0) as Grasshopper wrote them. If the
    loop sensors were saved (archive/sensors_r0.csv or sensors_r1.csv), the results are put in the
    order of the pre-runs with the coordinates, as main.py did during the run (grasshopper.py);
    otherwise the loop and the pre-runs had the same order.
    The files of G, P and L come straight from Grasshopper, in the sensor order of their own model,
    which may be rotated by 180 degrees. Each of them is put in the order of the pre-runs either as
    it is or rotated by 180 degrees, whichever agrees with the light of the optimized skin: the
    pattern (UDI_up - UDI_low) is brighter near the glazing in every facade.
    The scores are printed; a facade with no clear answer is reported.
    The maps are drawn with the glazing at the bottom edge, as in Fig. 5 of the paper
    (y = distance from the glazing).

Writes  results/<case>/udi_maps_comparison.png / .pdf
        results/<case>/comparison.csv   numbers of the four facades (Table 4)

Run from the root of the repository:
    python src/comparison_maps.py              all four cases
    python src/comparison_maps.py narrow_east  one case
Needs matplotlib:  pip install matplotlib
"""
import os
import re
import sys
import math
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap, ListedColormap
from louvres_table import chosen_louvre, openness

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # root of the repository
CASES = ["wide_east", "wide_south", "narrow_east", "narrow_south"]
METRICS = ["UDI", "UDI_low", "UDI_up"]
N_ROWS = 20
ELEMENT_SIZE = 0.15                 # m
UDI_TARGET = 80.0                   # %
WORK_PLANE_HEIGHT = 0.75            # m, dashed line on the facade drawings
LOUVRE_DEPTH = 12.0                 # cm
LOUVRE_THICKNESS = 2.0              # cm
CLEAR = 0.3                         # minimum difference of the two orientation scores

# ------------------------------------------------------------------
# Style (as report.py)
# ------------------------------------------------------------------
INK = "#1a1a1a"
MUTED = "#666666"
TARGET = "#b42318"
LADYBUG = LinearSegmentedColormap.from_list("ladybug", [
    (75 / 255, 107 / 255, 169 / 255), (115 / 255, 147 / 255, 202 / 255),
    (170 / 255, 200 / 255, 247 / 255), (193 / 255, 213 / 255, 208 / 255),
    (245 / 255, 239 / 255, 103 / 255), (252 / 255, 230 / 255, 74 / 255),
    (239 / 255, 156 / 255, 21 / 255), (234 / 255, 123 / 255, 0 / 255),
    (234 / 255, 74 / 255, 0 / 255), (234 / 255, 38 / 255, 0 / 255)])
SOLID_VOID = ListedColormap(["#ffffff", "#3a3a3a"])     # 0 = void (white), 1 = solid (dark)
GLASS = "#dbe9f4"
BLADE = "#3a3a3a"

plt.rcParams.update({"font.family": "sans-serif", "font.size": 8, "axes.linewidth": 0.6,
                     "axes.edgecolor": MUTED, "xtick.color": MUTED, "ytick.color": MUTED,
                     "axes.titlesize": 8, "axes.labelsize": 8,
                     "xtick.labelsize": 7, "ytick.labelsize": 7, "legend.fontsize": 7,
                     "pdf.fonttype": 42})


# ------------------------------------------------------------------
# Reading
# ------------------------------------------------------------------
def read_values(path):
    """All numbers of a result file, in order (one line or many)."""
    values = []
    with open(path) as f:
        for line in f:
            for item in line.strip().split(","):
                item = item.strip().strip('"')
                if item != "":
                    values.append(float(item))
    return values


def read_points(path):
    """x,y of every sensor (same formats as grasshopper.read_points)."""
    with open(path) as f:
        text = f.read()
    items = re.findall(r'"([^"]*)"', text) if '"' in text else text.splitlines()
    points = []
    for item in items:
        parts = [p for p in re.split(r"[,\s]+", item.strip()) if p != ""]
        if len(parts) >= 2:
            points.append((round(float(parts[0]), 3), round(float(parts[1]), 3)))
    return points


def read_grid(path):
    """Design file (one line per facade column, bottom -> top) -> image[row][col], row 0 at the bottom."""
    columns = []
    with open(path) as f:
        for line in f:
            if line.strip() != "":
                columns.append([float(v) for v in line.strip().split(",") if v.strip() != ""])
    return [[columns[c][r] for c in range(len(columns))] for r in range(len(columns[0]))]


# ------------------------------------------------------------------
# Sensor order
# ------------------------------------------------------------------
def rotation_order(points):
    """For every sensor, the index of the sensor at the opposite position of the grid
    (rotation by 180 degrees: mirrored in x and in y)."""
    xs = sorted(set(x for x, y in points))
    ys = sorted(set(y for x, y in points))
    index = {}
    for i, p in enumerate(points):
        index[p] = i
    order = []
    for x, y in points:
        x2 = xs[len(xs) - 1 - xs.index(x)]
        y2 = ys[len(ys) - 1 - ys.index(y)]
        order.append(index[(x2, y2)])
    return order


def coordinate_order(pre_points, loop_points, tol=0.001):
    """For every pre-run sensor, the index of the same point in the loop results
    (grids compared relative to their lower-left corner, as grasshopper.sensor_order)."""
    px0 = min(x for x, y in pre_points)
    py0 = min(y for x, y in pre_points)
    lx0 = min(x for x, y in loop_points)
    ly0 = min(y for x, y in loop_points)
    key = lambda x, y: (round(x / tol), round(y / tol))
    index = {}
    for i, (x, y) in enumerate(loop_points):
        index[key(x - lx0, y - ly0)] = i
    return [index[key(x - px0, y - py0)] for x, y in pre_points]


def correlation(a, b):
    n = len(a)
    ma, mb = sum(a) / n, sum(b) / n
    sab = sum((x - ma) * (y - mb) for x, y in zip(a, b))
    saa = sum((x - ma) ** 2 for x in a)
    sbb = sum((y - mb) ** 2 for y in b)
    if saa == 0 or sbb == 0:
        return 0.0
    return sab / (saa * sbb) ** 0.5


def align(values, reference, turn):
    """Put the three metrics of a Grasshopper facade in the order of the pre-runs.
    values = [UDI, UDI_low, UDI_up]; reference = (UDI_up - UDI_low) of the optimized skin.
    Returns the aligned values, the chosen orientation and the two scores."""
    pattern = [u - l for u, l in zip(values[2], values[1])]
    score_as_is = correlation(pattern, reference)
    score_turned = correlation([pattern[i] for i in turn], reference)
    if score_turned > score_as_is:
        return [[v[i] for i in turn] for v in values], "rotated 180", score_as_is, score_turned
    return values, "as is", score_as_is, score_turned


# ------------------------------------------------------------------
# Numbers and images
# ------------------------------------------------------------------
def summary(udi, low, up):
    n = len(udi)
    mean = sum(udi) / n
    sigma = (sum((v - mean) ** 2 for v in udi) / n) ** 0.5
    return {"mean": mean, "sigma": sigma, "low": sum(low) / n, "up": sum(up) / n,
            "below": sum(1 for v in udi if v < UDI_TARGET), "sensors": n, "min": min(udi)}


def sensor_image(values, points, glazing_at_top):
    """Values in the order of the pre-runs -> image on the work plane, glazing at the bottom edge.
    x = position across the room, y = distance from the glazing (m), both from 0."""
    xs = sorted(set(x for x, y in points))
    ys = sorted(set(y for x, y in points))
    image = [[float("nan")] * len(xs) for _ in ys]
    for (x, y), v in zip(points, values):
        row = ys.index(y)
        if glazing_at_top:                     # turn the map so that the glazing is at the bottom
            row = len(ys) - 1 - row
        image[row][xs.index(x)] = v
    dx = xs[1] - xs[0]
    dy = ys[1] - ys[0]
    return image, [0.0, len(xs) * dx, 0.0, len(ys) * dy]


# ------------------------------------------------------------------
# Facade drawings
# ------------------------------------------------------------------
def facade_extent(n_cols):
    return [0, n_cols * ELEMENT_SIZE, 0, N_ROWS * ELEMENT_SIZE]


def grid_lines(ax, n_cols):
    for k in range(n_cols + 1):
        ax.axvline(k * ELEMENT_SIZE, color="#c8c8c8", lw=0.2)
    for k in range(N_ROWS + 1):
        ax.axhline(k * ELEMENT_SIZE, color="#c8c8c8", lw=0.2)


def draw_facade(ax, facade, n_cols):
    """Facade elevation, first panel of every block. Returns the panel title."""
    ext = facade_extent(n_cols)
    W, H = ext[1], ext[3]
    kind = facade[0]
    if kind == "glass":
        ax.add_patch(plt.Rectangle((0, 0), W, H, facecolor=GLASS, edgecolor="none"))
        title = "Facade: no second skin"
    elif kind == "perforated":
        ax.imshow([[0] * n_cols for _ in range(N_ROWS)], origin="lower", extent=ext,
                  cmap=SOLID_VOID, vmin=0, vmax=1, interpolation="nearest")
        grid_lines(ax, n_cols)
        title = "Facade: 0 / %d solid" % (N_ROWS * n_cols)
    elif kind == "design":
        image = read_grid(facade[1])
        ax.imshow(image, origin="lower", extent=ext, cmap=SOLID_VOID, vmin=0, vmax=1,
                  interpolation="nearest")
        grid_lines(ax, n_cols)
        title = "Facade: %d / %d solid" % (sum(map(sum, image)), N_ROWS * n_cols)
    else:                                        # ("louvres", direction, spacing cm, slope degrees)
        direction, spacing, slope = facade[1], facade[2], facade[3]
        ax.add_patch(plt.Rectangle((0, 0), W, H, facecolor=GLASS, edgecolor="none"))
        a = math.radians(slope)
        blade = (LOUVRE_DEPTH * math.sin(a) + LOUVRE_THICKNESS * math.cos(a)) / 100.0   # m, seen in elevation
        across = H if direction == "horizontal" else W
        pos = 0.0
        while pos < across - 1e-6:
            b = min(blade, across - pos)
            if direction == "horizontal":
                ax.add_patch(plt.Rectangle((0, pos), W, b, facecolor=BLADE, edgecolor="none"))
            else:
                ax.add_patch(plt.Rectangle((pos, 0), b, H, facecolor=BLADE, edgecolor="none"))
            pos += spacing / 100.0
        title = "Facade: %s louvres, %.1f %% open" % (direction, openness(spacing, slope))
    ax.axhline(WORK_PLANE_HEIGHT, color=TARGET, lw=0.8, ls="--")
    ax.set_xlim(ext[0], ext[1])
    ax.set_ylim(ext[2], ext[3])
    ax.set_aspect("equal")
    return title


# ------------------------------------------------------------------
# Figure (layout of report.py: one block per facade)
# ------------------------------------------------------------------
def maps_figure(rows, ext, n_cols, path_without_extension):
    """rows = list of (label, facade, [UDI image, low image, up image], numbers).
    Wide room (maps wider than deep): every facade is a block of 2 x 2 panels.
    Narrow room (maps deeper than wide): every facade is one row of 4 panels.
    Width 6.3 in (A4 text width), height at most PAGE_HEIGHT."""
    PAGE_WIDTH, PAGE_HEIGHT = 6.3, 8.3
    LABEL, TICKS, GAP, BAR = 0.30, 0.25, 0.35, 0.90
    ROW_GAP, CASE_GAP = 0.05, 0.16
    X_TICKS, MARGIN = 0.17, 0.05
    f = facade_extent(n_cols)
    facade_ratio = (f[3] - f[2]) / (f[1] - f[0])
    map_ratio = (ext[3] - ext[2]) / (ext[1] - ext[0])
    in_one_row = map_ratio > 1
    n = len(rows)

    if in_one_row:
        TITLE, SMALL, GAP = 0.30, 0.10, 0.15
        fixed_width = LABEL + TICKS + (GAP + TICKS) + 2 * SMALL + BAR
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
        w = (free / (1 if in_one_row else 2) - TITLE - ROW_GAP) / map_ratio
    h = w * map_ratio
    facade_w, facade_h = h / facade_ratio, h
    if in_one_row:                                         # facade at the same scale as the maps
        scale = w / (ext[1] - ext[0])
        facade_w, facade_h = (f[1] - f[0]) * scale, (f[3] - f[2]) * scale
    H = figure_height(w)

    if in_one_row:
        used = LABEL + TICKS + facade_w + (GAP + TICKS) + 2 * SMALL + 3 * w + BAR
        x = (PAGE_WIDTH - used) / 2 + LABEL + TICKS
        lefts = [x]
        x = x + facade_w
        for gap in (GAP + TICKS, SMALL, SMALL):
            x = x + gap
            lefts.append(x)
            x = x + w
        panels = [(lefts[0], 0, facade_w), (lefts[1], 0, w), (lefts[2], 0, w), (lefts[3], 0, w)]
        texts = ["UDI\n%.1f %%, $\\sigma$ %.1f", "UDI < 100 lx\n%.1f %%", "UDI > 2000 lx\n%.1f %%"]
    else:
        used = LABEL + 2 * TICKS + GAP + 2 * w + BAR
        x = (PAGE_WIDTH - used) / 2 + LABEL + TICKS
        lefts = [x, x + w + GAP + TICKS]
        panels = [(lefts[0], 0, w), (lefts[1], 0, w), (lefts[0], 1, w), (lefts[1], 1, w)]
        texts = ["UDI: %.1f %%, $\\sigma$ %.1f", "UDI < 100 lx: %.1f %%", "UDI > 2000 lx: %.1f %%"]
    fig = plt.figure(figsize=(PAGE_WIDTH, H))

    def box(left, top, width, height):
        return [left / PAGE_WIDTH, (H - top - height) / H, width / PAGE_WIDTH, height / H]

    im = None
    top = MARGIN
    last_row = max(row for _, row, _ in panels)
    for i, (label, facade, images, s) in enumerate(rows):
        block_top = top
        values = [(s["mean"], s["sigma"]), (s["low"],), (s["up"],)]
        for k, (left, row, width) in enumerate(panels):
            panel_top = top + TITLE + row * (h + ROW_GAP + TITLE)
            if k == 0:                                     # facade: bottom aligned with the maps
                ax = fig.add_axes(box(left, panel_top + h - facade_h, width, facade_h))
                text = draw_facade(ax, facade, n_cols)
                if in_one_row:
                    text = text.replace(": ", "\n", 1).replace(" louvres, ", " louvres\n")
            else:
                ax = fig.add_axes(box(left, panel_top, width, h))
                im = ax.imshow(images[k - 1], origin="lower", extent=ext, cmap=LADYBUG,
                               vmin=0, vmax=100, interpolation="nearest")
                text = texts[k - 1] % values[k - 1]
            ax.set_title(text, loc="left", color=INK, fontsize=7, pad=2)
            if not (i == n - 1 and row == last_row and k > 0):
                ax.tick_params(labelbottom=False)
            if in_one_row and k >= 2:
                ax.tick_params(labelleft=False)
        top = top + block_height(w)
        fig.text((lefts[0] - TICKS - LABEL / 2) / PAGE_WIDTH, 1 - (block_top + top) / 2 / H, label,
                 rotation=90, ha="center", va="center", color=INK, fontsize=9, fontweight="bold")
        if i < n - 1:
            y = 1 - (top + CASE_GAP / 2) / H
            fig.add_artist(plt.Line2D([0.02, 1 - BAR / PAGE_WIDTH], [y, y], color="#d0d0d0", lw=0.5))
            top = top + CASE_GAP

    bar_left = lefts[-1] + w + 0.25
    cax = fig.add_axes([bar_left / PAGE_WIDTH, 0.35, 0.10 / PAGE_WIDTH, 0.30])
    cb = fig.colorbar(im, cax=cax)
    cb.ax.tick_params(labelsize=7, width=0.5, length=2)
    cb.outline.set_linewidth(0.5)
    cb.set_label("% of occupied hours")
    for ext_name in ("png", "pdf"):
        fig.savefig(path_without_extension + "." + ext_name, dpi=300)
    plt.close(fig)


# ------------------------------------------------------------------
def case_maps(case):
    data = os.path.join(ROOT, "data", case)
    out_dir = os.path.join(ROOT, "results", case)
    n_cols = 20 if case.startswith("narrow") else 40
    points = read_points(os.path.join(data, "precalc", "sensors.csv"))
    turn = rotation_order(points)

    # optimized skin: put in the sensor order of the pre-runs, if the loop sensors were saved
    archive = os.path.join(data, "results", "archive")
    o_values = [read_values(os.path.join(archive, "%s_r0_k0.csv" % m)) for m in METRICS]
    for name in ("sensors_r0.csv", "sensors_r1.csv"):
        loop_file = os.path.join(archive, name)
        if os.path.exists(loop_file):
            order = coordinate_order(points, read_points(loop_file))
            o_values = [[v[i] for i in order] for v in o_values]
            print("\n%s: optimized skin put in the sensor order of the pre-runs with %s" % (case, name))
            break
    reference = [u - l for u, l in zip(o_values[2], o_values[1])]

    facades = [("Fully glazed (G)", [os.path.join(data, "glazing", "%s_.csv" % m) for m in METRICS], ("glass",)),
               ("Perforated (P)", [os.path.join(data, "perforated", "%s_.csv" % m) for m in METRICS], ("perforated",))]
    louvre = chosen_louvre(case)
    if louvre is not None:
        i, j, spacing, slope, direction = louvre
        facades.append(("Louvres (L)", [os.path.join(data, "louvre", "%sdistance%d_slope%d_.csv" % (m, i, j))
                                         for m in METRICS], ("louvres", direction, spacing, slope)))

    aligned = []
    print("\n%s: orientation of every facade in the sensor order of the pre-runs" % case)
    print("  facade              as is   rotated 180   chosen")
    for label, paths, facade in facades:
        if not all(os.path.exists(p) for p in paths):
            print("  %-18s files not found, left out" % label)
            continue
        values, chosen, s0, s1 = align([read_values(p) for p in paths], reference, turn)
        note = "" if abs(s1 - s0) >= CLEAR else "   <- NOT CLEAR, check the map"
        print("  %-18s %+.2f   %+.2f         %s%s" % (label, s0, s1, chosen, note))
        aligned.append((label, facade, values))
    aligned.append(("Second skin (O)", ("design", os.path.join(out_dir, "final_design.csv")), o_values))

    # the glazing is on the side where the fully glazed facade (or the optimized skin) is brighter
    ref_up = aligned[0][2][2]
    ys = [y for x, y in points]
    glazing_at_top = correlation(ref_up, ys) > 0

    rows, lines, ext = [], [], None
    for label, facade, (udi, low, up) in aligned:
        images = []
        for v in (udi, low, up):
            image, ext = sensor_image(v, points, glazing_at_top)
            images.append(image)
        s = summary(udi, low, up)
        rows.append((label, facade, images, s))
        lines.append("%s,%.2f,%.3f,%.2f,%.2f,%d,%d,%.2f" % (label, s["mean"], s["sigma"], s["low"], s["up"],
                                                        s["below"], s["sensors"], s["min"]))
    maps_figure(rows, ext, n_cols, os.path.join(out_dir, "udi_maps_comparison"))
    with open(os.path.join(out_dir, "comparison.csv"), "w") as f:
        f.write("facade,mean_UDI,sigma_UDI,below_100lx,above_2000lx,sensors_below_target,sensors,lowest_sensor_UDI\n")
        f.write("\n".join(lines) + "\n")
    for line in lines:
        print("  " + line)
    print("  written: results/%s/udi_maps_comparison.png / .pdf, comparison.csv" % case)


def main():
    cases = sys.argv[1:] if len(sys.argv) > 1 else CASES
    for case in cases:
        case_maps(case)


if __name__ == "__main__":
    main()
