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


def update_design(x, alpha, frame, mean_udi):
    """BESO update in two phases.

    Solid elements are ranked from the highest alpha (opening them brings
    the most light where it is needed) and void elements from the lowest
    alpha (closing them loses the least, or removes light where there is too much).

    Phase 1 - mean UDI below the target: the skin opens at a fixed rate.
        - ER*N solid elements with the highest alpha become void
          (net change: the number of solid elements drops by ER*N)
        - then up to AR*N exchanges: the next best solid element opens and
          the worst void element closes, as long as this improves alpha

    Phase 2 - mean UDI at or above the target: the volume is free.
        - up to ER*N solid elements with POSITIVE alpha open
          (they bring light where it is missing, e.g. the depth of the room)
        - up to AR*N void elements with NEGATIVE alpha close
          (they bring light where there is too much)
        The volume grows or shrinks as the sensitivities indicate.

    In both phases ER limits the elements that open (removal of material)
    and AR limits the elements that close (admission of material).

    Frame elements never change."""
    n_elements = len(x)

    solid = []
    void = []
    for e in range(n_elements):
        if frame[e]:
            continue
        if x[e] == 1:
            solid.append((alpha[e], e))
        else:
            void.append((alpha[e], e))
    solid.sort(reverse=True)   # best to open first (highest alpha)
    void.sort()                # best to close first (lowest alpha)

    n_admission = int(round(config.AR * n_elements))
    to_open = []
    to_close = []

    if mean_udi < config.UDI_TARGET:
        # phase 1: open at a fixed rate, plus exchanges
        n_net = min(int(round(config.ER * n_elements)), len(solid))
        to_open = [e for a, e in solid[:n_net]]
        # exchanges: open the next best solid, close the worst void,
        # only while the opened element is better than the closed one
        i = 0
        while i < n_admission and n_net + i < len(solid) and i < len(void):
            alpha_open, e_open = solid[n_net + i]
            alpha_close, e_close = void[i]
            if alpha_open <= alpha_close:
                break
            to_open.append(e_open)
            to_close.append(e_close)
            i = i + 1
    else:
        # phase 2: volume free, driven by the sign of the sensitivities
        n_removal = int(round(config.ER * n_elements))
        for a, e in solid[:n_removal]:
            if a > 0:
                to_open.append(e)
        for a, e in void[:n_admission]:
            if a < 0:
                to_close.append(e)

    x_new = list(x)
    for e in to_open:
        x_new[e] = 0
    for e in to_close:
        x_new[e] = 1
    return x_new, len(to_open) + len(to_close)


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
