"""
T.O.DAY - settings.
Every other file reads its settings from here. Change values only in this file.

To run a case, set ROOM and ORIENTATION below.
To check that the loop with Grasshopper works, set TEST = True first.
"""
import os

# ==================================================================
# CASE  (change these three lines)
# ==================================================================
ROOM = "narrow"         # "narrow" (3 x 6 m, 20 x 20 elements) or "wide" (6 x 3 m, 40 x 20 elements)
ORIENTATION = "east"    # "east" or "south"
TEST = False             # True: short trial (1 run, 3 iterations, no final evaluation)

# ==================================================================
# FOLDERS AND FILES  (set your own paths and names here)
# ==================================================================
BASE_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")   # folder data of the repository
CASE_DIR = os.path.join(BASE_DIR, ROOM + "_" + ORIENTATION)   # e.g. data\wide_east
LOOP_DIR = os.path.join(CASE_DIR, "loop")               # exchange folder with Grasshopper

# pre-runs of this case: mean illuminance map of element e   ({e} = element number)
PRECALC_FILE = os.path.join(CASE_DIR, "precalc", "average{e}_.csv")

# exchange with Grasshopper   ({r} = run number, {k} = iteration number)
DESIGN_FILE = os.path.join(LOOP_DIR, "facade.csv")    # written by Python
RESULTS_FILES = {
    "UDI":     os.path.join(LOOP_DIR, "UDI_.csv"),
    "UDI_low": os.path.join(LOOP_DIR, "UDI_low_.csv"),
    "UDI_up":  os.path.join(LOOP_DIR, "UDI_up_.csv"),
}
RESULTS_ORDER = ["UDI", "UDI_low", "UDI_up"]   # order of the three metrics in the results file
DONE_FILE = ""   # optional flag written LAST by Grasshopper, e.g. os.path.join(LOOP_DIR, "done_r{r}_k{k}.txt")
                 # "" = Python waits until the results file stops changing

# results of this case (a separate folder for the test)
OUT_DIR = os.path.join(CASE_DIR, "results_test" if TEST else "results")
ARCHIVE_DIR = os.path.join(OUT_DIR, "archive")

# Sensor coordinates: x,y of every sensor (export from the Honeybee grid). Both files are REQUIRED.
# SENSOR_FILE      : from the PRE-RUN model, in the order of the values in the pre-run files
#                    of THIS case (each case has its own, in its precalc folder)
# LOOP_SENSOR_FILE : written by Grasshopper in every iteration, next to the UDI files,
#                    in the order of the UDI files of the loop
# In every iteration the loop results are put in the sensor order of the pre-runs by
# matching the coordinates. After the first simulation the alignment is also checked
# with the daylight itself (alignment.py). SENSOR_FILE is also used for the UDI maps.
SENSOR_FILE = os.path.join(CASE_DIR, "precalc", "sensors.csv")
LOOP_SENSOR_FILE = os.path.join(LOOP_DIR, "sensors.csv")
SENSOR_TOLERANCE = 0.001   # m, two points closer than this are the same sensor
ALIGN_MARGIN = 0.10        # alignment check: a mirrored sensor order must not fit better than this

# ==================================================================
# FACADE GRID  (set automatically from ROOM)
# ==================================================================
N_ROWS = 20                                  # elements in height
N_COLS = 20 if ROOM == "narrow" else 40      # elements in width
ELEMENT_SIZE = 0.15                          # m

# ==================================================================
# OPTIMIZATION PARAMETERS  (Table 1, the same for all cases)
# ==================================================================
UDI_TARGET = 80.0      # target mean UDI (%)
ER0 = 0.10             # initial removal rate
ER = 0.01              # evolutionary rate: net share of elements opened per iteration (phase 1)
AR = 0.005             # admission ratio: max share of elements restored per iteration (AR < ER)
R_MIN = 0.20           # filter radius (m) use element's size to "diactivate" it
M = 5                  # number of iterations compared for convergence
TAU = 0.01            # convergence tolerance (1 %)
R = 21                  # number of runs
F_STAR = 0.5           # frequency threshold
EPS_FACTOR = 3.0       # epsilon = EPS_FACTOR * sigma_n / sqrt(S)
LIGHT_SHARE = 0.20     # initial design: an element must give at least this share of the light of the median element
MAX_ITER = 200         # safety limit of iterations in one run
STALL_ITER = 20        # stop a run if the target is not met and mean UDI has not improved for this many iterations
EVALUATE_FINAL = True  # simulate the final design once (files with run 0, iteration 0)

# ==================================================================
# SWITCHES
# ==================================================================
USE_FRAME = False      # True: the perimeter ring of elements always stays solid
USE_HISTORY = True     # True: average sensitivities with the previous iteration (Eq. 11)

# ==================================================================
# WAITING FOR GRASSHOPPER
# ==================================================================
POLL_SECONDS = 5       # how often Python checks for the DONE file
TIMEOUT_MINUTES = 30   # stop if Grasshopper gives no result for this long

# ==================================================================
# TEST MODE: overrides a few values for a short trial
# ==================================================================
#if TEST:
#    R = 1
#    MAX_ITER = 3
#    EVALUATE_FINAL = False
