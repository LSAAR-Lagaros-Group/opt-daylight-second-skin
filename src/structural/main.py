"""
Structural sizing of a T.O.DAY second skin under wind.
Variables per solid element: depth and face thickness. Frames stay as they are.

Run:  python main.py      (then python export_3d.py for the 3D model)
Settings: config.py
"""

import os
import numpy as np
import config
import wind
import geometry
import plate_fe
import optimize
import sizing
import results


def main():
    out = results.make_output_folder()

    # 1. wind
    w_char, w_design = wind.design_pressures()
    print(f"wind: characteristic {w_char / 1000:.2f} kN/m2, design {w_design / 1000:.2f} kN/m2")

    # 2. geometry from T.O.DAY
    layout = geometry.read_layout(config.LAYOUT_CSV)
    mesh = geometry.Mesh(layout)
    print(f"skin {mesh.width:.2f} x {mesh.height:.2f} m, {mesh.n_cell_rows} x {mesh.n_cell_cols} cells, "
          f"{mesh.n_solids} solid, {layout.size - mesh.n_solids} frames, "
          f"{len(mesh.anchor_nodes)} anchors")

    model = plate_fe.PlateModel(mesh, w_design)

    # 3. starting design: all solids at THICKNESS_START and SHELL_START
    depth0 = np.full(mesh.n_solids, config.THICKNESS_START)
    shell0 = np.full(mesh.n_solids, config.SHELL_START)
    u0, K0 = model.solve(depth0, shell0)
    results.check(model, depth0, shell0, u0, K0,
                  f"uniform: depth {config.THICKNESS_START * 100:.0f} cm, faces {config.SHELL_START * 1000:.0f} mm")

    # 4. optimization
    if config.DESIGN_MODE == "ribs":
        depth, shell, history = sizing.ribs_design(model)
        label = f"ribs: one face thickness ({shell[0] * 1000:.1f} mm), depth per element"
    elif config.DESIGN_MODE == "lightest":
        depth, shell, history = sizing.lightest_passing_design(model)
        label = "lightest design (depth and faces per element)"
    else:
        v_max = config.VOLUME_RATIO * optimize.printed_volume(depth0, shell0)
        depth, shell, history = optimize.run(model, v_max, depth0, shell0)
        label = "stiffest design for the given plastic"

    u, K = model.solve(depth, shell)
    stresses, reactions = results.check(model, depth, shell, u, K, label)

    # 5. export
    results.save_design_csv(mesh, depth, shell, out)
    results.save_reactions_csv(reactions, os.path.join(out, "anchor_forces.csv"))
    results.plot_maps(model, depth, shell, u, stresses, reactions, os.path.join(out, "maps.png"))
    results.plot_history(history, os.path.join(out, "convergence.png"))
    print(f"\nresults written to '{out}/'")


if __name__ == "__main__":
    main()
