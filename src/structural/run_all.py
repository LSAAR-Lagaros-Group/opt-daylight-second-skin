"""
Runs the structural sizing and the 3D export for all four T.O.DAY cases,
one after the other, each in output/ribs/<case>/, and writes output/ribs/summary.csv.

Run:  python run_all.py
"""

import os
import numpy as np
import config
import wind
import geometry
import plate_fe
import results
import main
import export_3d

# (name, layout file, settings that differ from config.py for this case; empty = same for all)
CASES = [
    ("wide_east", config.layout_path("wide_east"), {}),
    ("wide_south", config.layout_path("wide_south"), {}),
    ("narrow_east", config.layout_path("narrow_east"), {}),
    ("narrow_south", config.layout_path("narrow_south"), {}),
]


def read_csv_grid(path):
    return np.loadtxt(path, delimiter=",")


def summary_line(name):
    """Reads the results of one case back and checks them again for the summary."""
    folder = config.OUTPUT_FOLDER
    layout = geometry.read_layout(config.LAYOUT_CSV)
    mesh = geometry.Mesh(layout)
    _, w_design = wind.design_pressures()
    model = plate_fe.PlateModel(mesh, w_design)

    depth_grid = export_3d.read_thickness(mesh)                 # row 0 = bottom, metres
    shell_csv = read_csv_grid(os.path.join(folder, "shell_mm.csv")) / 1000
    shell_grid = shell_csv.T if config.LAYOUT_FORMAT == "today" else np.flipud(shell_csv)

    depth = np.array([depth_grid[r, c] for (r, c) in mesh.solid_cells])
    shell = np.array([shell_grid[r, c] for (r, c) in mesh.solid_cells])
    u, K = model.solve(depth, shell)
    stress_ok, defl_ok, s_max, w_sls, w_lim, _, reactions = results.check_values(model, depth, shell, u, K)
    mass = results.printed_mass(mesh, depth, shell)
    r_max = max(abs(r[2]) for r in reactions)
    return (f"{name},{mesh.width:.2f}x{mesh.height:.2f},{mesh.n_solids},{mass:.0f},"
            f"{mass / (mesh.width * mesh.height):.1f},{w_sls * 1000:.1f},{s_max / 1e6:.2f},"
            f"{r_max / 1000:.2f},{'yes' if (stress_ok and defl_ok) else 'no'}")


def run_all():
    lines = ["case,size_m,solid_cells,mass_kg,kg_per_m2,deflection_SLS_mm,stress_ULS_MPa,"
             "max_anchor_kN,passes"]
    defaults = {"FRAME_WALL": config.FRAME_WALL, "ANCHOR_SIDES": config.ANCHOR_SIDES}
    for name, csv, settings in CASES:
        print("\n" + "=" * 70 + f"\n{name}  {settings}\n" + "=" * 70)
        for key, value in defaults.items():
            setattr(config, key, value)
        for key, value in settings.items():
            setattr(config, key, value)
        config.LAYOUT_CSV = csv
        config.OUTPUT_FOLDER = config.output_path("ribs", name)
        main.main()
        export_3d.main()
        lines.append(summary_line(name))

    summary = config.output_path("ribs", "summary.csv")
    with open(summary, "w") as f:
        f.write("\n".join(lines) + "\n")
    print("\n" + "\n".join(lines))


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:                       # e.g. python run_all.py wide_east
        CASES[:] = [c for c in CASES if c[0] in sys.argv[1:]]
    run_all()
