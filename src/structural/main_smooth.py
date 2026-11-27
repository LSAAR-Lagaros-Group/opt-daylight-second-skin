"""
Smooth (wavy) skin: one continuous depth field, sized for the wind. See smooth.py.

Run:  python main_smooth.py              (the case in config.py, CASE)
      python main_smooth.py wide_east    (one of the four cases)
      python main_smooth.py all          (all four)
"""

import os
import sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import config
import wind
import geometry
import plate_fe
import smooth
import export_3d

CASES = ["wide_east", "wide_south", "narrow_east", "narrow_south"]


def save_grid_csv(grid, path):
    """Depth at the grid nodes (cm). Rows = grid rows from the BOTTOM, columns = left to right.
    Use it in Grasshopper: one point per value at (column x 15 cm, row x 15 cm), then a surface."""
    with open(path, "w") as f:
        for row in grid:
            f.write(",".join(f"{v * 100:.2f}" for v in row) + "\n")


def bilinear(grid, x, z):
    cell = config.CELL_SIZE
    ny, nx = grid.shape
    gx = min(max(x / cell, 0), nx - 1 - 1e-9)
    gz = min(max(z / cell, 0), ny - 1 - 1e-9)
    i, j = int(gx), int(gz)
    fx, fz = gx - i, gz - j
    return ((1 - fx) * (1 - fz) * grid[j, i] + fx * (1 - fz) * grid[j, i + 1]
            + (1 - fx) * fz * grid[j + 1, i] + fx * fz * grid[j + 1, i + 1])


def add_hexa(obj, grid, x0, x1, z0, z1, material):
    """A box whose front and back follow the wavy surface (centred on y = 0)."""
    start = len(obj.vertices) + 1
    for z in (z0, z1):
        for side in (-1, 1):
            for x in (x0, x1):
                t = bilinear(grid, x, z)
                obj.vertices.append((x, side * t / 2, z))
    v = [start + i for i in range(8)]
    faces = [(v[0], v[2], v[3], v[1]), (v[4], v[5], v[7], v[6]), (v[0], v[1], v[5], v[4]),
             (v[2], v[6], v[7], v[3]), (v[0], v[4], v[6], v[2]), (v[1], v[3], v[7], v[5])]
    obj.groups.setdefault(material, []).extend(faces)


def export_obj(mesh, grid, folder):
    obj = export_3d.ObjWriter()
    a = config.CELL_SIZE
    w = config.FRAME_WALL
    pieces = 4                                   # each solid cell drawn as 4 x 4 pieces (smooth look)
    for r in range(mesh.n_cell_rows):
        for c in range(mesh.n_cell_cols):
            x0, z0 = c * a, r * a
            if mesh.cell_is_solid[r, c]:
                for p in range(pieces):
                    for q in range(pieces):
                        xa, xb = x0 + p * a / pieces, x0 + (p + 1) * a / pieces
                        za, zb = z0 + q * a / pieces, z0 + (q + 1) * a / pieces
                        t = bilinear(grid, (xa + xb) / 2, (za + zb) / 2)
                        add_hexa(obj, grid, xa, xb, za, zb, export_3d.depth_class(min(t, 0.2)))
            else:
                add_hexa(obj, grid, x0, x0 + a, z0, z0 + w, "frame")
                add_hexa(obj, grid, x0, x0 + a, z0 + a - w, z0 + a, "frame")
                add_hexa(obj, grid, x0, x0 + w, z0 + w, z0 + a - w, "frame")
                add_hexa(obj, grid, x0 + a - w, x0 + a, z0 + w, z0 + a - w, "frame")
    for n in mesh.anchor_nodes:
        x, z = mesh.node_xy(n)
        if z == 0:
            obj.add_box(x - 0.02, x + 0.02, -0.02, 0.02, -0.06, 0.0, "anchor")
        elif abs(z - mesh.height) < 1e-9:
            obj.add_box(x - 0.02, x + 0.02, -0.02, 0.02, z, z + 0.06, "anchor")
        elif x == 0:
            obj.add_box(-0.06, 0.0, -0.02, 0.02, z - 0.02, z + 0.02, "anchor")
        else:
            obj.add_box(x, x + 0.06, -0.02, 0.02, z - 0.02, z + 0.02, "anchor")
    colours = {name: rgb for (_, _, name, rgb) in export_3d.DEPTH_CLASSES}
    colours["frame"] = export_3d.FRAME_COLOUR
    colours["anchor"] = export_3d.ANCHOR_COLOUR
    obj.write(os.path.join(folder, "skin_optimised.obj"), os.path.join(folder, "skin_optimised.mtl"), colours)


