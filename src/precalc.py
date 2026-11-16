"""
T.O.DAY - pre-calculation and initial design (Eqs. 4-7).
"""
import math
import config
from grasshopper import read_values


def mean_and_std(values):
    """Mean and standard deviation of a list of numbers."""
    n = len(values)
    mean = sum(values) / n
    variance = 0.0
    for v in values:
        variance = variance + (v - mean) ** 2
    variance = variance / n
    return mean, math.sqrt(variance)


def load_precalc():
    """Eq. 4: E[e][s] = mean illuminance at sensor s when only element e is void.
    Negative values (Radiance noise) are kept on purpose."""
    n_elements = config.N_ROWS * config.N_COLS
    E = []
    for e in range(n_elements):
        path = config.PRECALC_FILE.format(e=e)
        E.append(read_values(path))
        if (e + 1) % 100 == 0 or e + 1 == n_elements:
            print("  reading pre-runs: %d / %d" % (e + 1, n_elements))
    return E


def noise_threshold(E):
    """Eq. 7: noise level from the negative values, and the threshold epsilon."""
    negatives = []
    for e in range(len(E)):
        for value in E[e]:
            if value < 0:
                negatives.append(value)

    if len(negatives) == 0:
        return 0.0

    sum_of_squares = 0.0
    for value in negatives:
        sum_of_squares = sum_of_squares + value ** 2
    sigma_n = math.sqrt(sum_of_squares / len(negatives))

    n_sensors = len(E[0])
    return config.EPS_FACTOR * sigma_n / math.sqrt(n_sensors)


def coefficient_of_variation(E, eps):
    """Eqs. 5-6: CV of every element.
    Elements whose mean is below epsilon get None (they are only noise)."""
    cv = []
    for e in range(len(E)):
        mu, sigma = mean_and_std(E[e])
        if mu >= eps and mu > 0:
            cv.append(sigma / mu)
        else:
            cv.append(None)
    return cv


def initial_design(cv, frame):
    """All elements solid, then the ER0*N elements with the lowest CV become void.
    Frame elements and noise-only elements are not candidates."""
    n_elements = len(cv)
    x = [1] * n_elements

    candidates = []
    for e in range(n_elements):
        if not frame[e] and cv[e] is not None:
            candidates.append((cv[e], e))
    candidates.sort()                      # lowest CV first

    n_remove = int(round(config.ER0 * n_elements))
    for cv_value, e in candidates[:n_remove]:
        x[e] = 0
    return x
