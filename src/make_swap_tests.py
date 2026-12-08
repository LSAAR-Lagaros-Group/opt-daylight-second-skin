"""
make_swap_tests.py - writes the designs of the check of the sensitivity ranking (swap test).

For one run of one case and two iterations (one of phase 1, one of phase 2), it recomputes the
sensitivities exactly as validate_runs.py (same files, same equations, same sensor order) and
checks that they reproduce the update of the algorithm (design k -> design k+1). Then it writes
three alternatives that open and restore the SAME number of elements:
  reversed : opens the solids with the LOWEST sensitivity and restores the voids with the HIGHEST
  random1  : random solids and voids (fixed seed, so the same files every time)
  random2  : random solids and voids (another fixed seed)

Reads   data/<case>/precalc/average{e}_.csv, data/<case>/precalc/sensors.csv
        data/<case>/results/archive/design_r{r}_k{k}.csv, UDI_*_r{r}_k{k}.csv, sensors_r{r}.csv
Writes  data/swap_test/<case>/test_01.csv ... test_06.csv   (one line, value e = element e, 1 = solid)
        data/swap_test/manifest.csv                         (the lines of this case are replaced)

Then: simulate test_01 ... test_06 in Grasshopper with the settings of the optimization, save the
results as data/swap_test/<case>/UDI_t1.csv, UDI_low_t1.csv, UDI_up_t1.csv ... (t1 = test_01),
and run  python src/swap_test.py

Usage, from the root of the repository:
    python src/make_swap_tests.py narrow_south 10 26          (run 1, iterations 10 and 26)
    python src/make_swap_tests.py narrow_south 10 26 --run 2
Needs numpy.
"""
import argparse
import csv
import os

import numpy as np

from validate_runs import Archive, filter_matrix, load, parse_points, sensor_order

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # root of the repository
SEEDS = {"random1": 1, "random2": 2}


def sensitivities(case, run, last_k, rows, size, r_min):
    """alpha^ of every iteration k = 1 .. last_k of one run (filtered and averaged with the
    previous iteration), as in validate_runs.py. Returns {k: alpha^}, the archive and the folder."""
    precalc = os.path.join(ROOT, "data", case, "precalc")
    arch_dir = os.path.join(ROOT, "data", case, "results", "archive")
    ar = Archive(arch_dir)
    n = len([f for f in os.listdir(precalc) if f.startswith("average") and f.endswith("_.csv")])
    E = np.array([load(os.path.join(precalc, "average%d_.csv" % e)) for e in range(n)])
    H = filter_matrix(n, rows, size, r_min)
    Hsum = H.sum(1)

    order = None                                     # results in the sensor order of the pre-runs
    pre_file = os.path.join(precalc, "sensors.csv")
    if os.path.exists(pre_file) and ar.has("sensors_r%d.csv" % run):
        order = sensor_order(parse_points(open(pre_file).read()), parse_points(ar.text("sensors_r%d.csv" % run)))

    hats = {}
    hat = None
    for k in range(1, last_k + 1):
        low = ar.load("UDI_low_r%d_k%d.csv" % (run, k))
        up = ar.load("UDI_up_r%d_k%d.csv" % (run, k))
        if order is not None:
            low, up = low[order], up[order]
        w = (low - up) / 100.0
        tilde = (H @ (E @ w)) / Hsum
        hat = tilde if hat is None else 0.5 * (tilde + hat)
        hats[k] = hat
    return hats, ar


def write_design(path, x):
    with open(path, "w") as f:
        f.write(",".join(str(int(v)) for v in x))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("case")
    ap.add_argument("k_phase1", type=int, help="iteration of phase 1")
    ap.add_argument("k_phase2", type=int, help="iteration of phase 2")
    ap.add_argument("--run", type=int, default=1)
    ap.add_argument("--rows", type=int, default=20)
    ap.add_argument("--size", type=float, default=0.15)
    ap.add_argument("--rmin", type=float, default=0.20)
    ap.add_argument("--target", type=float, default=80.0)
    a = ap.parse_args()

    hats, ar = sensitivities(a.case, a.run, max(a.k_phase1, a.k_phase2), a.rows, a.size, a.rmin)
    out_dir = os.path.join(ROOT, "data", "swap_test", a.case)
    if not os.path.isdir(out_dir):
        os.makedirs(out_dir)

    new_rows = []
    number = 1
    for k in (a.k_phase1, a.k_phase2):
        udi = ar.load("UDI_r%d_k%d.csv" % (a.run, k))
        phase = "phase1" if udi.mean() < a.target else "phase2"
        x0 = ar.load("design_r%d_k%d.csv" % (a.run, k))
        x1 = ar.load("design_r%d_k%d.csv" % (a.run, k + 1))
        hat = hats[k]
        removed = np.where((x0 == 1) & (x1 == 0))[0]
        restored = np.where((x0 == 0) & (x1 == 1))[0]
        solids = np.where(x0 == 1)[0]
        voids = np.where(x0 == 0)[0]

        # check: the sensitivities give the update of the algorithm
        pred_removed = set(solids[np.argsort(-hat[solids])][:len(removed)])
        pred_restored = set(voids[np.argsort(hat[voids])][:len(restored)])
        matches = pred_removed == set(removed) and pred_restored == set(restored)
        print("%s, run %d, iteration %d (%s, mean UDI %.2f): %d opened, %d restored, "
              "reconstruction matches the algorithm: %s"
              % (a.case, a.run, k, phase, udi.mean(), len(removed), len(restored), matches))

        variants = {}
        x = x0.copy()                                # reversed: the opposite of the algorithm
        x[solids[np.argsort(hat[solids])][:len(removed)]] = 0
        x[voids[np.argsort(-hat[voids])][:len(restored)]] = 1
        variants["reversed"] = x
        for name, seed in SEEDS.items():             # random, with a fixed seed
            rng = np.random.default_rng(seed * 1000 + k)
            x = x0.copy()
            x[rng.choice(solids, len(removed), replace=False)] = 0
            x[rng.choice(voids, len(restored), replace=False)] = 1
            variants[name] = x

        for name in ("reversed", "random1", "random2"):
            file_name = "test_%02d.csv" % number
            write_design(os.path.join(out_dir, file_name), variants[name])
            new_rows.append({"case": a.case, "file": file_name, "phase": phase, "run": str(a.run),
                             "iteration": str(k), "variant": name, "removed": str(len(removed)),
                             "added": str(len(restored)), "reconstruction_matches_algorithm": str(matches)})
            print("   %s: %s" % (file_name, name))
            number = number + 1

    # manifest: keep the other cases, replace the lines of this case
    manifest = os.path.join(ROOT, "data", "swap_test", "manifest.csv")
    fields = ["case", "file", "phase", "run", "iteration", "variant", "removed", "added",
              "reconstruction_matches_algorithm"]
    rows = []
    if os.path.exists(manifest):
        rows = [r for r in csv.DictReader(open(manifest)) if r["case"] != a.case]
    rows = rows + new_rows
    rows.sort(key=lambda r: (r["case"], r["file"]))
    with open(manifest, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    print("written: data/swap_test/%s/test_01.csv ... test_%02d.csv and data/swap_test/manifest.csv"
          % (a.case, number - 1))
    print("next: simulate them in Grasshopper, save UDI_tN.csv, UDI_low_tN.csv, UDI_up_tN.csv in "
          "data/swap_test/%s/ and run python src/swap_test.py" % a.case)


if __name__ == "__main__":
    main()