def plot(mesh, skin, x, u, stresses, folder):
    extent = [0, mesh.width, 0, mesh.height]
    fig, axes = plt.subplots(3, 1, figsize=(9, 12))
    grid = skin.grid_depths(x) * 100
    im = axes[0].imshow(grid, origin="lower", extent=extent, cmap="viridis", interpolation="bilinear",
                        vmin=config.DEPTH_MIN * 100, vmax=config.DEPTH_MAX * 100)
    axes[0].contour(np.where(mesh.cell_is_solid, 1, 0), levels=[0.5], colors="white", linewidths=0.8,
                    extent=extent, origin="lower")
    fig.colorbar(im, ax=axes[0], label="depth of the skin (cm)")
    axes[0].set_title("Smooth depth (white lines: edges of the frame areas)")
    w = np.abs(u[0::3]).reshape(mesh.nely + 1, mesh.nelx + 1) * 1000
    im = axes[1].imshow(w, origin="lower", extent=extent, cmap="magma_r")
    fig.colorbar(im, ax=axes[1], label="|w| (mm), design wind")
    axes[1].set_title("Deflection")
    im = axes[2].imshow(stresses.reshape(mesh.nely, mesh.nelx) / 1e6, origin="lower", extent=extent,
                        cmap="inferno_r")
    fig.colorbar(im, ax=axes[2], label="von Mises stress (MPa), design wind")
    axes[2].set_title("Bending stress")
    for ax in axes:
        ax.set_xlabel("width (m)")
        ax.set_ylabel("height (m)")
    fig.tight_layout()
    fig.savefig(os.path.join(folder, "maps.png"), dpi=150)
    plt.close(fig)


def run_case(name=None):
    if name is None:
        name = config.CASE
    config.LAYOUT_CSV = config.layout_path(name)
    config.OUTPUT_FOLDER = config.output_path("smooth", name)
    folder = config.OUTPUT_FOLDER
    os.makedirs(folder, exist_ok=True)

    _, w_design = wind.design_pressures()
    mesh = geometry.Mesh(geometry.read_layout(config.LAYOUT_CSV))
    model = plate_fe.PlateModel(mesh, w_design)
    skin = smooth.SmoothSkin(model)
    print(f"\n=== {name or config.LAYOUT_CSV}: {mesh.width:.0f} x {mesh.height:.0f} m, "
          f"{len(mesh.anchor_nodes)} anchors ===")

    x, s, mean, history = skin.size()
    ok, w_sls, stress, u, K, t = skin.check(x, s)
    mass = skin.volume(t, s) * config.DENSITY
    R = K @ u - model.F
    r_max = max(abs(R[3 * n]) for n in mesh.anchor_nodes)
    grid = skin.grid_depths(x)

    print(f"faces {s * 1000:.1f} mm, mean depth {mean * 100:.1f} cm, depth {grid.min() * 100:.1f}-{grid.max() * 100:.1f} cm")
    print(f"mass {mass:.0f} kg ({mass / (mesh.width * mesh.height):.1f} kg/m2), deflection {w_sls * 1000:.1f} mm, "
          f"stress {stress / 1e6:.2f} MPa, max anchor {r_max / 1000:.2f} kN -> {'PASSES' if ok else 'FAILS'}")

    save_grid_csv(grid, os.path.join(folder, "depth_grid_cm.csv"))
    plot(mesh, skin, x, u, skin.stresses(t, u), folder)
    export_obj(mesh, grid, folder)
    return (f"{name},{s * 1000:.1f},{mean * 100:.1f},{grid.min() * 100:.1f},{grid.max() * 100:.1f},"
            f"{mass:.0f},{mass / (mesh.width * mesh.height):.1f},{w_sls * 1000:.1f},{stress / 1e6:.2f},"
            f"{r_max / 1000:.2f},{'yes' if ok else 'no'}")


if __name__ == "__main__":
    args = sys.argv[1:]
    if not args:
        run_case()
    else:
        names = CASES if args == ["all"] else args
        lines = ["case,faces_mm,mean_depth_cm,min_depth_cm,max_depth_cm,mass_kg,kg_per_m2,"
                 "deflection_SLS_mm,stress_ULS_MPa,max_anchor_kN,passes"]
        for n in names:
            lines.append(run_case(n))
        os.makedirs(config.output_path("smooth", ""), exist_ok=True)
        with open(config.output_path("smooth", "summary.csv"), "w") as f:
            f.write("\n".join(lines) + "\n")
        print("\n" + "\n".join(lines))
