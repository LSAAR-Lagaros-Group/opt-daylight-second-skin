"""
T.O.DAY - comparison of the optimized layout O with random layouts of equal openness
(Appendix C of the paper).

For every case, N random layouts with the same number of voids as O were simulated in
Grasshopper (component src/gh_components/random_full.py, seeds 1..N). This script compares O with them.

Main statistic, declared before the simulations: sigma UDI.
    k = number of random layouts with sigma UDI <= sigma UDI of O (ties count against O)
    p = (k + 1) / (N + 1)                   rank of O among the N + 1 layouts
    Z = (mean sigma of R - sigma of O) / standard deviation of sigma of R
The other metrics (mean UDI, below 100 lx, above 2000 lx, lowest sensor) are reported
descriptively, without p.
It also counts the voids of every layout in four height bands of the facade, the first one
below the sill (0-0.9 m), and their correlation with mean UDI and sigma UDI.

Reads   results/<case>/final_design.csv                       layout O (one line per column)
        data/<case>/results/archive/UDI_r0_k0.csv              simulation of O (and UDI_low, UDI_up)
        data/<case>/random/design_s{s}.csv                     random layout of seed s
        data/<case>/random/{s}UDI_.csv                         its simulation (and {s}UDI_low_, {s}UDI_up_)
Writes  results/random_test.csv          one line per case (Table C.7 of the paper)
        results/<case>/random_layouts.csv one line per random layout
        results/random_test.txt          the same numbers, readable

Run from the root of the repository:
    python src/random_test.py
Standard library only.
"""
import os
import glob

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # root of the repository
CASES = ["wide_east", "wide_south", "narrow_east", "narrow_south"]     # order of the paper

N_ROWS = 20                    # elements in height (element e: column e // 20, row e % 20, from the bottom)
ELEMENT_SIZE = 0.15            # m
UDI_TARGET = 80.0              # %
# height bands of the facade, in rows from the bottom: 0-0.9 m (below the sill), 0.9-1.5 m,
# 1.5-2.25 m, 2.25-3.0 m
BANDS = [("0.00-0.90 m", 0, 6), ("0.90-1.50 m", 6, 10), ("1.50-2.25 m", 10, 15), ("2.25-3.00 m", 15, 20)]


# ------------------------------------------------------------------
# Reading
# ------------------------------------------------------------------
def read_values(path):
    """All numbers of a file, in order (one line or many)."""
    values = []
    with open(path) as f:
        for line in f:
            for item in line.strip().split(","):
                item = item.strip().strip('"')
                if item != "":
                    values.append(float(item))
    return values


def read_design(path):
    """Design file, one line per facade column, bottom -> top -> flat list in element order
    (1 = solid, 0 = void)."""
    return [int(round(v)) for v in read_values(path)]


# ------------------------------------------------------------------
# Numbers of one layout
# ------------------------------------------------------------------
def metrics(udi, low, up):
    n = len(udi)
    mean = sum(udi) / n
    sigma = (sum((v - mean) ** 2 for v in udi) / n) ** 0.5
    return {"mean": mean, "sigma": sigma, "low": sum(low) / n, "up": sum(up) / n,
            "below": sum(1 for v in udi if v < UDI_TARGET), "min": min(udi)}


def band_voids(design):
    """Number of voids in every height band."""
    counts = []
    for name, first, last in BANDS:
        n = 0
        for e, state in enumerate(design):
            if state == 0 and first <= e % N_ROWS < last:
                n = n + 1
        counts.append(n)
    return counts


def layout(design_path, udi_paths):
    udi, low, up = [read_values(p) for p in udi_paths]
    design = read_design(design_path)
    row = metrics(udi, low, up)
    row["voids"] = design.count(0)
    row["bands"] = band_voids(design)
    row["design"] = design
    return row


# ------------------------------------------------------------------
# Simple statistics
# ------------------------------------------------------------------
def mean_of(values):
    return sum(values) / len(values)


def sample_sd(values):
    m = mean_of(values)
    return (sum((v - m) ** 2 for v in values) / (len(values) - 1)) ** 0.5


