"""
All the settings of the structural (thickness) optimization in one place.

The daylight layout from T.O.DAY is NOT changed here:
- a solid element stays solid, a frame (void) element stays a frame;
- only the depth (thickness) of the SOLID elements changes;
- the frames keep a fixed depth, so the daylight result stays the same.

Units: metres, Newtons, Pascals (N/m2), unless written otherwise.
"""

# ------------------------------------------------------------------
# Input / output
# ------------------------------------------------------------------
import os

# Paths are relative to this folder (src/structural/), so the code runs from any directory.
HERE = os.path.dirname(os.path.abspath(__file__))
TODAY_RESULTS = os.path.join(HERE, "..", "..", "results")   # results of T.O.DAY in this repository


def layout_path(case):
    """final_design.csv of a T.O.DAY case, e.g. layout_path("wide_south")."""
    return os.path.join(TODAY_RESULTS, case, "final_design.csv")


def output_path(mode, case):
    """Output folder of the structural sizing, e.g. output/ribs/wide_south."""
    return os.path.join(HERE, "output", mode, case)


CASE = "wide_south"      # wide_east | wide_south | narrow_east | narrow_south
LAYOUT_CSV = layout_path(CASE)   # 0/1 grid: 1 = solid, 0 = void (frame)
LAYOUT_FORMAT = "today"  # "today": the final_design.csv of T.O.DAY
                         #          (one row per column of the facade, left to right;
                         #           in each row the values go from the bottom to the top)
                         # "picture": one row per row of the facade, TOP row first
OUTPUT_FOLDER = output_path("ribs", CASE)

# ------------------------------------------------------------------
# Geometry of the second skin
# ------------------------------------------------------------------
CELL_SIZE = 0.15        # one T.O.DAY element is 15 x 15 cm
SUBDIVISIONS = 2        # finite elements per cell side (2 -> each cell is 2 x 2 plate elements)

FRAME_DEPTH = 0.12      # fixed depth of the frame (void) elements, 12 cm
SKIN_ALIGNMENT = "centre"   # "centre": elements centred on the middle plane (relief on both sides)
                            # "outer" : flat outer face, depth towards the building
FRAME_WALL = 0.01       # wall thickness of the square frame, 1 cm

THICKNESS_MIN = 0.04    # lower bound for the solid elements, 4 cm
THICKNESS_MAX = 0.20    # upper bound for the solid elements, 20 cm
THICKNESS_START = 0.12  # starting depth of the solid elements (today's design)

# Two ways to run (main.py):
# Three ways to run (main.py), DESIGN_MODE:
#   "ribs"     : ONE face thickness for the whole skin, depth per element is the variable.
#                Same plastic as a uniform skin of THICKNESS_START: the depth moves into ribs.
#                Finds the thinnest faces for which the ribbed skin passes the checks.
#   "lightest" : depth AND face thickness per element; the LIGHTEST skin that passes
#                (bisection on the amount of plastic, SIZING_STEPS steps)
#   "smooth"   : ONE continuous wavy surface: depth defined at the grid nodes, smooth in between,
#                solids AND frames follow it (main_smooth.py / smooth.py)
#   "budget"   : stiffest skin for a fixed amount of plastic:
#                VOLUME_RATIO x (plastic with all solids at THICKNESS_START, SHELL_START)
DESIGN_MODE = "ribs"
SIZING_STEPS = 8
VOLUME_RATIO = 1.0

# ------------------------------------------------------------------
# 3D printing: shell + infill (the elements are not solid plastic)
# ------------------------------------------------------------------
# smooth (wavy) skin, see smooth.py
DEPTH_MEAN = 0.15               # plastic budget = uniform skin of this depth (15 cm)
DEPTH_MIN = 0.08                # thinnest point of the wavy skin, 8 cm
DEPTH_MAX = 0.25                # thickest point, 25 cm
SMOOTH_RADIUS = 0.45            # smoothing radius (m): the depth cannot change faster than this

SHELL_MIN = 0.002               # thinnest face of a solid element (front and back), 2 mm
SHELL_MAX = 0.02                # thickest face, 2 cm
SHELL_START = 0.005             # starting face thickness, 5 mm
INFILL_DENSITY = 0.10           # 10% infill, diamond / gyroid
INFILL_EXPONENT = 1.5           # infill stiffness = density ** exponent x PETG
                                # (gyroid/diamond lattices: about 1.5-2; 10% -> about 3%)
                                # assumption, to be checked with a bending test on a printed sample
DENSITY = 1270.0                # PETG, kg/m3

# ------------------------------------------------------------------
# Supports: point anchors on the top and bottom slab edges
# ------------------------------------------------------------------
ANCHOR_EVERY_CELLS = 2  # one anchor every 2 cells (every 30 cm) along the top and bottom edge
                        # anchors fix the out-of-plane displacement w (pinned, rotations free)
ANCHOR_SIDES = True     # True: anchors also on the left and right edge (columns of the bay)
                        # False: only the top and bottom slab

# ------------------------------------------------------------------
# Material: PETG (virgin or recycled), 3D printed
# ------------------------------------------------------------------
E_MODULUS = 2.0e9       # Young's modulus, about 2 GPa for printed PETG
POISSON = 0.38
STRENGTH = 40.0e6       # tensile strength, about 40-50 MPa (recycled PETG can be lower)
MATERIAL_FACTOR = 2.5   # safety factor for printing anisotropy, layer bonding and creep

# ------------------------------------------------------------------
# Wind: EN 1991-1-4, worst case (tall building, open terrain by the sea)
# ------------------------------------------------------------------
V_B0 = 33.0             # fundamental basic wind velocity (m/s), the higher Greek value
C_DIR = 1.0
C_SEASON = 1.0
BUILDING_HEIGHT = 100.0 # reference height z (m) of the skin on a tall building
TERRAIN_CATEGORY = 0    # 0 = sea / coastal area (worst case), II = open country, IV = city centre
CP_EXTERNAL = -1.4      # local external pressure coefficient, corner zone A (suction)
CP_INTERNAL = 0.2       # internal pressure coefficient (conservative)
GAMMA_WIND = 1.5        # load factor for wind at ultimate limit state
DEFLECTION_LIMIT = 150  # allowed deflection = span / 150 (serviceability)

# ------------------------------------------------------------------
# Optimizer (Optimality Criteria, as in BESO / SIMP codes)
# ------------------------------------------------------------------
MAX_ITERATIONS = 80
MOVE_LIMIT = 0.01       # max change of depth per iteration (1 cm)
SHELL_MOVE_LIMIT = 0.001  # max change of face thickness per iteration (1 mm)
DAMPING = 0.5           # OC damping exponent
TOLERANCE = 1e-4        # stop when no depth or face changes more than 0.1 mm
GRAVITY = 9.81
FILTER_RADIUS = 0.20    # sensitivity filter radius in metres (0 = no filter), keeps the thickness smooth
