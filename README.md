# 🏗 T.O.DAY – Topology Optimization for Daylight

**Research Focus:** Daylight Topology Optimization & Computational Design

## 📋 Project Overview

T.O.DAY is a design tool for the daylight remediation of rooms behind glass facades. A passive second skin of small 3D-printed elements is placed in front of the existing glazing, and the tool decides which elements stay solid and which become void.

- **Design variables:** state of each element of the second skin, $x_e \in \{0,1\}$ (1 = solid, 0 = void).
- **Objective function:** minimize the standard deviation of Useful Daylight Illuminance (UDI) over the work plane (uniformity).
- **Constraints:** mean UDI over the work plane ≥ target value; elements of the perimeter frame (optional) always solid.
- **Algorithm:** two-phase bi-directional evolutionary structural optimization (BESO) logic.
  - Sensitivities combine a pre-calculated illuminance map of each element with the current under-/over-lit state of each sensor.
  - Sensitivities are filtered over neighbouring elements and averaged with the previous iteration.
  - Phase 1 opens elements until the mean UDI reaches the target; phase 2 adds and removes elements to reduce the standard deviation of UDI.
  - The optimization is repeated several times; the final design keeps void the elements that were void in most runs (frequency map).
- **Solver:** Radiance (annual simulation through Honeybee in Grasshopper), used as a black box.

Related publication:

> Gonidakis, D. N., Lagaros, N. D. *Daylight-Driven Topology Optimization of Second Skins for Retrofitting Highly Glazed Office Facades in a Mediterranean Climate.* Building and Environment (submitted).

## ⚙️ Requirements

* **Python 3** – the optimization (`main.py`, `beso.py`, `precalc.py`, `grasshopper.py`) uses the standard library only
* `matplotlib` – figures of the paper (`report.py`, `comparison_maps.py`, `paper_figures.py`)
* Standard library only – reference facades and random layouts (`louvres_table.py`, `random_test.py`)
* `numpy` – verification of the runs and check of the sensitivity ranking (`validate_runs.py`, `swap_test.py`)
* **Rhino 7 + Grasshopper** with **Ladybug Tools / Honeybee 1.10.00** and **Radiance** – pre-calculation and simulations
* `numpy`, `scipy`, `matplotlib` – structural sizing (`src/structural/`)

## 📁 Repository Structure

```
opt-daylight-second-skin/
├── src/                  Python source code
│   └── structural/       structural sizing of the second skin (own README)
├── benchmarks/           Rhino and Grasshopper files, weather file, sensor grids
├── data/                 Simulation data of the four cases of the paper
│   ├── narrow_east/
│   ├── narrow_south/
│   ├── wide_east/
│   └── wide_south/
│       ├── precalc/      pre-calculation: one mean-illuminance file per element (mean over all 8760 hours)
│       ├── loop/         files exchanged between Python and Grasshopper in the optimization loop
│       ├── glazing/      reference case: fully glazed facade (existing state)
│       ├── perforated/   reference case: uniformly perforated second skin
│       ├── louvre/       reference case: fixed louvres, 9 variations (Supplementary Material, S1)
│       ├── random/       random layouts with the same number of voids as the final design (Supplementary Material, S2)
│       └── results/      output of the optimization runs
│           ├── design_run{r}.csv, udi_run{r}.csv   design and UDI chosen in each run
│           └── archive/  design, UDI, UDI low and UDI up of every iteration of every run
│   └── swap_test/        check of the sensitivity ranking: alternative designs and their results
└── results/              Final results and figures of the four cases
    ├── narrow_east/
    ├── narrow_south/
    ├── wide_east/
    ├── wide_south/
    └── structural/       figures of the structural sizing
```

### `src`