def correlation(x, y):
    """Pearson correlation coefficient."""
    mx, my = mean_of(x), mean_of(y)
    sxy = sum((a - mx) * (b - my) for a, b in zip(x, y))
    sxx = sum((a - mx) ** 2 for a in x)
    syy = sum((b - my) ** 2 for b in y)
    if sxx == 0 or syy == 0:
        return float("nan")
    return sxy / (sxx * syy) ** 0.5


# ------------------------------------------------------------------
def test_case(case):
    """O against the random layouts of one case. Returns a dictionary of numbers, or None."""
    data = os.path.join(ROOT, "data", case)
    o_design = os.path.join(ROOT, "results", case, "final_design.csv")
    o_files = [os.path.join(data, "results", "archive", "%s_r0_k0.csv" % m) for m in ("UDI", "UDI_low", "UDI_up")]
    folder = os.path.join(data, "random")
    if not os.path.exists(o_design) or not all(os.path.exists(p) for p in o_files):
        print("%s: final design or its simulation not found, skipped" % case)
        return None
    seeds = sorted(int(os.path.basename(p)[len("design_s"):-4]) for p in glob.glob(os.path.join(folder, "design_s*.csv")))
    if not seeds:
        print("%s: no random layouts in %s, skipped" % (case, folder))
        return None

    O = layout(o_design, o_files)
    R = []
    for s in seeds:
        files = [os.path.join(folder, "%d%s_.csv" % (s, m)) for m in ("UDI", "UDI_low", "UDI_up")]
        if not all(os.path.exists(p) for p in files):
            print("%s: seed %d has no result files, left out" % (case, s))
            continue
        r = layout(os.path.join(folder, "design_s%d.csv" % s), files)
        r["seed"] = s
        r["differ"] = sum(1 for a, b in zip(r["design"], O["design"]) if a != b)
        if r["voids"] != O["voids"]:
            print("%s: WARNING seed %d has %d voids, O has %d" % (case, s, r["voids"], O["voids"]))
        R.append(r)

    N = len(R)
    sigmas = [r["sigma"] for r in R]
    k = sum(1 for v in sigmas if v <= O["sigma"])
    result = {"case": case, "N": N, "voids": O["voids"], "O": O, "R": R, "k": k,
              "p": (k + 1.0) / (N + 1.0),
              "Z": (mean_of(sigmas) - O["sigma"]) / sample_sd(sigmas),
              "rank": k + 1}
    # descriptive counts: how many random layouts reach O
    result["mean_ge_O"] = sum(1 for r in R if r["mean"] >= O["mean"])
    result["low_le_O"] = sum(1 for r in R if r["low"] <= O["low"])
    result["up_le_O"] = sum(1 for r in R if r["up"] <= O["up"])
    result["min_ge_O"] = sum(1 for r in R if r["min"] >= O["min"])
    result["all_ge_target"] = sum(1 for r in R if r["below"] == 0)
    result["better_in_all"] = sum(1 for r in R if r["sigma"] <= O["sigma"] and r["mean"] >= O["mean"]
                                  and r["low"] <= O["low"] and r["min"] >= O["min"])
    # height bands: mean voids of R and correlation with mean UDI and sigma UDI
    result["bands"] = []
    for b in range(len(BANDS)):
        x = [r["bands"][b] for r in R]
        result["bands"].append((BANDS[b][0], O["bands"][b], mean_of(x),
                                correlation(x, [r["mean"] for r in R]),
                                correlation(x, sigmas)))
    return result


def value_range(R, key):
    values = [r[key] for r in R]
    return mean_of(values), min(values), max(values)


def write_case_file(res):
    path = os.path.join(ROOT, "results", res["case"], "random_layouts.csv")
    lines = ["seed,voids,elements_different_from_O,mean_UDI,sigma_UDI,below_100lx,above_2000lx,"
             "sensors_below_target,lowest_sensor_UDI," + ",".join("voids_" + b[0].replace(" ", "") for b in BANDS)]
    for r in sorted(res["R"], key=lambda r: r["seed"]):
        lines.append("%d,%d,%d,%.3f,%.4f,%.3f,%.3f,%d,%.2f,%s"
                     % (r["seed"], r["voids"], r["differ"], r["mean"], r["sigma"], r["low"], r["up"],
                        r["below"], r["min"], ",".join(str(v) for v in r["bands"])))
    with open(path, "w") as f:
        f.write("\n".join(lines) + "\n")


