"""
T.O.DAY - reading and writing files, and communication with Grasshopper.

One iteration:
    1. Python writes the current design            -> DESIGN_FILE
    2. Grasshopper runs Radiance and writes ONE file with UDI, UDI_low and UDI_up
                                                    -> RESULTS_FILE
    3. (optional) Grasshopper writes LAST a flag    -> DONE_FILE
    4. Python waits, then reads the three metrics from the results file.
"""
import os
import time
import config


def read_values(path):
    """Read a CSV file and return all its numbers as one list."""
    values = []
    with open(path) as f:
        for line in f:
            for item in line.strip().split(","):
                if item != "":
                    values.append(float(item))
    return values


def make_folder_for(path):
    """Create the folder of a file if it does not exist."""
    folder = os.path.dirname(path)
    if folder != "" and not os.path.exists(folder):
        os.makedirs(folder)


def save_grid(values, path, number_format="{}"):
    """Save one value per element as a grid.
    Each line of the file is one column of the facade, from bottom to top
    (same layout as the old code)."""
    make_folder_for(path)
    with open(path, "w") as f:
        for col in range(config.N_COLS):
            line = []
            for row in range(config.N_ROWS):
                e = col * config.N_ROWS + row
                line.append(number_format.format(values[e]))
            f.write(",".join(line) + "\n")


def write_design(x, r, k):
    """Write the current design (1 = solid, 0 = void) for Grasshopper,
    in the same format as the CSV files that Grasshopper exports (e.g. the averages):
    one line, values separated by commas, value e = element e, Windows line ending."""
    path = config.DESIGN_FILE.format(r=r, k=k)
    make_folder_for(path)
    with open(path, "w", newline="") as f:
        f.write(",".join(str(int(value)) for value in x) + "\r\n")


def split_results(path):
    """Read the single results file of one simulation and return its three lists,
    in the order given by RESULTS_ORDER. Accepted layouts:
    - three lines, one metric per line (S values each)
    - S lines with three values each (one metric per column)
    - one list with the three metrics one after the other (3*S values)
    Returns None if the file is not complete yet."""
    rows = []
    with open(path) as f:
        for line in f:
            values = [float(v) for v in line.strip().split(",") if v.strip() != ""]
            if values:
                rows.append(values)
    if not rows:
        return None

    if len(rows) == 3 and len(rows[0]) == len(rows[1]) == len(rows[2]) > 3:
        parts = rows                                           # one metric per line
    elif all(len(row) == 3 for row in rows):
        parts = [[row[i] for row in rows] for i in range(3)]   # one metric per column
    else:
        flat = [v for row in rows for v in row]                # three metrics in a row
        if len(flat) % 3 != 0:
            return None
        n = len(flat) // 3
        parts = [flat[0:n], flat[n:2 * n], flat[2 * n:3 * n]]

    by_name = dict(zip(config.RESULTS_ORDER, parts))
    return by_name["UDI"], by_name["UDI_low"], by_name["UDI_up"]


def wait_for_results(r, k):
    """Wait for the results file of Grasshopper and read UDI, UDI_low and UDI_up.
    If DONE_FILE is given, Python waits for it; otherwise it waits until the results
    file exists and stops changing in size (Grasshopper has finished writing)."""
    path = config.RESULTS_FILE.format(r=r, k=k)
    done_path = config.DONE_FILE.format(r=r, k=k) if config.DONE_FILE != "" else None
    start = time.time()
    last_size = -1
    while True:
        if (time.time() - start) / 60 > config.TIMEOUT_MINUTES:
            raise TimeoutError("No results from Grasshopper for run %d, iteration %d" % (r, k))
        if done_path is not None:
            if os.path.exists(done_path):
                break
        elif os.path.exists(path):
            size = os.path.getsize(path)
            if size > 0 and size == last_size:
                break
            last_size = size
        time.sleep(config.POLL_SECONDS)

    results = split_results(path)
    if results is None:
        raise ValueError("Results file is incomplete or has an unexpected layout: %s" % path)
    udi, udi_low, udi_up = results

    # put the loop results in the sensor order of the pre-runs (see check_sensor_alignment)
    if SENSOR_ORDER is not None:
        udi = [udi[i] for i in SENSOR_ORDER]
        udi_low = [udi_low[i] for i in SENSOR_ORDER]
        udi_up = [udi_up[i] for i in SENSOR_ORDER]
    return udi, udi_low, udi_up


# ------------------------------------------------------------------
# Sensor alignment between the pre-runs and the optimization loop
# ------------------------------------------------------------------
SENSOR_ORDER = None    # set by check_sensor_alignment if the two orders differ


def read_points(path):
    """x,y of every sensor, one line per sensor (a z column, if present, is ignored)."""
    points = []
    with open(path) as f:
        for line in f:
            parts = [p for p in line.strip().split(",") if p != ""]
            if len(parts) >= 2:
                points.append((float(parts[0]), float(parts[1])))
    return points


def check_sensor_alignment(n_sensors):
    """Compares the sensor coordinates of the pre-run model (SENSOR_FILE) with
    those of the optimization model (LOOP_SENSOR_FILE).
    - same points, same order       -> OK
    - same points, different order  -> the loop results are reordered automatically
    - different points              -> stop with an error
    Skipped if one of the two files is not given."""
    global SENSOR_ORDER
    if not os.path.exists(config.SENSOR_FILE) or not os.path.exists(config.LOOP_SENSOR_FILE):
        print("Sensor alignment NOT checked (SENSOR_FILE or LOOP_SENSOR_FILE not found)")
        return

    pre = read_points(config.SENSOR_FILE)
    loop = read_points(config.LOOP_SENSOR_FILE)
    tol = config.SENSOR_TOLERANCE

    if len(pre) != n_sensors or len(loop) != n_sensors:
        raise ValueError("Sensor files have %d and %d points, the pre-runs have %d sensors"
                         % (len(pre), len(loop), n_sensors))

    same_order = True
    for (x1, y1), (x2, y2) in zip(pre, loop):
        if abs(x1 - x2) > tol or abs(y1 - y2) > tol:
            same_order = False
            break
    if same_order:
        print("Sensor alignment OK: same sensors, same order")
        return

    # different order: find, for every pre-run sensor, the same point in the loop file
    key = lambda x, y: (round(x / tol), round(y / tol))
    loop_index = {}
    for i, (x, y) in enumerate(loop):
        loop_index[key(x, y)] = i
    order = []
    for x, y in pre:
        i = loop_index.get(key(x, y))
        if i is None:
            raise ValueError("Sensor (%.3f, %.3f) of the pre-runs is not in the loop model: "
                             "the two models do not have the same sensor grid" % (x, y))
        order.append(i)
    SENSOR_ORDER = order
    print("Sensor order differs between pre-runs and loop: loop results will be reordered")
