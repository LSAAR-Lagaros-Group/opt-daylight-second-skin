"""
T.O.DAY - settings.
Every other file reads its settings from here. Change values only in this file.
"""

# ------------------------------------------------------------------
# Facade grid
# ------------------------------------------------------------------
N_ROWS = 20            # elements in height
N_COLS = 20            # elements in width (20 narrow facade, 40 wide facade)
ELEMENT_SIZE = 0.15    # m

# ------------------------------------------------------------------
# Files
# {e} = element number, {r} = run number, {k} = iteration number
# ------------------------------------------------------------------
PRECALC_FILE = "precalc/lux_{e}_.csv"        # mean illuminance map of element e (pre-runs)

DESIGN_FILE = "loop/design_r{r}_k{k}.csv"    # written by Python, read by Grasshopper
UDI_FILE = "loop/UDI_r{r}_k{k}.csv"          # written by Grasshopper
UDI_LOW_FILE = "loop/UDIlow_r{r}_k{k}.csv"   # written by Grasshopper
UDI_UP_FILE = "loop/UDIup_r{r}_k{k}.csv"     # written by Grasshopper
DONE_FILE = "loop/done_r{r}_k{k}.txt"        # written LAST by Grasshopper

OUT_DIR = "results"

# Sensor coordinates: x,y of every sensor, one line per sensor (export from the Honeybee grid).
# SENSOR_FILE      : from the PRE-RUN model, in the order of the pre-run files
# LOOP_SENSOR_FILE : from the OPTIMIZATION model, in the order of the UDI files of the loop
# With both files, main.py checks that the sensors match (and reorders the loop results
# if only the order differs). SENSOR_FILE is also used to draw UDI maps in report.py.
# Leave "" to skip.
SENSOR_FILE = ""
LOOP_SENSOR_FILE = ""
SENSOR_TOLERANCE = 0.001   # m, two points closer than this are the same sensor

EVALUATE_FINAL = True  # simulate the final design once (files with run 0, iteration 0)

# ------------------------------------------------------------------
# Optimization parameters (Table 1)
# ------------------------------------------------------------------
UDI_TARGET = 80.0      # target mean UDI (%)
ER0 = 0.10             # initial removal rate
ER = 0.01              # evolutionary rate: net share of elements opened per iteration (phase 1)
AR = 0.005             # admission ratio: max share of elements restored per iteration (AR < ER)
R_MIN = 0.30           # filter radius (m)
M = 5                  # number of iterations compared for convergence
TAU = 0.001            # convergence tolerance (0.1 %)
R = 30                 # number of runs
F_STAR = 0.5           # frequency threshold
EPS_FACTOR = 3.0       # epsilon = EPS_FACTOR * sigma_n / sqrt(S)
MAX_ITER = 200         # safety limit of iterations in one run
STALL_ITER = 20        # stop a run if the target is not met and mean UDI has not improved for this many iterations

# ------------------------------------------------------------------
# Switches
# ------------------------------------------------------------------
USE_FRAME = False      # True: the perimeter ring of elements always stays solid
USE_HISTORY = True     # True: average sensitivities with the previous iteration (Eq. 11)

# ------------------------------------------------------------------
# Waiting for Grasshopper
# ------------------------------------------------------------------
POLL_SECONDS = 5       # how often Python checks for the DONE file
TIMEOUT_MINUTES = 30   # stop if Grasshopper gives no result for this long
