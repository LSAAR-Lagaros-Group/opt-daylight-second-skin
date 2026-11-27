"""
Two ways to size the skin so that it passes the checks.

1. lightest_passing_design: depth AND face thickness per element.
   Find the LIGHTEST skin that passes the checks.

For a given amount of plastic V, optimize.run gives the stiffest skin.
If that skin passes the stress and deflection checks, we try less plastic;
if it fails, more. Bisection on V between:
    V_low  = all solids at THICKNESS_MIN and SHELL_MIN (lightest possible)
    V_high = all solids at THICKNESS_MAX and SHELL_MAX (heaviest possible)
"""

import numpy as np
import config
import optimize
import results


def passes(model, depth, shell):
    u, K = model.solve(depth, shell)
    stress_ok, deflection_ok = results.check_values(model, depth, shell, u, K)[:2]
    return stress_ok and deflection_ok


def lightest_passing_design(model):
    n = model.mesh.n_solids
    t_low = np.full(n, config.THICKNESS_MIN)
    s_low = np.full(n, config.SHELL_MIN)
    t_high = np.full(n, config.THICKNESS_MAX)
    s_high = np.full(n, config.SHELL_MAX)
    v_low = optimize.printed_volume(t_low, s_low)
    v_high = optimize.printed_volume(t_high, s_high)

    if not passes(model, t_high, s_high):
        print("Even the heaviest skin (20 cm, 2 cm faces everywhere) does not pass.")
        print("Change the anchors, the frame walls, the wind or the bounds in config.py.")
        return t_high, s_high, []

    depth = np.full(n, config.THICKNESS_START)
    shell = np.full(n, config.SHELL_START)
    best = (t_high, s_high, [])

    for step in range(1, config.SIZING_STEPS + 1):
        v_try = 0.5 * (v_low + v_high)
        print(f"\nsizing step {step}: plastic of the solids = {v_try * config.DENSITY:.0f} kg")
        depth, shell, history = optimize.run(model, v_try, depth, shell, verbose=False)
        ok = passes(model, depth, shell)
        print(f"  last iteration: compliance {history[-1][1]:.1f} Nm  ->  {'PASSES' if ok else 'fails'}")
        if ok:
            v_high = v_try
            best = (depth.copy(), shell.copy(), history)
        else:
            v_low = v_try
    return best


def ribs_design(model):
    """
    2. Depth ribs: the faces have ONE thickness s for the whole skin (simple to print),
       and the depth of every solid element is the variable.
       The plastic is always the same as a uniform skin with depth THICKNESS_START and faces s,
       so the optimizer moves depth from where it is not needed to where it is: ribs.
       Bisection on s: the THINNEST face thickness for which the ribbed skin passes.
    """
    n = model.mesh.n_solids
    depth_start = np.full(n, config.THICKNESS_START)

    def ribbed(s, depth_init, mean_depth=config.THICKNESS_START):
        shell = np.full(n, s)
        v_max = optimize.printed_volume(np.full(n, mean_depth), shell)
        depth, shell, history = optimize.run(model, v_max, depth_init, shell,
                                             verbose=False, optimize_shell=False)
        return depth, shell, history

    s_low, s_high = config.SHELL_MIN, config.SHELL_MAX
    depth, shell, history = ribbed(s_high, depth_start)
    if not passes(model, depth, shell):
        # even the thickest faces are not enough with the plastic of a uniform 12 cm skin:
        # keep the thickest faces and give the ribs more depth (bisection on the mean depth)
        print(f"With {s_high * 1000:.0f} mm faces and a mean depth of "
              f"{config.THICKNESS_START * 100:.0f} cm the skin does not pass: more depth.")
        d_low, d_high = config.THICKNESS_START, config.THICKNESS_MAX
        depth, shell, history = ribbed(s_high, depth_start, d_high)
        if not passes(model, depth, shell):
            print("Even the deepest skin does not pass. Change the anchors, the frames or the wind.")
            return depth, shell, history
        best = (depth, shell, history)
        for step in range(1, config.SIZING_STEPS + 1):
            d_try = 0.5 * (d_low + d_high)
            depth, shell, history = ribbed(s_high, best[0], d_try)
            ok = passes(model, depth, shell)
            print(f"sizing step {step}: mean depth {d_try * 100:.1f} cm  ->  {'PASSES' if ok else 'fails'}")
            if ok:
                d_high = d_try
                best = (depth, shell, history)
            else:
                d_low = d_try
        return best
    best = (depth, shell, history)

    for step in range(1, config.SIZING_STEPS + 1):
        s_try = 0.5 * (s_low + s_high)
        depth, shell, history = ribbed(s_try, best[0])
        ok = passes(model, depth, shell)
        print(f"sizing step {step}: faces {s_try * 1000:.1f} mm  ->  {'PASSES' if ok else 'fails'}")
        if ok:
            s_high = s_try
            best = (depth, shell, history)
        else:
            s_low = s_try
    return best
