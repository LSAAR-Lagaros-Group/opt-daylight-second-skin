# 🏗 T.O.DAY – Topology Optimization for Daylight

**Research Focus:** Daylight Topology Optimization & Computational Design

## 📋 Project Overview

T.O.DAY is a design tool for the daylight remediation of rooms behind glass façades. A second skin of small 3D-printed elements is placed in front of the glazing, and the tool decides which elements stay solid and which become void.

- **Design variables:** state of each element of the second skin, $x_e \in \{0,1\}$ (1 = solid, 0 = void).
- **Objective function:** minimize the standard deviation of Useful Daylight Illuminance (UDI) over the work plane (uniformity).
- **Constraints:** mean UDI over the work plane ≥ target value; elements of the perimeter frame (optional) always solid.
- **Algorithm:** bi-directional evolutionary structural optimization (BESO) logic.
  - Sensitivities combine a pre-calculated illuminance map of each element with the current under-/over-lit state of each sensor.
  - Sensitivities are filtered over neighbouring elements and averaged with the previous iteration.
  - The optimization is repeated several times; the final design keeps void the elements that were void in most runs (frequency map).
- **Solver:** Radiance (annual simulation through Honeybee in Grasshopper), used as a black box.

Related publication:

> Gonidakis, D. N., Lagaros, N. D. *Topology Optimization for Daylight Remediation: A Second-Skin Retrofitting Approach for Glass Facades.* Building and Environment (in preparation).

## ⚙️ Requirements

* **Python 3** (standard library only)
* **Rhino + Grasshopper** with **Ladybug Tools / Honeybee** and **Radiance**

## 📁 Repository Structure

```
opt-daylight-second-skin/
├── src/            Python source code
│   └── structural/ structural sizing of the printed second skin for wind (see src/structural/README.md)
├── benchmarks/     Rhino and Grasshopper files, weather file, sensor grids
├── data/           Simulation data of the four cases of the paper
│   ├── narrow_east/
│   ├── narrow_south/
│   ├── wide_east/
│   └── wide_south/
│       ├── precalc/      pre-calculation: one mean-illuminance file per element
│       ├── loop/         files exchanged between Python and Grasshopper in the optimization loop
│       ├── glazing/      reference case: fully glazed façade (existing state)
│       └── perforated/   reference case: uniformly perforated second skin
└── results/        Final results of the four cases (same sub-folders)
```

### `src`

* `main.py` – runs everything: optimization runs, frequency map, final design
* `config.py` – all settings: grid size, file paths, optimization parameters, switches
* `precalc.py` – pre-calculation maps, noise threshold, coefficient of variation, initial design
* `beso.py` – sensitivities, filter, history averaging, BESO update, convergence check
* `grasshopper.py` – reading/writing CSV files and communication with Grasshopper
* `structural/` – structural sizing of the second skin (separate tool, see below)

### `benchmarks`

* `shoebox.3dm` – Rhino model of the two rooms and their second skins
* `trial_sun_update_withcsv_simpleshowbox.gh` – Grasshopper definition: pre-calculation and optimization loop
* `ATHENS_0_8759.wea` – annual weather file of Athens (hours 0–8759)
* `sensors_narrow_precalc.csv`, `sensors_wide_precalc.csv` – x, y of every sensor of the work plane, in the order of the UDI files

## 🏠 Case Study

Two shoebox rooms in Athens, each with east and south orientation (four cases):

| Room | Size (W × D × H) | Elements | Grid (columns × rows) |
|---|---|---|---|
| Narrow-front | 3 × 6 × 3 m | 400 | 20 × 20 |
| Wide-front | 6 × 3 × 3 m | 800 | 40 × 20 |

* Second skin 25 cm in front of the glazing, elements of 15 × 15 cm.
* Work plane at 0.75 m, sensor grid of 15 cm.
* UDI range 100–2000 lux.
* North angle in Grasshopper: south = `TODO`, east = `TODO`.

## 🚀 Execution Instructions

1. Open `benchmarks/shoebox.3dm` and `benchmarks/trial_sun_update_withcsv_simpleshowbox.gh`; set the room, the orientation (north angle) and the weather file.
2. Run the pre-calculation in Grasshopper: one mean-illuminance file per element (e.g. `average{e}_.csv`). Ready pre-calculation data of the four cases are in `data/<case>/precalc/`.
3. Set the paths and parameters in `src/config.py` (`N_COLS = 20` for the narrow-front room, `40` for the wide-front room).
4. Start the Grasshopper loop.
5. Navigate to `/src` and run: `python main.py`

Test first with `R = 1` and `MAX_ITER = 3` to check that the loop closes correctly.

## 🔄 Communication with Grasshopper

Python and Grasshopper exchange CSV files. In every iteration:

1. Python writes the current design → `DESIGN_FILE` (one line, 1 = solid, 0 = void, value e = element e)
2. Grasshopper reads it, runs Radiance and writes one file with UDI, UDI low and UDI up → `RESULTS_FILE` (order set by `RESULTS_ORDER`; three lines, three columns, or one list)
3. Optionally, Grasshopper writes **last** a small flag file → `DONE_FILE`
4. Python waits (for `DONE_FILE`, or until the results file stops changing), reads the three metrics and continues.

File names may contain `{r}` (run number) and `{k}` (iteration number), so every iteration has its own files. Full paths are recommended, so that Python and Grasshopper read and write the same folder.

## 📐 Conventions

* **Element numbering:** column by column, each column from bottom to top, starting from 0 (`column = e // N_ROWS`, `row = e % N_ROWS`).
* **Design file layout:** each line is one column of the façade, from bottom to top.
* **Sensors:** any order, as long as the pre-calculation and the optimization loop use the same sensor grid. The order of the Honeybee sensor grid may differ between rooms, so use the sensor coordinates (`benchmarks/sensors_*.csv`) when plotting maps outside Grasshopper.
* **Negative illuminance values** in the pre-calculation (Radiance noise) are kept on purpose.

## 📊 Output (folder `results/<case>`)

* `design_run{r}.csv` – design of each run
* `udi_run{r}.csv` – UDI of every sensor for the design chosen in each run
* `frequency_map.csv` – share of runs in which each element is void
* `final_design.csv` – final design
* `log.csv` – phase, mean UDI, standard deviation of UDI, number of solid elements and simulation time per iteration
* `runs_summary.csv` – one line per run: iterations, target met, chosen iteration, mean and standard deviation of UDI
* `final_evaluation.csv`, `udi_final.csv` – simulation of the final design

## 🧱 Structural Sizing (`src/structural/`)

The folder `src/structural/` takes `results/<case>/final_design.csv` and sizes the 3D-printed second skin for wind load (EN 1991-1-4, PETG, printed faces with infill, anchors to the slabs and columns). The daylight layout is not changed: solid elements stay solid and frames stay frames; only the depth of the skin and the thickness of the printed faces change. Two modes: depth ribs per element, or one continuous wavy skin. Work in progress; details in [`src/structural/README.md`](src/structural/README.md).

## 👥 Authors

Dimitrios N. Gonidakis, Nikos D. Lagaros
VELTION – Research Group of Prof. Nikos Lagaros, National Technical University of Athens
