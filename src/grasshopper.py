"""
T.O.DAY - reading and writing files, and communication with Grasshopper.

One iteration:
    1. Python writes the current design            -> DESIGN_FILE
    2. Grasshopper runs Radiance and writes         -> RESULTS_FILES (UDI_, UDI_low_, UDI_up_)
    3. (optional) Grasshopper writes LAST a flag    -> DONE_FILE
    4. Python waits, reads the three files and moves them to ARCHIVE_DIR.
"""
import os
import re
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


METRICS = ["UDI", "UDI_low", "UDI_up"]


def result_paths(r, k):
    return [config.RESULTS_FILES[m].format(r=r, k=k) for m in METRICS]


def write_design(x, r, k):
    """Write the current design (1 = solid, 0 = void) for Grasshopper,
    in the same format as the CSV files that Grasshopper exports (e.g. the averages):
    one line, values separated by commas, value e = element e, Windows line ending.
    Old result files are removed first, so that Python never reads a previous result."""
    for path in result_paths(r, k):
        if os.path.exists(path):
            os.remove(path)
    text = ",".join(str(int(value)) for value in x) + "\r\n"
    path = config.DESIGN_FILE.format(r=r, k=k)
    make_folder_for(path)
    with open(path, "w", newline="") as f:
        f.write(text)
    # keep a copy with the run and iteration in the name (the design file may have a fixed name)
    if config.ARCHIVE_DIR != "":
        copy = os.path.join(config.ARCHIVE_DIR, "design_r%d_k%d.csv" % (r, k))
        make_folder_for(copy)
        with open(copy, "w", newline="") as f:
            f.write(text)


def wait_for_results(r, k):
    """Wait for the three result files of Grasshopper (UDI, UDI_low, UDI_up) and read them.
    If DONE_FILE is given, Python waits for it; otherwise it waits until all three files
    exist and stop changing in size (Grasshopper has finished writing).
    After reading, the files are moved to the archive folder with the run and iteration
    in their name, so the next iteration starts clean."""
    paths = result_paths(r, k)
    done_path = config.DONE_FILE.format(r=r, k=k) if config.DONE_FILE != "" else None
    if r == 1 and k == 1:
        print("  design written to: %s" % config.DESIGN_FILE.format(r=r, k=k))
        print("  waiting for Grasshopper to write:")
        for p in paths:
            print("     %s" % p)
    start = time.time()
    last_sizes = None
    last_report = 0
    while True:
        waited = (time.time() - start) / 60
        if waited > config.TIMEOUT_MINUTES:
            missing = [p for p in paths if not os.path.exists(p)]
            raise TimeoutError("No results from Grasshopper for run %d, iteration %d. "
                               "Files not found: %s" % (r, k, ", ".join(missing)))
        if int(waited) > last_report:
            last_report = int(waited)
            found = sum(1 for p in paths if os.path.exists(p))
            print("  ... waiting %d min (result files found: %d of 3)" % (last_report, found))
        if done_path is not None:
            if os.path.exists(done_path):
                break
        elif all(os.path.exists(p) for p in paths):
            sizes = [os.path.getsize(p) for p in paths]
            if min(sizes) > 0 and sizes == last_sizes:
                break
            last_sizes = sizes
        time.sleep(config.POLL_SECONDS)

    udi, udi_low, udi_up = [read_values(p) for p in paths]
    if not (len(udi) == len(udi_low) == len(udi_up)):
        raise ValueError("The three result files have different lengths: %d, %d, %d"
                         % (len(udi), len(udi_low), len(udi_up)))
    print("  result files found: 3 of 3, read after %.0f s (%d sensors each)"
          % (time.time() - start, len(udi)))

    if config.ARCHIVE_DIR != "":
        for metric, p in zip(METRICS, paths):
            target = os.path.join(config.ARCHIVE_DIR, "%s_r%d_k%d.csv" % (metric, r, k))
            make_folder_for(target)
            os.replace(p, target)
        if done_path is not None and os.path.exists(done_path):
            os.remove(done_path)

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
    """x,y of every sensor, in the order of the file (a z column, if present, is ignored).
    Accepted layouts:
      - one sensor per line:  x,y   or  x,y,z   or  x y z ...  (Honeybee .pts file)
      - all sensors on one line, each in quotes:  "x,y","x,y",...  (Grasshopper export)"""
    with open(path) as f:
        text = f.read()
    if '"' in text:
        items = re.findall(r'"([^"]*)"', text)      # one quoted item per sensor
    else:
        items = text.splitlines()                   # one line per sensor
    points = []
    for item in items:
        parts = [p for p in re.split(r"[,\s]+", item.strip()) if p != ""]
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
