"""
T.O.DAY - reading and writing files, and communication with Grasshopper.

One iteration:
    1. Python writes the current design            -> DESIGN_FILE
    2. Grasshopper runs Radiance and writes         -> UDI_FILE, UDI_LOW_FILE, UDI_UP_FILE
    3. Grasshopper writes LAST a small flag file    -> DONE_FILE
    4. Python waits for DONE_FILE, then reads the three result files.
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


def wait_for_results(r, k):
    """Wait until Grasshopper writes the DONE file, then read the three results."""
    done_path = config.DONE_FILE.format(r=r, k=k)
    start = time.time()
    while not os.path.exists(done_path):
        minutes = (time.time() - start) / 60
        if minutes > config.TIMEOUT_MINUTES:
            raise TimeoutError("No results from Grasshopper for run %d, iteration %d" % (r, k))
        time.sleep(config.POLL_SECONDS)

    udi = read_values(config.UDI_FILE.format(r=r, k=k))
    udi_low = read_values(config.UDI_LOW_FILE.format(r=r, k=k))
    udi_up = read_values(config.UDI_UP_FILE.format(r=r, k=k))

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
