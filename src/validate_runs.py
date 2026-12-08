"""
validate_runs.py - independent check of the T.O.DAY runs.

Recomputes, for every iteration of every run, which facade elements should change
according to the equations of the paper, using only the files saved by the runs:

  <case>/precalc/average{e}_.csv            illuminance map of element e (pre-runs)
  <case>/results/archive/UDI_low_r{r}_k{k}.csv
  <case>/results/archive/UDI_up_r{r}_k{k}.csv
  <case>/results/archive/UDI_r{r}_k{k}.csv
  <case>/results/archive/design_r{r}_k{k}.csv   (1 = solid, 0 = void)

and compares them with the elements that actually changed between design_k and design_k+1.
No Rhino, Grasshopper or Radiance is needed; only Python 3 and numpy.

Equations (paper, Section 2.3):
  w_s      = (UDI_low_s - UDI_up_s) / 100
  alpha_e  = sum_s w_s * E_{e,s}
  alpha~_e = sum_j H_ej alpha_j / sum_j H_ej,   H_ej = max(0, r_min - d_ej)
  alpha^_e = (alpha~_e^k + alpha^_e^{k-1}) / 2  (alpha^ = alpha~ at the first iteration)
Update rule:
  removed elements = the solids with the highest alpha^
  restored elements = the voids with the lowest alpha^
  phase 1 (mean UDI < target): each exchanged solid has a higher alpha^ than the restored void
  phase 2 (mean UDI >= target): removed solids have alpha^ > 0, restored voids have alpha^ < 0

Repository layout (default):
  data/<case>/precalc/average{e}_.csv
  data/<case>/results/archive/design_r{r}_k{k}.csv, UDI_r{r}_k{k}.csv, UDI_low_r{r}_k{k}.csv, UDI_up_r{r}_k{k}.csv
  (results/<case>/archive/ and archive.zip in either place are also accepted)

Usage
  From any folder:
    python src/validate_runs.py                 (all four cases)
    python src/validate_runs.py narrow_east     (one case)

  If the pre-run maps and the run archive are elsewhere, give both folders:
    python validate_runs.py --name narrow_east --precalc path/to/precalc --archive path/to/archive
  (the folder with the average{e}_.csv files, and the folder with the design_r*_k*.csv / UDI_*_r*_k*.csv files)

"""
import argparse
import glob
import io
import os
import re
import zipfile

import numpy as np


def load(path):
    return np.loadtxt(path, delimiter=",").ravel()


class Archive:
    """Per-iteration files, read from a folder or from a .zip with the same file names."""

    def __init__(self, path):
        self.zip = None
        if os.path.isdir(path):
            self.names = {os.path.basename(f): f for f in glob.glob(os.path.join(path, "*.csv"))}
        elif os.path.isfile(path + ".zip") or path.endswith(".zip"):
            zpath = path if path.endswith(".zip") else path + ".zip"
            self.zip = zipfile.ZipFile(zpath)
            self.names = {os.path.basename(n): n for n in self.zip.namelist() if n.endswith(".csv")}
        else:
            self.names = {}

    def has(self, name):
        return name in self.names

    def load(self, name):
        if self.zip is None:
            return load(self.names[name])
        with self.zip.open(self.names[name]) as f:
            return np.loadtxt(io.TextIOWrapper(f), delimiter=",").ravel()

    def text(self, name):
        if self.zip is None:
            with open(self.names[name]) as f:
                return f.read()
        with self.zip.open(self.names[name]) as f:
            return io.TextIOWrapper(f).read()


def parse_points(text):
    """x,y of every sensor (one sensor per line, or "x,y","x,y",... on one line), as grasshopper.py."""
    items = re.findall(r'"([^"]*)"', text) if '"' in text else text.splitlines()
    points = []
    for item in items:
        parts = [p for p in re.split(r"[,\s]+", item.strip()) if p != ""]
        if len(parts) >= 2:
            points.append((float(parts[0]), float(parts[1])))
    return points


def sensor_order(pre_points, loop_points, tol=0.001):
    """For every pre-run sensor, the index of the same point in the loop results
    (grids compared relative to their lower-left corner, as grasshopper.sensor_order)."""
    px0 = min(x for x, y in pre_points)
    py0 = min(y for x, y in pre_points)
    lx0 = min(x for x, y in loop_points)
    ly0 = min(y for x, y in loop_points)
    key = lambda x, y: (round(x / tol), round(y / tol))
    index = {key(x - lx0, y - ly0): i for i, (x, y) in enumerate(loop_points)}
    return np.array([index[key(x - px0, y - py0)] for x, y in pre_points])


