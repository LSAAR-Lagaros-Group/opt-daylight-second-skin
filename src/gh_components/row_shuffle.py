# T.O.DAY - Monte Carlo test, shuffle within each row
# Inputs (Item Access): seed (int), path (str), out_dir (str)
# Outputs: design, check
import os
import random

N_ROWS = 20


def as_text(x):
    # whatever arrives (None, list, .NET string, quoted path) -> plain text
    if x is None:
        return ""
    if isinstance(x, (list, tuple)):
        x = x[0] if len(x) else ""
    return str(x).strip().strip('"')


p = as_text(path)
d = as_text(out_dir)
print("path    = " + repr(p))
print("out_dir = " + repr(d))

if not p or not os.path.isfile(p):
    design = []
    check = "path not found: " + repr(p)
else:
    f = open(p)
    txt = f.read().replace("\n", ",")
    f.close()
    base = [int(float(x)) for x in txt.split(",") if x.strip()]

    n_cols = len(base) // N_ROWS
    rng = random.Random(int(seed))

    design = list(base)
    mixed = 0
    for r in range(N_ROWS):
        idx = [c * N_ROWS + r for c in range(n_cols)]
        vals = [base[i] for i in idx]
        if 0 < vals.count(0) < n_cols:
            mixed += 1
        rng.shuffle(vals)
        for i, v in zip(idx, vals):
            design[i] = v

    ok = True
    for r in range(N_ROWS):
        a = sum(1 - base[c * N_ROWS + r] for c in range(n_cols))
        b = sum(1 - design[c * N_ROWS + r] for c in range(n_cols))
        if a != b:
            ok = False

    check = "seed %d | stoixeia %d | kena %d (O: %d) | mikta seires %d | ana seira %s" % (
        int(seed), len(design), design.count(0), base.count(0), mixed, "OK" if ok else "LATHOS")

    if d:
        if not os.path.isdir(d):
            os.makedirs(d)
        lines = [",".join(str(design[c * N_ROWS + r]) for r in range(N_ROWS)) for c in range(n_cols)]
        g = open(os.path.join(d, "design_s%d.csv" % int(seed)), "w")
        g.write("\n".join(lines))
        g.close()