* `main.py` – runs everything: optimization runs, frequency map, final design, report
* `config.py` – all settings: case, file paths, grid size, optimization parameters, switches
* `precalc.py` – pre-calculation maps, noise threshold, coefficient of variation, initial design
* `beso.py` – sensitivities, filter, history averaging, BESO update, convergence check
* `grasshopper.py` – reading/writing CSV files, communication with Grasshopper, archive of every iteration
* `report.py` – figures and summary numbers of the paper (runs at the end of `main.py`, or on its own)
* `validate_runs.py` – independent check of the runs (see [Verification of the results](#-verification-of-the-results))
* `swap_test.py` – check of the sensitivity ranking with groups of elements (see [Check of the sensitivity ranking](#-check-of-the-sensitivity-ranking))
* `make_swap_tests.py` – writes the designs of the check of the sensitivity ranking from the saved runs
* `louvres_table.py` – fixed louvres: openness, daylight metrics and the variation chosen per case (see [Fixed louvres](#-fixed-louvres-supplementary-s1))
* `random_test.py` – comparison of the final design with random layouts of equal openness (see [Random layouts](#-random-layouts-supplementary-s2))
* `comparison_maps.py` – UDI maps and numbers of the fully glazed facade, the perforated second skin, the louvres and the optimized second skin
* `paper_figures.py` – figures that combine the four cases: convergence (Fig. 6) and random layouts (Fig. S1)
* `gh_components/` – GhPython components of Grasshopper that write the random layouts (`random_full.py`, `row_shuffle.py`)
* `structural/` – structural sizing of the second skin for wind load (see `src/structural/README.md`)

### `benchmarks`

* `shoebox.3dm` – Rhino model of the two rooms and their second skins
* `trial_sun_update_withcsv_simpleshoebox.gh` – Grasshopper definition: pre-calculation and optimization loop
* `ATHENS_0_8759.wea` – annual weather file of Athens (hours 0–8759)
* `sensors_narrow_precalc.csv`, `sensors_wide_precalc.csv` – x, y of every sensor of the work plane, in the order of the UDI files

## 🏠 Case Study

Two shoebox rooms in Athens, each with east and south orientation (four cases):

| Room | Size (W × D × H) | Elements | Grid (columns × rows) |
|---|---|---|---|
| Narrow-front | 3 × 6 × 3 m | 400 | 20 × 20 |
| Wide-front | 6 × 3 × 3 m | 800 | 40 × 20 |

* Second skin 25 cm in front of the glazing, elements of 15 × 15 × 12 cm. Void elements are square frames with a 5 mm wall and a 14 × 14 cm clear opening.
* Work plane at 0.75 m, sensor grid of 15 cm.
* UDI range 100–2000 lux, target mean UDI 80%.
* North angle in Grasshopper: south = 0°, east = 270°.

## 🚀 Execution Instructions

1. Open `benchmarks/shoebox.3dm` and `benchmarks/trial_sun_update_withcsv_simpleshoebox.gh`; set the room, the orientation (north angle) and the weather file.
2. Run the pre-calculation in Grasshopper: one mean-illuminance file per element (`average{e}_.csv`); the `HB Annual Average Values` component is used without `_hoys_`, so the mean is over all 8760 hours of the year. Ready pre-calculation data of the four cases are in `data/<case>/precalc/`.
3. In `src/config.py` set `ROOM` (`"narrow"` or `"wide"`), `ORIENTATION` (`"east"` or `"south"`) `BASE_DIR` is the `data` folder of the repository by default (change it only to run the cases from another folder). The grid size is set automatically from `ROOM`.
4. Start the Grasshopper loop.
5. Navigate to `/src` and run: `python main.py`

Test first with `R = 1` and `MAX_ITER = 3` in `config.py` to check that the loop closes correctly; with `TEST = True` the results are written to a separate `results_test` folder.

## 🔄 Communication with Grasshopper

Python and Grasshopper exchange CSV files in `data/<case>/loop/`. In every iteration:

1. Python writes the current design → `DESIGN_FILE` (`facade.csv`; 1 = solid, 0 = void, value e = element e)
2. Grasshopper reads it, runs Radiance and writes UDI, UDI low and UDI up of every sensor → `RESULTS_FILES` (`UDI_.csv`, `UDI_low_.csv`, `UDI_up_.csv`, or one combined file ordered by `RESULTS_ORDER`)
3. Optionally, Grasshopper writes **last** a small flag file → `DONE_FILE`
4. Python waits (for `DONE_FILE`, or until the result files stop changing), reads the three metrics, keeps a copy of the design and moves the result files to `results/archive/`, with the run and iteration in their names (`design_r{r}_k{k}.csv`, `UDI_r{r}_k{k}.csv`, `UDI_low_r{r}_k{k}.csv`, `UDI_up_r{r}_k{k}.csv`), so the next iteration starts clean.

File names may contain `{r}` (run number) and `{k}` (iteration number). Full paths are recommended, so that Python and Grasshopper read and write the same folder.

## 📐 Conventions

* **Element numbering:** column by column, each column from bottom to top, starting from 0 (`column = e // N_ROWS`, `row = e % N_ROWS`).
* **Design file layout:** one line, values separated by commas, value e = element e (numbering as above).
* **Sensors:** any order, as long as the pre-calculation and the optimization loop use the same sensor grid. The order of the Honeybee sensor grid may differ between rooms, so use the sensor coordinates (`benchmarks/sensors_*.csv`) when plotting maps outside Grasshopper.
* **Negative illuminance values** in the pre-calculation (Radiance noise) are kept on purpose.

## 📊 Output

`main.py` writes to `results/` inside the case folder. In this repository the raw output is in `data/<case>/results/` and the final results and figures in `results/<case>/`.

**`data/<case>/results/`**

* `design_run{r}.csv` – design chosen in each run
* `udi_run{r}.csv` – UDI of every sensor for the design chosen in each run
* `archive/` – design and UDI, UDI low, UDI up of every sensor for every iteration of every run

**`results/<case>/`**

* `log.csv` – phase, mean UDI, standard deviation of UDI, number of solid elements and simulation time per iteration
* `runs_summary.csv` – one line per run: iterations, target met, start of phase 2, chosen iteration, mean and standard deviation of UDI, solid elements
* `frequency_map.csv` – share of runs in which each element is void
* `final_design.csv` – final design
* `final_evaluation.csv`, `udi_final.csv` – simulation of the final design
* `comparison.csv` – fully glazed, perforated, louvres and optimized second skin (`comparison_maps.py`)
* `random_layouts.csv` – one line per random layout (`random_test.py`)
* `convergence`, `frequency_and_uncertainty`, `udi_maps_comparison` (`.png` / `.pdf`) – figures of the paper

**`results/`**

* `louvres.csv` – the 36 louvre variations, the chosen one per case marked (`louvres_table.py`)
* `random_test.csv`, `random_test.txt` – final design against the random layouts, one line per case (`random_test.py`)
* `convergence_all`, `random_layouts` (`.png` / `.pdf`) – figures of the four cases together (`paper_figures.py`)
* `report.txt` – numbers for the paper

## ✅ Verification of the results

The results can be checked without Rhino, Grasshopper or Radiance. `src/validate_runs.py` uses only the saved files (`data/<case>/precalc/` and `data/<case>/results/archive/`) and the equations of the paper (sensor weights, sensitivities, filter, history averaging, update rule). For every iteration of every run it recomputes which elements should be opened or closed, compares them with the saved design of the next iteration, and checks the conditions of the update rule (phase 1: exchanges only while the solid has a higher sensitivity than the void; phase 2: removed solids with positive and restored voids with negative sensitivity).

From the root of the repository:

```
python src/validate_runs.py
```

Expected output:

```
narrow_east:  21 runs, 1185 iterations, same elements as the paper's equations: 1185/1185, update conditions satisfied: 1185/1185
narrow_south: 21 runs, 1093 iterations, same elements as the paper's equations: 1093/1093, update conditions satisfied: 1093/1093
wide_east:    21 runs,  777 iterations, same elements as the paper's equations:  777/777,  update conditions satisfied:  777/777
wide_south:   21 runs,  767 iterations, same elements as the paper's equations:  767/767,  update conditions satisfied:  767/767
```

If the archive contains the loop sensor coordinates (`sensors_r{r}.csv`, written by `grasshopper.py`), the results of that run are first put in the sensor order of the pre-runs, as `main.py` did during the run (in `narrow_south` the loop model lists the sensors rotated by 180° with respect to the pre-run model).

One case: `python src/validate_runs.py narrow_east`. Other folders: `python src/validate_runs.py --name <case> --precalc <folder> --archive <folder>`.

## 🔀 Check of the sensitivity ranking

The sensitivities are not analytical derivatives, so their ranking was also checked directly. The effect of a single element on $\sigma_{UDI}$ (about 0.1–0.2) is of the same size as the simulation noise (about 0.1, from the first iteration of the 21 runs, where all runs have the same design), so the check uses groups of elements.

For each case, one iteration of phase 1 and one of phase 2 of run 1 were taken. The update chosen by the sensitivities (already simulated: iteration k+1) is compared with three alternatives that change the same number of elements, simulated once with the settings of the optimization:

* **reversed** – the solids that the sensitivities rank last are opened and the voids that they rank first are restored (the opposite of the algorithm's choice)
* **random1**, **random2** – random solids are opened and random voids are restored

Files: `data/swap_test/manifest.csv` (case, file, phase, run, iteration, alternative), `data/swap_test/<case>/test_XX.csv` (designs) and `UDI_tN.csv`, `UDI_low_tN.csv`, `UDI_up_tN.csv` (results).

The designs of the alternatives are written by `src/make_swap_tests.py` (e.g. `python src/make_swap_tests.py narrow_south 10 26`): it recomputes the sensitivities from the saved runs, checks that they give the update of the algorithm, and writes `test_01.csv` … `test_06.csv` and the lines of the case in `manifest.csv`. From the root of the repository:

```
python src/swap_test.py
```

Result (change after the update):

| Case | Phase 1: mean UDI, sensitivities / random / reversed | Phase 2: σ UDI, sensitivities / random / reversed |
|---|---|---|
| narrow_east | +2.63 / +1.88, +1.23 / +0.01 | −0.34 / −0.38, −0.23 / −0.19 |
| narrow_south | +1.67 / +1.77, +2.08 / +0.26 | −0.25 / −0.28, −0.34 / −0.16 |
| wide_east | +6.10 / +3.58, +3.82 / −2.13 | −0.64 / −0.56, −0.29 / −0.09 |
| wide_south | +7.44 / +4.04, +5.10 / −0.62 | −0.35 / −0.21, −0.30 / −0.09 |

The reversed choice gives the smallest change in both quantities of the table (phase 1 mean UDI, phase 2 $\sigma_{UDI}$) in all four cases. In phase 1 $\sigma_{UDI}$, which phase 1 does not target, narrow_south is the exception: all three alternatives, the reversed one included, reduced it more than the sensitivities (reversed −0.54, random −0.61 and −1.19, against −0.44). Over the 12 comparisons (4 cases × 3 alternatives), the sensitivities gave the larger change in phase 1 mean UDI in 10, in phase 1 $\sigma_{UDI}$ in 9 and in phase 2 $\sigma_{UDI}$ in 9. The choice of the sensitivities is the best in wide_east and wide_south in both phases, and in narrow_east in phase 1; in narrow_east phase 2 one random choice reduced $\sigma_{UDI}$ slightly more (−0.38 against −0.34), and in narrow_south (iterations 10 and 26 of run 1) both random choices gave slightly larger changes than the sensitivities in both phases.

## 🪟 Fixed louvres (Supplementary S1)

Fixed louvres are the reference passive solution. They were not chosen by hand: 9 variations per case were simulated in Grasshopper (Colibri) with the same sensors, occupied hours and Radiance settings as the second skin, and one variation per case is chosen with the rule of the optimization (minimum $\sigma_{UDI}$ among the variations with mean UDI ≥ 80%).

* Blades: vertical on the east facades, horizontal on the south facades; depth $d$ = 12 cm, thickness $t$ = 2 cm, 25 cm in front of the glazing.
* Files: `data/<case>/louvre/UDIdistance{i}_slope{j}_.csv` (and `UDI_low…`, `UDI_up…`, `ASE…`); `i` = 0, 1, 2 → spacing $s$ = 8, 12, 24 cm ($d/s$ = 1.5, 1.0, 0.5); `j` = 0, 1, 2 → slope 0°, 30°, 45°.
* Openness (Eq. S1): $O_p = \max\left(0,\ 1 - (d \sin\alpha + t \cos\alpha)/s\right)$.

From the root of the repository:

```
python src/louvres_table.py
```

Chosen variations (Tables S1 and S2 of the Supplementary Material; Table 4 of the paper):

| Case | Blades | $d/s$ | Slope | Openness | Mean UDI | $\sigma_{UDI}$ |
|---|---|---|---|---|---|---|
| wide_east | vertical | 1.5 | 30° | 3.3% | 89.9% | 3.4 |
| wide_south | horizontal | 1.0 | 45° | 17.5% | 93.0% | 0.9 |
| narrow_east | vertical | 1.5 | 0° | 75.0% | 86.7% | 4.2 |
| narrow_south | horizontal | 1.5 | 0° | 75.0% | 91.0% | 2.0 |

## 🎲 Random layouts (Supplementary S2)

Does the final design work because of where its voids are, or only because of how many there are? For every case, 99 random layouts with the same number of voids as the final design were simulated (seeds 1–99), with the same model, sensors, weather file, occupied hours and Radiance settings.

* Grasshopper: the GhPython component `src/gh_components/random_full.py` (inputs `seed`, `path` = the final design, `out_dir`) shuffles all elements of the final design and writes `design_s{seed}.csv`; Colibri runs the seeds 1–99 and Grasshopper writes `{seed}UDI_.csv`, `{seed}UDI_low_.csv`, `{seed}UDI_up_.csv` to `data/<case>/random/`. `row_shuffle.py` shuffles only within each row (same number of voids per row as the final design).
* Main statistic, declared before the simulations: $\sigma_{UDI}$. $k$ = random layouts with $\sigma_{UDI}$ ≤ that of the final design (ties count against it), $p = (k+1)/(N+1)$, $Z$ = (mean $\sigma_{UDI}$ of the random layouts − $\sigma_{UDI}$ of the final design) / their standard deviation. The other metrics are reported descriptively.

From the root of the repository:

```
python src/random_test.py
```

Expected output (Table S3 of the Supplementary Material):

| Case | Voids | $k$ | $p$ | $Z$ | Random layouts reaching the final design in mean UDI, below 100 lx and lowest sensor |
|---|---|---|---|---|---|
| wide_east | 219 | 8 | 0.09 | 1.28 | 0 / 99 |
| wide_south | 201 | 4 | 0.05 | 1.44 | 0 / 99 |
| narrow_east | 239 | 0 | 0.01 | 10.16 | 0 / 99 |
| narrow_south | 220 | 0 | 0.01 | 6.43 | 0 / 99 (lowest sensor: 1 / 99) |

## 🗺️ Comparison maps

`src/comparison_maps.py` draws, for every case, the fully glazed facade (G), the perforated second skin (P), the chosen louvres (L) and the optimized second skin (O): facade, UDI, UDI below 100 lx and above 2000 lx, with the glazing at the bottom edge of every map.

```
python src/comparison_maps.py              (all cases)
python src/comparison_maps.py narrow_east  (one case)
```

The results of the optimized skin are in the sensor order of the pre-runs (`grasshopper.py`); the files of G, P and L come straight from Grasshopper, in the sensor order of their own model, which in the narrow-front room is rotated by 180° with respect to the pre-run model. The script puts every facade in the order of the pre-runs (as it is or rotated by 180°, whichever agrees with the light of the optimized skin) and prints the scores of both orientations.

## 📑 Scripts and the paper

| Paper | Script | Output |
|---|---|---|
| Table 3, Figs. 7–8 | `main.py` → `report.py` | `results/<case>/report.txt`, `frequency_and_uncertainty` |
| Fig. 6 | `paper_figures.py` | `results/convergence_all` |
| Table 4, Figs. 9–12 | `comparison_maps.py` | `results/<case>/comparison.csv`, `udi_maps_comparison` |
| Section 3.2 (sensitivity ranking) | `swap_test.py` | printed |
| Supplementary Tables S1, S2 | `louvres_table.py` | `results/louvres.csv` |
| Supplementary Table S3 | `random_test.py` | `results/random_test.csv`, `random_test.txt` |
| Supplementary Fig. S1 | `paper_figures.py` (after `random_test.py` and `louvres_table.py`) | `results/random_layouts` |
| Verification of the runs | `validate_runs.py` | printed |

## 🧱 Structural Sizing

`src/structural/` sizes the printed second skin of the final design for wind load (EN 1991-1-4), without changing the daylight layout. Settings, model and execution are described in `src/structural/README.md`; figures are in `results/structural/`.

## 👥 Authors

Dimitrios N. Gonidakis, Nikos D. Lagaros
VELTION – Research Group of Prof. Nikos Lagaros, National Technical University of Athens
