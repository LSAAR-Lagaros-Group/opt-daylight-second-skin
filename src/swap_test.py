"""
swap_test.py - check of the sensitivity ranking with groups of elements.

For one iteration of phase 1 and one of phase 2 (run 1 of each case), the update chosen by
the sensitivities (already simulated: iteration k+1 of the run) is compared with three
alternatives that change the same number of elements:
  reversed : the solids with the LOWEST and the voids with the HIGHEST sensitivity
  random1/2: random solids and voids
The alternatives were simulated once in Grasshopper with the settings of the optimization.

Files:
  data/swap_test/manifest.csv                   case, test file, phase, run, iteration k, variant
  data/swap_test/<case>/test_XX.csv             design of each alternative (1 = solid, 0 = void)
  data/swap_test/<case>/UDI_tN.csv (+ _low, _up) results of test N
  data/<case>/results/archive/UDI_r{run}_k{k}.csv  design before the update (k) and the chosen update (k+1)

Usage, from the root of the repository:  python src/swap_test.py   (needs numpy)
"""
import csv
import os

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load(path):
    return np.loadtxt(path, delimiter=",").ravel()


def main():
    tests = os.path.join(ROOT, "data", "swap_test")
    rows = list(csv.DictReader(open(os.path.join(tests, "manifest.csv"))))
    current = None
    for m in rows:
        case, k, variant = m["case"], int(m["iteration"]), m["variant"]
        run = int(m.get("run", 1))
        n = int(m["file"][5:7])
        arch = os.path.join(ROOT, "data", case, "results", "archive")
        before = load(os.path.join(arch, "UDI_r%d_k%d.csv" % (run, k)))
        if (case, k) != current:
            current = (case, k)
            chosen = load(os.path.join(arch, "UDI_r%d_k%d.csv" % (run, k + 1)))
            print("\n%s, %s, iteration %d (mean UDI %.2f, sigma UDI %.2f), %s opened, %s restored"
                  % (case, m["phase"], k, before.mean(), before.std(), m["removed"], m["added"]))
            print("   %-12s change of mean UDI %+6.2f   change of sigma UDI %+6.2f"
                  % ("sensitivity", chosen.mean() - before.mean(), chosen.std() - before.std()))
        udi = load(os.path.join(tests, case, "UDI_t%d.csv" % n))
        print("   %-12s change of mean UDI %+6.2f   change of sigma UDI %+6.2f"
              % (variant, udi.mean() - before.mean(), udi.std() - before.std()))


if __name__ == "__main__":
    main()
