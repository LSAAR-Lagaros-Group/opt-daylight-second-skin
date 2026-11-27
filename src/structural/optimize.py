"""
Sizing optimization of the solid cells with the Optimality Criteria method.

Two variables per solid cell:
    t_k = depth (THICKNESS_MIN .. THICKNESS_MAX)
    s_k = face thickness, front and back (SHELL_MIN .. SHELL_MAX)
Frames keep FRAME_DEPTH and are not variables.

Problem (for a given amount of plastic V_max):
    minimise   compliance C = F^T u          (= make the skin as stiff as possible)
    subject to printed plastic <= V_max
               bounds on t and s, and 2 s <= t

Sensitivities (wind load does not depend on t or s):
    dC/dt_k = - sum over the elements of cell k of  u_e^T (dK_e/dt) u_e
    dC/ds_k = - sum over the elements of cell k of  u_e^T (dK_e/ds) u_e
"""

import numpy as np
import config
import sections


def compliance_sensitivities(model, depth, shell, u):
    mesh = model.mesh
    dC_dt = np.zeros(mesh.n_solids)
    dC_ds = np.zeros(mesh.n_solids)
    for k in range(mesh.n_solids):
        dK_dt, dK_ds = model.solid_stiffness_derivatives(depth[k], shell[k])
        for e in mesh.variable_elements[k]:
            ue = u[mesh.element_dofs[e]]
            dC_dt[k] -= ue @ dK_dt @ ue
            dC_ds[k] -= ue @ dK_ds @ ue
    return dC_dt, dC_ds


def build_filter(mesh):
    """Neighbour weights for the sensitivity filter (same idea as rmin in BESO).
    Returns, for each solid cell, a list of (other solid cell, weight)."""
    radius = config.FILTER_RADIUS
    neighbours = []
    for k, (r, c) in enumerate(mesh.solid_cells):
        row = []
        for m, (r2, c2) in enumerate(mesh.solid_cells):
            distance = config.CELL_SIZE * np.hypot(r - r2, c - c2)
            if distance < radius:
                row.append((m, radius - distance))
        if len(row) == 0:
            row.append((k, 1.0))
        neighbours.append(row)
    return neighbours


def filter_sensitivities(dC, neighbours):
    if config.FILTER_RADIUS <= 0:
        return dC
    filtered = np.zeros_like(dC)
    for k, row in enumerate(neighbours):
        total_weight = 0.0
        for m, w in row:
            filtered[k] += w * dC[m]
            total_weight += w
        filtered[k] /= total_weight
    return filtered


def printed_volume(depth, shell):
    """Printed plastic of all solid cells (m3)."""
    area = config.CELL_SIZE ** 2
    total = 0.0
    for k in range(len(depth)):
        total += area * sections.solid_volume_per_area(depth[k], shell[k])
    return total


def oc_update(depth, shell, dC_dt, dC_ds, v_max, optimize_shell=True):
    """Optimality Criteria update of t and s with one Lagrange multiplier (bisection).
    With optimize_shell=False only the depth changes; the faces stay as they are."""
    area = config.CELL_SIZE ** 2
    dV_dt = area * sections.solid_volume_derivative_t(0, 0)
    dV_ds = area * sections.solid_volume_derivative_s(0, 0)

    low, high = 1e-12, 1e12
    while (high - low) / (high + low) > 1e-6:
        lam = 0.5 * (low + high)

        # depth
        Bt = np.maximum(-dC_dt, 1e-30) / (lam * dV_dt)
        t_new = depth * Bt ** config.DAMPING
        t_new = np.clip(t_new, depth - config.MOVE_LIMIT, depth + config.MOVE_LIMIT)
        t_new = np.clip(t_new, config.THICKNESS_MIN, config.THICKNESS_MAX)

        # face thickness
        Bs = np.maximum(-dC_ds, 1e-30) / (lam * dV_ds)
        s_new = shell * Bs ** config.DAMPING
        s_new = np.clip(s_new, shell - config.SHELL_MOVE_LIMIT, shell + config.SHELL_MOVE_LIMIT)
        s_new = np.clip(s_new, config.SHELL_MIN, config.SHELL_MAX)
        s_new = np.minimum(s_new, t_new / 2)       # the two faces must fit in the depth
        if not optimize_shell:
            s_new = shell.copy()

        if printed_volume(t_new, s_new) > v_max:
            low = lam
        else:
            high = lam
    return t_new, s_new


def run(model, v_max, depth, shell, verbose=True, optimize_shell=True):
    """Stiffest skin for the amount of plastic v_max, starting from (depth, shell).
    optimize_shell=False: only the depth is a variable (the faces keep their thickness)."""
    mesh = model.mesh
    neighbours = build_filter(mesh)
    depth = depth.copy()
    shell = shell.copy()

    history = []
    for it in range(1, config.MAX_ITERATIONS + 1):
        u, K = model.solve(depth, shell)
        C = model.F @ u
        w_max = np.max(np.abs(u[0::3]))
        history.append((it, C, w_max))
        if verbose:
            print(f"  it {it:3d}   compliance {C:10.2f} Nm   max w {w_max * 1000:7.2f} mm"
                  f"   mean t {np.mean(depth) * 100:5.2f} cm   mean s {np.mean(shell) * 1000:5.2f} mm")

        dC_dt, dC_ds = compliance_sensitivities(model, depth, shell, u)
        dC_dt = filter_sensitivities(dC_dt, neighbours)
        dC_ds = filter_sensitivities(dC_ds, neighbours)
        t_new, s_new = oc_update(depth, shell, dC_dt, dC_ds, v_max, optimize_shell)

        change = max(np.max(np.abs(t_new - depth)), np.max(np.abs(s_new - shell)))
        depth, shell = t_new, s_new
        if change < config.TOLERANCE:
            if verbose:
                print(f"  converged: largest change {change * 1000:.3f} mm")
            break

    return depth, shell, history
