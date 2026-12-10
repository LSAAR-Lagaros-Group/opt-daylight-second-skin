"""
T.O.DAY - fixed louvres as a reference solution (Appendix B of the paper).

For every case it reads the 9 louvre variations simulated in Grasshopper (Colibri),
computes the openness of each variation (Eq. S1) and the same daylight metrics as for the
second skin, and chooses one variation per case with the same rule as the optimization:
the minimum sigma UDI among the variations with mean UDI >= 80 %.

Reads   data/<case>/louvre/UDIdistance{i}_slope{j}_.csv        (and UDI_low..., UDI_up...)
          i = 0, 1, 2 -> blade spacing 8, 12, 24 cm  (d/s = 1.5, 1.0, 0.5)
          j = 0, 1, 2 -> blade slope 0, 30, 45 degrees
Writes  results/louvres.csv    one line per variation, the chosen one marked with 1
                               (Tables B.5 and B.6 of the paper)

Run from the root of the repository:
    python src/louvres_table.py
Standard library only.
"""
import os
import math

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # root of the repository
CASES = ["wide_east", "wide_south", "narrow_east", "narrow_south"]     # order of the paper

SPACINGS = [8.0, 12.0, 24.0]     # cm, index i of "distance{i}" in the file names
SLOPES = [0.0, 30.0, 45.0]       # degrees, index j of "slope{j}" in the file names
DEPTH = 12.0                     # cm, blade depth d (same as the depth of the second skin)
THICKNESS = 2.0                  # cm, blade thickness t
UDI_TARGET = 80.0                # %, the same target as the optimization


def read_values(path):
    """All numbers of a Grasshopper result file, in order (one line or many)."""
    values = []
    with open(path) as f:
        for line in f:
            for item in line.strip().split(","):
                item = item.strip().strip('"')
                if item != "":
                    values.append(float(item))
    return values


def metrics(udi, low, up):
    """Mean and standard deviation of UDI over the sensors, mean UDI below 100 lx and above
    2000 lx, sensors below the target and the lowest sensor."""
    n = len(udi)
    mean = sum(udi) / n
    sigma = (sum((v - mean) ** 2 for v in udi) / n) ** 0.5
    return {"mean": mean, "sigma": sigma,
            "low": sum(low) / n, "up": sum(up) / n,
            "below": sum(1 for v in udi if v < UDI_TARGET), "min": min(udi)}


def openness(spacing, slope):
    """Eq. S1: share of the facade seen open perpendicular to the glazing (%)."""
    a = math.radians(slope)
    blocked = DEPTH * math.sin(a) + THICKNESS * math.cos(a)
    return max(0.0, 100.0 * (1.0 - blocked / spacing))


def blade_type(case):
    """Vertical blades on the east facades, horizontal on the south facades (Supplementary Material, S1.1)."""
    return "vertical" if case.endswith("east") else "horizontal"


def louvre_files(case, i, j):
    """Paths of UDI, UDI low and UDI up of variation (i, j)."""
    folder = os.path.join(ROOT, "data", case, "louvre")
    return [os.path.join(folder, "%sdistance%d_slope%d_.csv" % (m, i, j))
            for m in ("UDI", "UDI_low", "UDI_up")]


def case_variations(case):
    """All 9 variations of one case, in the order of the paper's table
    (d/s = 0.5, 1.0, 1.5 and slope 0, 30, 45 degrees), with the chosen one marked."""
    rows = []
    for i in (2, 1, 0):                       # spacing 24, 12, 8 cm = d/s 0.5, 1.0, 1.5
        for j in (0, 1, 2):
            udi, low, up = [read_values(p) for p in louvre_files(case, i, j)]
            row = metrics(udi, low, up)
            row.update({"case": case, "i": i, "j": j, "spacing": SPACINGS[i],
                        "d_s": DEPTH / SPACINGS[i], "slope": SLOPES[j],
                        "openness": openness(SPACINGS[i], SLOPES[j]), "chosen": 0})
            rows.append(row)
    feasible = [r for r in rows if r["mean"] >= UDI_TARGET]
    if feasible:
        best = min(feasible, key=lambda r: r["sigma"])
        best["chosen"] = 1
    return rows


def chosen_louvre(case):
    """The variation chosen for one case: (i, j, spacing in cm, slope in degrees, blade type).
    Used by comparison_maps.py."""
    for r in case_variations(case):
        if r["chosen"]:
            return r["i"], r["j"], r["spacing"], r["slope"], blade_type(case)
    return None


def main():
    lines = ["case,blades,d_s,slope,spacing_cm,openness,mean_UDI,sigma_UDI,below_100lx,"
             "above_2000lx,sensors_below_target,lowest_sensor_UDI,file,chosen"]
    for case in CASES:
        if not os.path.isdir(os.path.join(ROOT, "data", case, "louvre")):
            print("%s: no louvre folder, skipped" % case)
            continue
        print("\n%s (%s blades)" % (case, blade_type(case)))
        print("  d/s  slope  open  meanUDI  sigma  <100lx  >2000lx  <80  lowest")
        for r in case_variations(case):
            print("  %.1f  %4.0f  %5.1f  %6.1f  %5.1f  %5.1f  %6.1f  %4d  %5.1f%s"
                  % (r["d_s"], r["slope"], r["openness"], r["mean"], r["sigma"], r["low"],
                     r["up"], r["below"], r["min"], "   <- chosen" if r["chosen"] else ""))
            lines.append("%s,%s,%.1f,%.0f,%.0f,%.1f,%.2f,%.3f,%.2f,%.2f,%d,%.2f,distance%d_slope%d,%d"
                         % (case, blade_type(case), r["d_s"], r["slope"], r["spacing"], r["openness"],
                            r["mean"], r["sigma"], r["low"], r["up"], r["below"], r["min"],
                            r["i"], r["j"], r["chosen"]))
    out = os.path.join(ROOT, "results", "louvres.csv")
    with open(out, "w") as f:
        f.write("\n".join(lines) + "\n")
    print("\nwritten: %s" % out)


if __name__ == "__main__":
    main()
