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
    An element gets None (it is not a candidate for the initial design) if
      - its mean is below epsilon (it is only noise), or
      - its mean is below LIGHT_SHARE times the mean of the median element
        (its light is real but too little to be useful, e.g. elements below the work plane)."""
    means = [mean_and_std(E[e])[0] for e in range(len(E))]
    median = sorted(means)[len(means) // 2]
    light_limit = config.LIGHT_SHARE * median

    cv = []
    n_noise = 0
    n_little_light = 0
    for e in range(len(E)):
        mu, sigma = mean_and_std(E[e])
        if mu < eps or mu <= 0:
            cv.append(None)
            n_noise = n_noise + 1
        elif mu < light_limit:
            cv.append(None)
            n_little_light = n_little_light + 1
        else:
            cv.append(sigma / mu)
    print("  epsilon = %.3f lx, light limit = %.3f lx (%.0f%% of the median element, %.3f lx)"
          % (eps, light_limit, 100 * config.LIGHT_SHARE, median))
    print("  not candidates for the initial design: %d noise only, %d too little light"
          % (n_noise, n_little_light))
    return cv


def initial_design(cv, frame):
    """All elements solid, then the ER0*N elements with the lowest CV become void.
    Frame elements and elements with cv = None (noise only or too little light) are not candidates."""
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
