"""
T.O.DAY - Topology Optimization for Daylight
Main file: run this one.

    R optimization runs  ->  frequency map  ->  final design   (Algorithm 1)
"""
import os
import config
from precalc import load_precalc, noise_threshold, coefficient_of_variation, initial_design, mean_and_std
from beso import (frame_elements, build_filter, sensitivities, apply_filter,
                  average_with_previous, update_design, is_converged)
from grasshopper import write_design, wait_for_results, save_grid


def run_optimization(r, E, cv, frame, neighbours, log):
    """One optimization run. Returns its design and whether the target was met."""
    x = initial_design(cv, frame)

    best_x = None            # best design that meets the target (lowest sigma)
    best_sigma = None
    fallback_x = list(x)     # design with the highest mean UDI (if target never met)
    fallback_mean = None

    sigma_history = []
    alpha_previous = None
    last_improvement = 0

    for k in range(1, config.MAX_ITER + 1):

        # 1. Radiance simulation of the current design
        write_design(x, r, k)
        udi, udi_low, udi_up = wait_for_results(r, k)

        # 2. Evaluation (Eqs. 2-3)
        mean_udi, sigma_udi = mean_and_std(udi)
        if mean_udi >= config.UDI_TARGET:
            sigma_history.append(sigma_udi)    # only designs that meet the target
        log.append([r, k, mean_udi, sigma_udi, sum(x)])
        print("run %d  iter %d  mean UDI %.2f  sigma %.2f  solid %d"
              % (r, k, mean_udi, sigma_udi, sum(x)))

        # 3. Store best design
        if mean_udi >= config.UDI_TARGET:
            if best_sigma is None or sigma_udi < best_sigma:
                best_x = list(x)
                best_sigma = sigma_udi
        if fallback_mean is None or mean_udi > fallback_mean:
            fallback_x = list(x)
            fallback_mean = mean_udi
            last_improvement = k

        # Stop if the target cannot be reached: mean UDI below the target
        # and no new highest mean UDI for STALL_ITER iterations
        if best_x is None and k - last_improvement >= config.STALL_ITER:
            break

        # 4. Convergence (Eq. 12), checked only while the UDI target is met (phase 2)
        if mean_udi >= config.UDI_TARGET and is_converged(sigma_history):
            break

        # 5. Sensitivities, filter, history (Eqs. 8-11)
        alpha = sensitivities(E, udi_low, udi_up)
        alpha = apply_filter(alpha, neighbours)
        if config.USE_HISTORY and alpha_previous is not None:
            alpha = average_with_previous(alpha, alpha_previous)
        alpha_previous = alpha

        # 6. BESO update (phase 1 below the UDI target, phase 2 at or above it)
        x, n_changed = update_design(x, alpha, frame, mean_udi)
        if n_changed == 0:
            break

    if best_x is not None:
        return best_x, True
    return fallback_x, False


def main():
    if not os.path.exists(config.OUT_DIR):
        os.makedirs(config.OUT_DIR)

    # Pre-calculation (Eqs. 4-7)
    E = load_precalc()
    eps = noise_threshold(E)
    cv = coefficient_of_variation(E, eps)
    frame = frame_elements()
    neighbours = build_filter()
    print("Pre-calculation loaded: %d elements, %d sensors, eps = %.4f lx"
          % (len(E), len(E[0]), eps))

    # R optimization runs
    n_elements = len(E)
    designs = []
    log = []
    for r in range(1, config.R + 1):
        x_r, target_met = run_optimization(r, E, cv, frame, neighbours, log)
        designs.append(x_r)
        save_grid(x_r, os.path.join(config.OUT_DIR, "design_run%d.csv" % r))
        print("run %d finished: %d solid elements, target met: %s"
              % (r, sum(x_r), target_met))

    # Frequency map (Eq. 13): share of runs in which each element is void
    F = []
    for e in range(n_elements):
        void_count = 0
        for x_r in designs:
            if x_r[e] == 0:
                void_count = void_count + 1
        F.append(void_count / len(designs))

    # Final design (Eq. 14)
    X_final = []
    for e in range(n_elements):
        if frame[e]:
            X_final.append(1)
        elif F[e] >= config.F_STAR:
            X_final.append(0)
        else:
            X_final.append(1)

    # Save results
    save_grid(F, os.path.join(config.OUT_DIR, "frequency_map.csv"), "{:.3f}")
    save_grid(X_final, os.path.join(config.OUT_DIR, "final_design.csv"))
    with open(os.path.join(config.OUT_DIR, "log.csv"), "w") as f:
        f.write("run,iteration,mean_UDI,sigma_UDI,n_solid\n")
        for r, k, mean_udi, sigma_udi, n_solid in log:
            f.write("%d,%d,%.3f,%.3f,%d\n" % (r, k, mean_udi, sigma_udi, n_solid))

    print("Final design: %d solid elements of %d" % (sum(X_final), n_elements))


if __name__ == "__main__":
    main()
