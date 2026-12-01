"""
T.O.DAY - check of the sensor alignment with the daylight itself.

The coordinates (grasshopper.py) put the loop results in the sensor order of the pre-runs.
This is right only if SENSOR_FILE really describes the order of the values in the pre-run
files. Here this is checked with the first Radiance simulation of a run:

    predicted light of the design  = sum of the pre-run maps of its void elements
    measured lack of light         = UDI_low  (per sensor, from the simulation)

If the order is right, the two go opposite ways (score = minus their correlation > 0).
The same comparison is made with the pre-run maps mirrored across the room
(in x, in y, in both). If a mirror fits clearly better, the pre-run maps were written
in that mirrored order:
    - one mirror clearly best    -> the maps are reordered and the run continues
    - no clear answer            -> the program stops with an error
The first simulation is still valid after a reordering, because the initial design
(coefficient of variation) does not depend on the sensor order.
The result is written to alignment.txt in the results folder.
"""
import os
import config
import grasshopper


def correlation(a, b):
    """Pearson correlation of two lists."""
    n = len(a)
    ma = sum(a) / n
    mb = sum(b) / n
    sab = sum((x - ma) * (y - mb) for x, y in zip(a, b))
    saa = sum((x - ma) ** 2 for x in a)
    sbb = sum((y - mb) ** 2 for y in b)
    if saa == 0 or sbb == 0:
        return 0.0
    return sab / (saa * sbb) ** 0.5


def mirror_orders(points):
    """Sensor orders of the grid mirrored in x, in y and in both:
    mirror[i] = index of the point that is the mirror image of point i.
    A mirror is left out if the grid is not symmetric for it."""
    tol = config.SENSOR_TOLERANCE
    xs = [x for x, y in points]
    ys = [y for x, y in points]
    cx = (min(xs) + max(xs)) / 2
    cy = (min(ys) + max(ys)) / 2
    key = lambda x, y: (round(x / tol), round(y / tol))
    index = {}
    for i, (x, y) in enumerate(points):
        index[key(x, y)] = i
    transforms = {"mirror x": lambda x, y: (2 * cx - x, y),
                  "mirror y": lambda x, y: (x, 2 * cy - y),
                  "mirror x and y": lambda x, y: (2 * cx - x, 2 * cy - y)}
    orders = {}
    for name, t in transforms.items():
        order = []
        for x, y in points:
            j = index.get(key(*t(x, y)))
            if j is None:
                break
            order.append(j)
        if len(order) == len(points):
            orders[name] = order
    return orders


def check_alignment(E, x, udi_low, r):
    """Check after the first simulation of run r. E is reordered in place if needed."""
    n_sensors = len(udi_low)
    predicted = [0.0] * n_sensors
    for e in range(len(E)):
        if x[e] == 0:
            for s in range(n_sensors):
                predicted[s] = predicted[s] + E[e][s]
    scores = {"as matched by coordinates": -correlation(predicted, udi_low)}
    mirrors = mirror_orders(grasshopper.PRE_POINTS)
    for name, order in mirrors.items():
        scores[name] = -correlation([predicted[j] for j in order], udi_low)

    identity = scores["as matched by coordinates"]
    ranked = sorted(scores.items(), key=lambda item: item[1], reverse=True)
    best_name, best = ranked[0]
    second = ranked[1][1] if len(ranked) > 1 else -1.0

    lines = ["Alignment check, run %d (first simulation)" % r]
    for name, value in ranked:
        lines.append("  %-26s %+.2f" % (name, value))

    if best_name == "as matched by coordinates" or best < identity + config.ALIGN_MARGIN:
        if identity <= 0:
            result = "FAILED: the predicted light does not follow the simulation in any order"
        else:
            result = "OK: the pre-run maps and the loop have the same sensor order"
    elif best >= second + config.ALIGN_MARGIN:
        # one mirror is clearly best: reorder the pre-run maps (in place) and continue
        order = mirrors[best_name]
        for e in range(len(E)):
            E[e][:] = [E[e][j] for j in order]
        result = "REORDERED: the pre-run maps were written in the order '%s'; corrected" % best_name
    else:
        result = ("FAILED: the pre-run maps are mirrored (%s fits better than the coordinates), "
                  "but the direction is not clear (%s %+.2f, %s %+.2f). "
                  "Check SENSOR_FILE of this case." % (best_name, best_name, best,
                                                       ranked[1][0], second))
    lines.append(result)
    text = "\n".join(lines)
    print(text)
    with open(os.path.join(config.OUT_DIR, "alignment.txt"), "a") as f:
        f.write(text + "\n\n")
    if result.startswith("FAILED"):
        raise RuntimeError(result)