def filter_matrix(n_elements, rows, size, r_min):
    # elements are numbered column by column, `rows` elements per column
    idx = np.arange(n_elements)
    xy = np.c_[(idx // rows) * size, (idx % rows) * size]
    d = np.sqrt(((xy[:, None, :] - xy[None, :, :]) ** 2).sum(-1))
    return np.maximum(0.0, r_min - d)


def check_case(name, precalc, arch, rows, size, r_min, target):
    maps = glob.glob(os.path.join(precalc, "average*_.csv"))
    if not maps:
        print(f"{name}: no pre-run maps (average*_.csv) found in {precalc}, skipped")
        return None
    ar = Archive(arch)
    if not any(n.startswith("design_r") for n in ar.names):
        print(f"{name}: no design_r*_k*.csv found in {arch} or {arch}.zip, skipped")
        return None
    n = len(maps)
    E = np.array([load(os.path.join(precalc, f"average{e}_.csv")) for e in range(n)])
    H = filter_matrix(n, rows, size, r_min)
    Hsum = H.sum(1)
    runs = sorted({int(n.split("_r")[1].split("_")[0]) for n in ar.names if n.startswith("design_r")} - {0})
    # The archive keeps the result files as Grasshopper wrote them. If the loop sensors were saved
    # (sensors_r{r}.csv), main.py put the results in the sensor order of the pre-runs during the run;
    # the same is done here, with the sensor coordinates of the pre-runs (precalc/sensors.csv).
    pre_file = os.path.join(precalc, "sensors.csv")
    pre_points = parse_points(open(pre_file).read()) if os.path.exists(pre_file) else None

    total = exact = rule_ok = 0
    mismatches = []
    for r in runs:
        hat = None
        order = None
        if pre_points is not None and ar.has(f"sensors_r{r}.csv"):
            order = sensor_order(pre_points, parse_points(ar.text(f"sensors_r{r}.csv")))
        k = 1
        while ar.has(f"design_r{r}_k{k + 1}.csv"):
            low = ar.load(f"UDI_low_r{r}_k{k}.csv")
            up = ar.load(f"UDI_up_r{r}_k{k}.csv")
            udi = ar.load(f"UDI_r{r}_k{k}.csv")
            if order is not None:          # results in the sensor order of the pre-runs
                low, up, udi = low[order], up[order], udi[order]
            w = (low - up) / 100.0
            tilde = (H @ (E @ w)) / Hsum
            hat = tilde if hat is None else 0.5 * (tilde + hat)

            x0 = ar.load(f"design_r{r}_k{k}.csv")
            x1 = ar.load(f"design_r{r}_k{k + 1}.csv")
            removed = np.where((x0 == 1) & (x1 == 0))[0]
            restored = np.where((x0 == 0) & (x1 == 1))[0]
            solids = np.where(x0 == 1)[0]
            voids = np.where(x0 == 0)[0]

            pred_removed = set(solids[np.argsort(-hat[solids])][:len(removed)])
            pred_restored = set(voids[np.argsort(hat[voids])][:len(restored)])
            same = pred_removed == set(removed) and pred_restored == set(restored)

            if udi.mean() < target:  # phase 1: exchanges only while solid > void
                m = len(restored)
                rem_desc = np.sort(hat[removed])[::-1]
                exchanged = rem_desc[len(removed) - m:]   # the last m opened solids
                res_asc = np.sort(hat[restored])            # the restored voids
                rule = m == 0 or bool(np.all(exchanged > res_asc))
            else:  # phase 2: sign conditions
                rule = bool(np.all(hat[removed] > 0) and np.all(hat[restored] < 0))

            total += 1
            exact += same
            rule_ok += rule
            if not (same and rule):
                mismatches.append((r, k))
            k += 1

    print(f"{name}: {len(runs)} runs, {total} iterations, "
          f"same elements as the paper's equations: {exact}/{total}, "
          f"update conditions satisfied: {rule_ok}/{total}")
    if mismatches:
        print("   differences at (run, iteration):", mismatches[:20])
    return total, exact, rule_ok


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cases", nargs="*", default=["narrow_east", "narrow_south", "wide_east", "wide_south"])
    ap.add_argument("--rows", type=int, default=20, help="elements per column (default 20)")
    ap.add_argument("--size", type=float, default=0.15, help="element size in m (default 0.15)")
    ap.add_argument("--rmin", type=float, default=0.20, help="filter radius in m (default 0.20)")
    ap.add_argument("--target", type=float, default=80.0, help="mean UDI target in %% (default 80)")
    ap.add_argument("--name", help="label printed for the case (with --precalc/--archive)")
    ap.add_argument("--precalc", help="folder with the average{e}_.csv maps of one case")
    ap.add_argument("--archive", help="folder with the design_r*_k*.csv and UDI_*_r*_k*.csv files of the same case")
    a = ap.parse_args()
    if a.precalc or a.archive:
        if not (a.precalc and a.archive):
            ap.error("give both --precalc and --archive")
        check_case(a.name or a.archive,
                   a.precalc, a.archive, a.rows, a.size, a.rmin, a.target)
        return
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # repository root (parent of src/)
    for c in a.cases:
        candidates = [os.path.join(root, "data", c, "results", "archive"),
                      os.path.join(root, "results", c, "archive")]
        arch = next((p for p in candidates if os.path.isdir(p) or os.path.isfile(p + ".zip")), candidates[0])
        check_case(c, os.path.join(root, "data", c, "precalc"), arch, a.rows, a.size, a.rmin, a.target)


if __name__ == "__main__":
    main()
