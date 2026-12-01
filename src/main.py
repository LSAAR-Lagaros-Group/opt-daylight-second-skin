"""
T.O.DAY - Topology Optimization for Daylight
Main file: run this one.

    R optimization runs  ->  frequency map  ->  final design   (Algorithm 1)
"""
import os
import time
import config
from precalc import load_precalc, noise_threshold, coefficient_of_variation, initial_design, mean_and_std
from beso import (frame_elements, build_filter, sensitivities, apply_filter,
                  average_with_previous, update_design, is_converged)
from grasshopper import write_design, wait_for_results, save_grid, load_precalc_points
from alignment import check_alignment


def run_optimization(r, E, cv, frame, neighbours, log):
    """One optimization run.
    Returns its design, whether the target was met, and a summary of the run."""
    x = initial_design(cv, frame)

    best_x = None            # best design that meets the target (lowest sigma)
    best_sigma = None
    best_mean = None
    best_udi = None
    best_k = None
    fallback_x = list(x)     # design with the highest mean UDI (if target never met)
    fallback_mean = None
    fallback_sigma = None
    fallback_udi = None
    fallback_k = None

    sigma_history = []
    alpha_previous = None
    last_improvement = 0
    phase2_start = None      # first iteration that met the UDI target

    for k in range(1, config.MAX_ITER + 1):

        # 1. Radiance simulation of the current design
        t0 = time.time()
        write_design(x, r, k)
        udi, udi_low, udi_up = wait_for_results(r, k)
        seconds = time.time() - t0

        # sensor alignment checked with the first simulation of every run (alignment.py);
        # E is reordered in place if the pre-run maps were written in a mirrored order
        if k == 1:
            check_alignment(E, x, udi_low, r)

        # 2. Evaluation (Eqs. 2-3)
        mean_udi, sigma_udi = mean_and_std(udi)
        if mean_udi >= config.UDI_TARGET:
            phase = 2
            sigma_history.append(sigma_udi)    # only designs that meet the target
            if phase2_start is None:
                phase2_start = k
        else:
            phase = 1
        log.append([r, k, phase, mean_udi, sigma_udi, sum(x), seconds])
        print("run %d  iter %d  phase %d  mean UDI %.2f  sigma %.2f  solid %d  (%.0f s)"
              % (r, k, phase, mean_udi, sigma_udi, sum(x), seconds))

        # 3. Store best design
        if mean_udi >= config.UDI_TARGET:
            if best_sigma is None or sigma_udi < best_sigma:
                best_x = list(x)
                best_sigma = sigma_udi
                best_mean = mean_udi
                best_udi = list(udi)
                best_k = k
        if fallback_mean is None or mean_udi > fallback_mean:
            fallback_x = list(x)
            fallback_mean = mean_udi
            fallback_sigma = sigma_udi
            fallback_udi = list(udi)
            fallback_k = k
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

    summary = {"iterations": k, "phase2_start": phase2_start}
    if best_x is not None:
        summary.update(target_met=True, chosen_iteration=best_k,
                       mean_UDI=best_mean, sigma_UDI=best_sigma, udi=best_udi)
        return best_x, True, summary
    summary.update(target_met=False, chosen_iteration=fallback_k,
                   mean_UDI=fallback_mean, sigma_UDI=fallback_sigma, udi=fallback_udi)
    return fallback_x, False, summary


def save_log(log, path):
    with open(path, "w") as f:
        f.write("run,iteration,phase,mean_UDI,sigma_UDI,n_solid,seconds\n")
        for r, k, phase, mean_udi, sigma_udi, n_solid, seconds in log:
            f.write("%d,%d,%d,%.3f,%.3f,%d,%.1f\n"
                    % (r, k, phase, mean_udi, sigma_udi, n_solid, seconds))


def save_summary(summaries, path):
    with open(path, "w") as f:
        f.write("run,iterations,target_met,phase2_start,chosen_iteration,"
                "mean_UDI,sigma_UDI,n_solid\n")
        for r, s, n_solid in summaries:
            p2 = "" if s["phase2_start"] is None else str(s["phase2_start"])
            f.write("%d,%d,%d,%s,%d,%.3f,%.3f,%d\n"
                    % (r, s["iterations"], int(s["target_met"]), p2,
                       s["chosen_iteration"], s["mean_UDI"], s["sigma_UDI"], n_solid))


def main():
    print("Case: %s %s%s" % (config.ORIENTATION, config.ROOM, "  (TEST)" if config.TEST else ""))
    print("Results folder: %s" % config.OUT_DIR)
    first = config.PRECALC_FILE.format(e=0)
    if not os.path.exists(first):
        raise FileNotFoundError("Pre-run file not found: %s (check BASE_DIR and PRECALC_FILE)" % first)
    if not os.path.exists(config.OUT_DIR):
        os.makedirs(config.OUT_DIR)

    # Pre-calculation (Eqs. 4-7): read once, kept in memory for all runs
    print("Step 1/3: reading the pre-run illuminance maps")
    E = load_precalc()
    print("Step 2/3: noise threshold, coefficients of variation, filter")
    eps = noise_threshold(E)
    cv = coefficient_of_variation(E, eps)
    frame = frame_elements()
    neighbours = build_filter()
    print("Pre-calculation loaded: %d elements, %d sensors, eps = %.4f lx"
          % (len(E), len(E[0]), eps))
    print("Step 3/3: optimization (%d runs)" % config.R)
    load_precalc_points(len(E[0]))

    # R optimization runs
    n_elements = len(E)
    designs = []
    log = []
    summaries = []
    for r in range(1, config.R + 1):
        x_r, target_met, summary = run_optimization(r, E, cv, frame, neighbours, log)
        designs.append(x_r)
        summaries.append((r, summary, sum(x_r)))

        # saved after every run, so nothing is lost if the process stops
        save_grid(x_r, os.path.join(config.OUT_DIR, "design_run%d.csv" % r))
        with open(os.path.join(config.OUT_DIR, "udi_run%d.csv" % r), "w") as f:
            for value in summary["udi"]:
                f.write("%.3f\n" % value)          # UDI of every sensor, chosen design
        save_log(log, os.path.join(config.OUT_DIR, "log.csv"))
        save_summary(summaries, os.path.join(config.OUT_DIR, "runs_summary.csv"))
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
    print("Final design: %d solid elements of %d" % (sum(X_final), n_elements))

    # Evaluation of the final design: it comes from the frequency map,
    # so it has never been simulated. Run = 0, iteration = 0 in the file names.
    if config.EVALUATE_FINAL:
        write_design(X_final, 0, 0)
        udi, udi_low, udi_up = wait_for_results(0, 0)
        mean_udi, sigma_udi = mean_and_std(udi)
        with open(os.path.join(config.OUT_DIR, "udi_final.csv"), "w") as f:
            for value in udi:
                f.write("%.3f\n" % value)
        with open(os.path.join(config.OUT_DIR, "final_evaluation.csv"), "w") as f:
            f.write("mean_UDI,sigma_UDI,target_met,n_solid\n")
            f.write("%.3f,%.3f,%d,%d\n" % (mean_udi, sigma_udi,
                                          int(mean_udi >= config.UDI_TARGET), sum(X_final)))
        print("Final design evaluated: mean UDI %.2f, sigma %.2f" % (mean_udi, sigma_udi))

    # Figures and summary numbers for the paper (needs matplotlib)
    try:
        import report
        report.make_report()
    except ImportError:
        print("matplotlib is not installed: run 'pip install matplotlib', then 'python report.py'")


if __name__ == "__main__":
    main()
