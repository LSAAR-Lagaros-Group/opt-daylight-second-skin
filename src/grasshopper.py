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
    """Write the current design (1 = solid, 0 = void) for Grasshopper."""
    path = config.DESIGN_FILE.format(r=r, k=k)
    save_grid(x, path)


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
    return udi, udi_low, udi_up
