"""
Cross-sections of the 3D-printed elements.

SOLID cell = printed sandwich panel, with TWO design variables:
    t = depth of the element (4-20 cm)
    s = thickness of its front and back face (the "shell", 2 mm - 2 cm)
    between the faces: infill of INFILL_DENSITY (10% diamond / gyroid)

FRAME cell = square frame, depth FRAME_DEPTH, walls FRAME_WALL (2 cm), printed solid.
    Not a variable: it keeps the daylight result.

The infill is much softer than the plastic. Its stiffness is
    core_stiffness() = INFILL_DENSITY ** INFILL_EXPONENT  x  E
(about 3% for 10%; to be checked with a bending test on a printed sample).

For each cell we compute two numbers that replace t^3 and t of a solid plate:
    bending factor  fb  ->  bending stiffness  D = E / (12 (1 - nu^2)) * fb
    shear factor    fs  ->  shear stiffness    S = k G * fs
and their derivatives with respect to t and s (needed by the optimizer).
"""

import config


def core_stiffness():
    """Stiffness of the infill as a share of solid PETG."""
    return config.INFILL_DENSITY ** config.INFILL_EXPONENT


def core_depth(t, s):
    """Depth of the infill between the two faces (never negative)."""
    return max(t - 2 * s, 0.0)


# ------------------------------------------------------------------
# Solid cell (sandwich): depth t and face thickness s are variables
# ------------------------------------------------------------------
def solid_bending_factor(t, s):
    c = core_stiffness()
    h = core_depth(t, s)
    faces = t ** 3 - h ** 3           # the two faces, far from the middle: they do most of the work
    core = c * h ** 3                 # the soft infill
    return faces + core


def solid_bending_derivative_t(t, s):
    c = core_stiffness()
    h = core_depth(t, s)
    return 3 * t ** 2 - 3 * (1 - c) * h ** 2


def solid_bending_derivative_s(t, s):
    c = core_stiffness()
    h = core_depth(t, s)
    return 6 * (1 - c) * h ** 2


def solid_shear_factor(t, s):
    # the two solid faces and the soft infill both carry transverse shear
    c = core_stiffness()
    return 2 * s + c * core_depth(t, s)


def solid_shear_derivative_t(t, s):
    return core_stiffness()


def solid_shear_derivative_s(t, s):
    return 2 * (1 - core_stiffness())


def solid_volume_per_area(t, s):
    """Printed plastic per m2 of facade (m3/m2): two faces + infill."""
    return 2 * s + config.INFILL_DENSITY * core_depth(t, s)


def solid_volume_derivative_t(t, s):
    return config.INFILL_DENSITY


def solid_volume_derivative_s(t, s):
    return 2 * (1 - config.INFILL_DENSITY)


# ------------------------------------------------------------------
# Frame cell, fixed depth FRAME_DEPTH, solid walls
# ------------------------------------------------------------------
def frame_width_share():
    """Share of the cell width taken by the two walls that carry bending."""
    return 2 * config.FRAME_WALL / config.CELL_SIZE


def frame_bending_factor():
    return frame_width_share() * config.FRAME_DEPTH ** 3


def frame_shear_factor():
    return frame_width_share() * config.FRAME_DEPTH


def frame_area_share():
    """Share of the cell face covered by the frame walls (the wind acts only there)."""
    inner = config.CELL_SIZE - 2 * config.FRAME_WALL
    return 1 - (inner / config.CELL_SIZE) ** 2


def frame_volume_per_area():
    """Printed plastic per m2 of facade for a frame cell (m3/m2)."""
    return frame_area_share() * config.FRAME_DEPTH
