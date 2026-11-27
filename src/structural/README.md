# 🧱 Structural sizing of the second skin

**Research Focus:** Wind design of the 3D-printed second skin produced by T.O.DAY

## 📋 Overview

This folder takes the final 0/1 design of T.O.DAY (`results/<case>/final_design.csv` at the root of the repository) and sizes the printed second skin for wind load. The daylight layout is not changed: solid elements stay solid and frame (void) elements stay frames; only the **depth** of the skin and the **face thickness** of the printed sections change.

- **Model:** Mindlin–Reissner plate (4-node elements, 3 DOF per node) in bending under out-of-plane wind pressure; self-weight neglected in bending.
- **Printed section:**
  - solid element = sandwich of two printed faces (thickness $s$) with 10% diamond infill in between (infill stiffness ∝ density$^{1.5}$);
  - frame element = printed frame, 1 cm wide seen from the front, opening 13 × 13 cm.
- **Material:** PETG ($E$ = 2.0 GPa, $\nu$ = 0.38, strength 40 MPa, material factor 2.5, density 1270 kg/m³).
- **Wind (worst case):** EN 1991-1-4, $v_{b,0}$ = 33 m/s, terrain category 0, height 100 m, $c_{pe}$ = −1.4, $c_{pi}$ = +0.2, load factor 1.5.
- **Anchors:** pinned ($w$ = 0) every 30 cm along the top and bottom slab and the two side columns.
- **Checks:** bending stress at ULS ≤ 16 MPa; deflection at SLS ≤ span/150; anchor forces for the anchor detail.
- **Optimization:** Optimality Criteria (OC) with a sensitivity filter, then sizing (bisection) to the thinnest faces that pass the checks.

Two design modes:

| Mode | Script | Design variables |
|---|---|---|
| Ribs | `main.py`, `run_all.py` | depth of every solid element (4–20 cm), one face thickness for the whole skin; frames keep a fixed depth |
| Wavy skin | `main_smooth.py` | one continuous depth field (8–25 cm, mean 15 cm) at the nodes of the 15 cm grid, smoothed by a cone filter (radius 45 cm); solids and frames both follow it |

In both modes the thick and thin areas come from the wind and the anchors; no pattern is imposed.

> ⚠️ Work in progress. The infill stiffness and the long-term behaviour of PETG (creep, UV) are not yet calibrated with tests. In the wavy mode the frames become deeper than in T.O.DAY, so the final geometry must be checked again for daylight in Radiance.

## ⚙️ Requirements

* **Python 3** with `numpy`, `scipy`, `matplotlib`

## 📁 Files

* `config.py` – all settings: case, paths, geometry, printing (faces, infill), material, wind, anchors, optimizer
* `wind.py` – wind pressure from EN 1991-1-4 (`python wind.py` prints the values)
* `geometry.py` – reads `final_design.csv`, builds the mesh, the solid cells and the anchors
* `sections.py` – stiffness of the printed sections (sandwich solid, frame)
* `plate_fe.py` – plate finite elements: stiffness, load, solve, reactions, stresses
* `optimize.py` – OC update of depth and face thickness, sensitivity filter
* `sizing.py` – sizing so that the skin passes the checks (ribs mode)
* `results.py` – checks, CSV export, figures (ribs mode)
* `export_3d.py` – 3D model (OBJ + MTL) of the ribs design
* `main.py` – ribs mode, one case
* `run_all.py` – ribs mode, all four cases
* `smooth.py` – wavy skin: depth field, filter, OC, sizing
* `main_smooth.py` – wavy skin: run, figures, CSV and 3D export

## 🚀 Execution Instructions

The scripts read the layouts directly from `results/<case>/final_design.csv` (two levels up from this folder), so the T.O.DAY results must be in place (folders `wide_east`, `wide_south`, `narrow_east`, `narrow_south`).

```
python src/structural/run_all.py                  # ribs, all four cases
python src/structural/run_all.py wide_east        # ribs, one case
python src/structural/main_smooth.py all          # wavy skin, all four cases
python src/structural/main_smooth.py wide_south   # wavy skin, one case
python src/structural/main.py                     # ribs, the case set in config.py (CASE)
```

A wavy-skin case takes a few minutes (about 3 minutes for a narrow room, longer for a wide room).

## 📊 Output (folder `src/structural/output/`)

`output/ribs/<case>/`

* `depth_cm.csv` – depth of every element (cm), same grid as `final_design.csv`
* `shell_mm.csv` – face thickness of every solid element (mm)
* `anchor_forces.csv` – force at each anchor (kN, design wind)
* `maps.png`, `convergence.png` – figures
* `skin_optimised.obj/.mtl` – 3D model

`output/smooth/<case>/`

* `depth_grid_cm.csv` – depth at the nodes of the 15 cm grid (cm), rows from the bottom; for a NURBS surface in Grasshopper (front and back at ±depth/2)
* `maps.png` – depth, deflection, stress
* `skin_optimised.obj/.mtl` – 3D model

`output/ribs/summary.csv`, `output/smooth/summary.csv` – one line per case: faces, depth, mass, deflection, stress, maximum anchor force, pass/fail.

## 📐 Conventions

* Coordinates of the 3D model: x = width, z = height, y = depth (towards the building); the skin is centred on y = 0, so the relief shows on both sides.
* Units in the code: metres, Newtons, Pascals.

## 👥 Authors

Dimitrios N. Gonidakis, Nikos D. Lagaros
VELTION – Research Group of Prof. Nikos Lagaros, National Technical University of Athens
