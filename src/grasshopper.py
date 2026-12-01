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
import shutil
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
    in their name, so the next iteration starts clean.
    The sensor coordinates of the loop (LOOP_SENSOR_FILE) are read in every iteration.
    Grasshopper rewrites this file whenever the sensor grid changes; it is not deleted
    by Python, only copied to the archive.
    The results are returned in the sensor order of the pre-runs (matched by coordinates)."""
    sensor_path = config.LOOP_SENSOR_FILE.format(r=r, k=k)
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

    udi, udi_low, udi_up = [read_values(p) for p in result_paths(r, k)]
    if not (len(udi) == len(udi_low) == len(udi_up)):
        raise ValueError("The three result files have different lengths: %d, %d, %d"
                         % (len(udi), len(udi_low), len(udi_up)))
    if not os.path.exists(sensor_path):
        raise FileNotFoundError("Sensor coordinates of the loop not found: %s\n"
                                "Grasshopper must write the sensor grid of the loop model there."
                                % sensor_path)
    loop_points = read_points(sensor_path)
    order = sensor_order(loop_points)
    print("  result files found: 3 of 3, read after %.0f s (%d sensors each)"
          % (time.time() - start, len(udi)))

    if config.ARCHIVE_DIR != "":
        for metric, p in zip(METRICS, paths):
            target = os.path.join(config.ARCHIVE_DIR, "%s_r%d_k%d.csv" % (metric, r, k))
            make_folder_for(target)
            os.replace(p, target)
        if k == 1:                                   # one copy of the loop sensors per run
            shutil.copy(sensor_path, os.path.join(config.ARCHIVE_DIR, "sensors_r%d.csv" % r))
        if done_path is not None and os.path.exists(done_path):
            os.remove(done_path)

    # put the loop results in the sensor order of the pre-runs
    udi = [udi[i] for i in order]
    udi_low = [udi_low[i] for i in order]
    udi_up = [udi_up[i] for i in order]
    return udi, udi_low, udi_up


# ------------------------------------------------------------------
# Sensor alignment between the pre-runs and the optimization loop
# ------------------------------------------------------------------
PRE_POINTS = None      # x,y of the pre-run sensors, in the order of the pre-run files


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


def load_precalc_points(n_sensors):
    """Read the sensor coordinates of the pre-runs (SENSOR_FILE). Required."""
    global PRE_POINTS
    if not os.path.exists(config.SENSOR_FILE):
        raise FileNotFoundError("Sensor coordinates of the pre-runs not found: %s\n"
                                "Export the sensor grid of the pre-run model of this case "
                                "(same order as the pre-run files)." % config.SENSOR_FILE)
    PRE_POINTS = read_points(config.SENSOR_FILE)
    if len(PRE_POINTS) != n_sensors:
        raise ValueError("SENSOR_FILE has %d points, the pre-run files have %d sensors"
                         % (len(PRE_POINTS), n_sensors))
    print("Sensor coordinates of the pre-runs: %d points (%s)" % (len(PRE_POINTS), config.SENSOR_FILE))


def sensor_order(loop_points):
    """For every pre-run sensor, the index of the same point in the loop results.
    The two grids are compared relative to their lower-left corner (min x, min y),
    so a model that was moved (not rotated) between the pre-runs and the loop still matches.
    Stops with an error if the two grids do not have the same points."""
    tol = config.SENSOR_TOLERANCE
    if len(loop_points) != len(PRE_POINTS):
        raise ValueError("The loop has %d sensors, the pre-runs %d"
                         % (len(loop_points), len(PRE_POINTS)))
    pre_x0 = min(x for x, y in PRE_POINTS)
    pre_y0 = min(y for x, y in PRE_POINTS)
    loop_x0 = min(x for x, y in loop_points)
    loop_y0 = min(y for x, y in loop_points)
    key = lambda x, y: (round(x / tol), round(y / tol))
    loop_index = {}
    for i, (x, y) in enumerate(loop_points):
        loop_index[key(x - loop_x0, y - loop_y0)] = i
    order = []
    for x, y in PRE_POINTS:
        i = loop_index.get(key(x - pre_x0, y - pre_y0))
        if i is None:
            raise ValueError("Sensor (%.3f, %.3f) of the pre-runs is not in the loop model: "
                             "the two models do not have the same sensor grid" % (x, y))
        order.append(i)
    return order