def main():
    results = [res for res in (test_case(c) for c in CASES) if res is not None]
    text = []
    table = ["case,voids,N,k,p,Z,rank_of_O,"
             "O_mean_UDI,O_sigma_UDI,O_below_100lx,O_above_2000lx,O_lowest_sensor,"
             "R_mean_UDI,R_mean_UDI_min,R_mean_UDI_max,R_sigma_UDI,R_sigma_UDI_min,R_sigma_UDI_max,"
             "R_below_100lx,R_below_100lx_min,R_below_100lx_max,R_above_2000lx,R_above_2000lx_min,R_above_2000lx_max,"
             "R_lowest_sensor,R_lowest_sensor_min,R_lowest_sensor_max,R_sensors_below_target,"
             "R_mean_ge_O,R_below_100lx_le_O,R_above_2000lx_le_O,R_lowest_ge_O,R_all_sensors_ge_target,R_better_in_all"]
    for res in results:
        O, R = res["O"], res["R"]
        cols = [value_range(R, key) for key in ("mean", "sigma", "low", "up", "min")]
        below = mean_of([r["below"] for r in R])
        table.append("%s,%d,%d,%d,%.2f,%.2f,%d,%.2f,%.3f,%.2f,%.2f,%.2f,%s,%.2f,%d,%d,%d,%d,%d,%d"
                     % (res["case"], res["voids"], res["N"], res["k"], res["p"], res["Z"], res["rank"],
                        O["mean"], O["sigma"], O["low"], O["up"], O["min"],
                        ",".join("%.3f,%.3f,%.3f" % c for c in cols), below,
                        res["mean_ge_O"], res["low_le_O"], res["up_le_O"], res["min_ge_O"],
                        res["all_ge_target"], res["better_in_all"]))
        write_case_file(res)

        N = res["N"]
        text.append("%s: %d voids, %d random layouts" % (res["case"], res["voids"], N))
        text.append("  sigma UDI: k = %d, p = %.2f, Z = %.2f, O ranks %d of %d"
                    % (res["k"], res["p"], res["Z"], res["rank"], N + 1))
        text.append("                    O       R mean   [min - max]")
        names = ["mean UDI", "sigma UDI", "below 100 lx", "above 2000 lx", "lowest sensor"]
        keys = ["mean", "sigma", "low", "up", "min"]
        for name, key, c in zip(names, keys, cols):
            text.append("  %-14s %7.2f   %7.2f   [%.2f - %.2f]" % (name, O[key], c[0], c[1], c[2]))
        text.append("  random layouts that reach O: mean UDI %d/%d, below 100 lx %d/%d, above 2000 lx %d/%d, "
                    "lowest sensor %d/%d, all four together %d/%d"
                    % (res["mean_ge_O"], N, res["low_le_O"], N, res["up_le_O"], N, res["min_ge_O"], N,
                       res["better_in_all"], N))
        text.append("  random layouts with all sensors >= %.0f %%: %d/%d (O: %s)"
                    % (UDI_TARGET, res["all_ge_target"], N, "yes" if O["below"] == 0 else "no"))
        text.append("  voids per height band   O    R mean   corr. with mean UDI   corr. with sigma UDI")
        for name, o_count, r_mean, c_mean, c_sigma in res["bands"]:
            text.append("    %-20s %4d   %6.1f   %+.2f                 %+.2f" % (name, o_count, r_mean, c_mean, c_sigma))
        text.append("")

    out_csv = os.path.join(ROOT, "results", "random_test.csv")
    out_txt = os.path.join(ROOT, "results", "random_test.txt")
    with open(out_csv, "w") as f:
        f.write("\n".join(table) + "\n")
    with open(out_txt, "w") as f:
        f.write("\n".join(text) + "\n")
    print("\n".join(text))
    print("written: %s, %s and results/<case>/random_layouts.csv" % (out_csv, out_txt))


if __name__ == "__main__":
    main()
