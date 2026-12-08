# T.O.DAY – source code

Python code of T.O.DAY. The project, the case study, the data and the results are described in the [README at the root of the repository](../README.md).

## Files

| File | Content | Paper (Section 2) |
|---|---|---|
| `config.py` | all settings: case, folders, grid, optimization parameters, switches | Table of input parameters |
| `main.py` | runs everything: R optimization runs, log and summary, frequency map, final design, final evaluation, report | Algorithm 1 |
| `precalc.py` | reads the pre-calculation maps; noise threshold ε; mean, standard deviation and coefficient of variation of each map; initial design | initial removal, noise threshold |
| `beso.py` | sensor weights and sensitivities; filter; history averaging; phase 1 / phase 2 update; convergence check | sensitivity analysis, filter, update rule, convergence |
| `grasshopper.py` | writes the design, waits for and reads the results of Grasshopper, archives every iteration, checks the sensor grids | communication with Grasshopper |
| `report.py` | figures and numbers of the paper from the results folder | Results |
| `validate_runs.py` | independent check of the saved runs against the equations of the paper | – |
| `swap_test.py` | check of the sensitivity ranking with groups of elements (data in `data/swap_test/`) | Results, Section 3.2 |
| `make_swap_tests.py` | writes the designs of the swap test (reversed, random1, random2) from the saved runs | Results, Section 3.2 |
| `louvres_table.py` | fixed louvres: openness (Eq. B.1), daylight metrics, chosen variation per case | Appendix B, Tables B.5–B.6 |
| `random_test.py` | final design against random layouts of equal openness: k, p, Z, ranges, voids per height band | Appendix C, Table C.7 |
| `paper_figures.py` | figures of the four cases together: convergence, random layouts against O, L and P | Fig. 6, Appendix C |
| `comparison_maps.py` | UDI maps and numbers of G, P, L and O for every case | Section 3.4, Table 4, Figs. 9–12 |
| `gh_components/` | GhPython components that write the random layouts (`random_full.py`: whole facade, `row_shuffle.py`: within each row) | Appendix C |
| `structural/` | structural sizing of the printed second skin for wind ([README](structural/README.md)) | – |
| `test_design_narrow.csv`, `test_design_wide.csv` | test designs for checking the loop with Grasshopper | – |

## Main functions

* `beso.sensitivities(E, udi_low, udi_up)` – sensor weights $w_s = (UDI^{low}_s - UDI^{up}_s)/100$ and sensitivities $\alpha_e = \sum_s w_s \bar{E}_{e,s}$
* `beso.build_filter()`, `beso.apply_filter(alpha, neighbours)` – filter with weights $H_{ej} = \max(0, r_{min} - d_{ej})$, normalized by $\sum_j H_{ej}$
* `beso.average_with_previous(alpha, alpha_previous)` – history averaging (only when a previous iteration exists)
* `beso.update_design(x, alpha, frame, mean_udi)` – phase 1 (mean UDI below target): open $ER \cdot N$ solids, then exchange up to $AR \cdot N$ solid/void pairs while the solid has the higher sensitivity; phase 2: open up to $ER \cdot N$ solids with positive and restore up to $AR \cdot N$ voids with negative sensitivity
* `beso.is_converged(sigma_history)` – convergence over the last $M$ iterations with tolerance $\tau$
* `precalc.noise_threshold(E)` – $\sigma_n$ from the negative map values and $\varepsilon = 3\sigma_n/\sqrt{S}$
* `precalc.initial_design(cv, frame)` – initial removal of $ER_0 \cdot N$ elements with the lowest coefficient of variation

## Parameters (`config.py`)

| Parameter | Value | Meaning |
|---|---|---|
| `UDI_TARGET` | 80 % | target mean UDI |
| `ER0` | 0.10 | initial removal rate |
| `ER` | 0.01 | evolutionary rate (phase 1: net share of elements opened per iteration) |
| `AR` | 0.005 | admission ratio (maximum share of elements restored per iteration) |
| `R_MIN` | 0.20 m | filter radius (immediate neighbours) |
| `M`, `TAU` | 5, 1 % | convergence: iterations compared and tolerance |
| `R` | 21 | number of runs |
| `F_STAR` | 0.5 | frequency threshold of the final design |
| `EPS_FACTOR` | 3 | noise threshold $\varepsilon = 3\sigma_n/\sqrt{S}$ |
| `LIGHT_SHARE` | 0.20 | λ: minimum share of the median element light for the initial removal |
| `MAX_ITER`, `STALL_ITER` | 200, 20 | safety limit of iterations; stop when the mean UDI does not improve |
| `USE_FRAME`, `USE_HISTORY` | False, True | fixed solid perimeter; history averaging |

## Run

1. Set `ROOM` and `ORIENTATION` in `config.py` (`BASE_DIR` is the `data` folder of the repository by default).
2. Start the Grasshopper loop (`benchmarks/trial_sun_update_withcsv_simpleshoebox.gh`).
3. From this folder: `python main.py`

For a first test set `R = 1` and `MAX_ITER = 3`; with `TEST = True` the results go to a separate `results_test` folder.

## Verification

From the root of the repository:

```
python src/validate_runs.py
```

It recomputes, from `data/<case>/precalc/` and `data/<case>/results/archive/` and the equations of the paper, which elements change in every iteration of every run, and compares them with the saved designs. Expected result: all iterations match in all four cases (see the root README).

Check of the sensitivity ranking (alternative updates with the same number of elements: reversed and random choices):

```
python src/swap_test.py
```
