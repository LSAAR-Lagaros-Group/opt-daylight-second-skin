"""
T.O.DAY - one optimization step: sensitivities, filter, history, update, convergence
(Eqs. 8-12).

Element numbering: column by column, each column from bottom to top.
    element e  ->  column = e // N_ROWS,  row (from bottom) = e % N_ROWS
"""
import math
import config


def element_position(e):
    """Centre of element e on the facade (m)."""
    col = e // config.N_ROWS
    row = e % config.N_ROWS
    x = (col + 0.5) * config.ELEMENT_SIZE
    z = (row + 0.5) * config.ELEMENT_SIZE
    return x, z


def frame_elements():
    """True for the elements that must always stay solid (perimeter ring)."""
    n_elements = config.N_ROWS * config.N_COLS
    frame = []
    for e in range(n_elements):
        col = e // config.N_ROWS
        row = e % config.N_ROWS
        on_edge = (col == 0 or col == config.N_COLS - 1 or
                   row == 0 or row == config.N_ROWS - 1)
        frame.append(config.USE_FRAME and on_edge)
    return frame


def build_filter():
    """Eq. 10, computed once: for every element, its neighbours and their weights.
    H = max(0, r_min - d), divided by the sum of H so that the weights add up to 1."""
    n_elements = config.N_ROWS * config.N_COLS
    neighbours = []
    for e in range(n_elements):
        xe, ze = element_position(e)
        weights = []
        total = 0.0
        for j in range(n_elements):
            xj, zj = element_position(j)
            d = math.sqrt((xe - xj) ** 2 + (ze - zj) ** 2)
            h = config.R_MIN - d
            if h > 0:
                weights.append((j, h))
                total = total + h
        normalised = []
        for j, h in weights:
            normalised.append((j, h / total))
        neighbours.append(normalised)
    return neighbours


def sensitivities(E, udi_low, udi_up):
    """Eqs. 8-9:
    w_s     = (UDI_low - UDI_up) / 100      (+ underlit sensor, - overlit sensor)
    alpha_e = sum over sensors of w_s * E[e][s]"""
    n_sensors = len(udi_low)
    w = []
    for s in range(n_sensors):
        w.append((udi_low[s] - udi_up[s]) / 100.0)

    alpha = []
    for e in range(len(E)):
        total = 0.0
        for s in range(n_sensors):
            total = total + w[s] * E[e][s]
        alpha.append(total)
    return alpha


def apply_filter(alpha, neighbours):
    """Eq. 10: weighted average of alpha over the neighbours of each element."""
    filtered = []
    for e in range(len(alpha)):
        total = 0.0
        for j, weight in neighbours[e]:
            total = total + weight * alpha[j]
        filtered.append(total)
    return filtered


def average_with_previous(alpha, alpha_previous):
    """Eq. 11: average with the sensitivities of the previous iteration."""
    averaged = []
    for e in range(len(alpha)):
        averaged.append(0.5 * (alpha[e] + alpha_previous[e]))
    return averaged


def update_design(x, alpha, frame):
    """BESO update, ER*N changes in total:
    - solid element with positive alpha (opening it lights underlit areas) -> void
    - void element with negative alpha (it lights overlit areas)          -> solid
    The largest |alpha| change first. Frame elements never change."""
    n_elements = len(x)
    n_changes = max(1, int(round(config.ER * n_elements)))

    candidates = []
    for e in range(n_elements):
        if frame[e]:
            continue
        if x[e] == 1 and alpha[e] > 0:
            candidates.append((abs(alpha[e]), e))
        if x[e] == 0 and alpha[e] < 0:
            candidates.append((abs(alpha[e]), e))
    candidates.sort(reverse=True)          # largest |alpha| first

    x_new = list(x)
    chosen = candidates[:n_changes]
    for value, e in chosen:
        x_new[e] = 1 - x_new[e]
    return x_new, len(chosen)


def is_converged(sigma_history):
    """Eq. 12: compare the sum of the last M values of sigma_UDI
    with the sum of the M values before them."""
    M = config.M
    if len(sigma_history) < 2 * M:
        return False
    last = sum(sigma_history[-M:])
    previous = sum(sigma_history[-2 * M:-M])
    if last <= 0:
        return True
    return abs(last - previous) / last <= config.TAU
