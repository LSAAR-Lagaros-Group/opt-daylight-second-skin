"""
Checks, CSV export and figures.
"""

import os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import config
import sections


def cell_grid(mesh, values, frame_value):
    """Value of every cell (row 0 = bottom). Frame cells get frame_value."""
    grid = np.full(mesh.layout.shape, frame_value, dtype=float)
    for k, (r, c) in enumerate(mesh.solid_cells):
        grid[r, c] = values[k]
    return grid


def printed_mass(mesh, depth, shell):
    """Mass of the printed skin (kg): solid cells + frame cells."""
    cell_area = config.CELL_SIZE ** 2
    volume = 0.0
    for k in range(mesh.n_solids):
        volume += cell_area * sections.solid_volume_per_area(depth[k], shell[k])
    n_frames = mesh.layout.size - mesh.n_solids
    volume += n_frames * cell_area * sections.frame_volume_per_area()
    return volume * config.DENSITY


def check_values(model, depth, shell, u, K):
    """Returns (stress_ok, deflection_ok, max stress, SLS deflection, limit, stresses, reactions)."""
    mesh = model.mesh
    stresses = model.element_stresses(depth, shell, u)
    allowable = config.STRENGTH / config.MATERIAL_FACTOR
    w_service = np.max(np.abs(u[0::3])) / config.GAMMA_WIND   # deflection under characteristic wind
    w_limit = mesh.height / config.DEFLECTION_LIMIT
    reactions = model.reactions(K, u)
    stress_ok = np.max(stresses) <= allowable
    deflection_ok = w_service <= w_limit
    return stress_ok, deflection_ok, np.max(stresses), w_service, w_limit, stresses, reactions


def check(model, depth, shell, u, K, label):
    """Prints the ultimate (stress) and serviceability (deflection) checks and the anchor forces."""
    mesh = model.mesh
    stress_ok, deflection_ok, s_max, w_service, w_limit, stresses, reactions = \
        check_values(model, depth, shell, u, K)
    allowable = config.STRENGTH / config.MATERIAL_FACTOR
    mass = printed_mass(mesh, depth, shell)

    # wind: horizontal force at the anchors (ULS)
    r_max = max(abs(r[2]) for r in reactions)
    # self-weight: the skin hangs from the top anchors (vertical force, ULS x 1.35)
    n_top = sum(1 for r in reactions if abs(r[1] - mesh.height) < 1e-9)
    weight_per_top_anchor = 1.35 * mass * config.GRAVITY / n_top

    print(f"\n--- {label} ---")
    print(f"printed PETG (whole skin)      {mass:8.1f} kg   ({mass / (mesh.width * mesh.height):.1f} kg/m2)")
    print(f"max stress (ULS)               {s_max / 1e6:8.2f} MPa"
          f"   allowable {allowable / 1e6:.2f} MPa   {'OK' if stress_ok else 'NOT OK'}")
    print(f"max deflection (SLS)           {w_service * 1000:8.2f} mm"
          f"    limit {w_limit * 1000:.1f} mm   {'OK' if deflection_ok else 'NOT OK'}")
    print(f"anchor, wind (ULS, horizontal) {r_max / 1000:8.3f} kN  (largest)")
    print(f"anchor, self-weight (ULS)      {weight_per_top_anchor / 1000:8.3f} kN  (vertical, per top anchor)")
    return stresses, reactions


def save_grid_csv(mesh, grid, path):
    """Same layout as the input CSV (see LAYOUT_FORMAT)."""
    if config.LAYOUT_FORMAT == "today":
        grid = grid.T                                 # one row per facade column, bottom to top
    else:
        grid = np.flipud(grid)                        # top row first
    with open(path, "w") as f:
        for row in grid:
            f.write(",".join(f"{v:.2f}" for v in row) + "\n")


def save_design_csv(mesh, depth, shell, folder):
    """depth_cm.csv (frames = FRAME_DEPTH) and shell_mm.csv (frames = 0)."""
    save_grid_csv(mesh, cell_grid(mesh, depth, config.FRAME_DEPTH) * 100,
                  os.path.join(folder, "depth_cm.csv"))
    save_grid_csv(mesh, cell_grid(mesh, shell, 0.0) * 1000,
                  os.path.join(folder, "shell_mm.csv"))


def save_reactions_csv(reactions, path):
    with open(path, "w") as f:
        f.write("x_m,edge,force_kN\n")
        for x, y, R in reactions:
            edge = "bottom" if y == 0 else ("top" if abs(y - max(r[1] for r in reactions)) < 1e-9 else "side")
            f.write(f"{x:.3f},{edge},{R / 1000:.4f}\n")


def draw_cells(fig, ax, mesh, grid, vmin, vmax, label, title, cmap):
    extent = [0, mesh.width, 0, mesh.height]
    masked = np.ma.masked_where(~mesh.cell_is_solid, grid)
    ax.imshow(np.where(mesh.cell_is_solid, np.nan, 1.0), origin="lower",
              extent=extent, cmap="Greys", vmin=0, vmax=4)
    im = ax.imshow(masked, origin="lower", extent=extent, cmap=cmap, vmin=vmin, vmax=vmax)
    fig.colorbar(im, ax=ax, label=label)
    ax.set_title(title)


def plot_maps(model, depth, shell, u, stresses, reactions, path):
    mesh = model.mesh
    extent = [0, mesh.width, 0, mesh.height]
    fig, axes = plt.subplots(4, 1, figsize=(9, 16))

    # 1. depth, frames in grey
    draw_cells(fig, axes[0], mesh, cell_grid(mesh, depth, np.nan) * 100,
               config.THICKNESS_MIN * 100, config.THICKNESS_MAX * 100,
               "depth of solid elements (cm)",
               f"Depth (frames in grey, fixed at {config.FRAME_DEPTH * 100:.0f} cm)", "viridis")

    # 2. face thickness
    draw_cells(fig, axes[1], mesh, cell_grid(mesh, shell, np.nan) * 1000,
               config.SHELL_MIN * 1000, config.SHELL_MAX * 1000,
               "front/back face (mm)", "Face thickness of solid elements", "cividis")

    # 3. deflection under design wind
    w = np.abs(u[0::3]).reshape(mesh.nely + 1, mesh.nelx + 1) * 1000
    im = axes[2].imshow(w, origin="lower", extent=extent, cmap="magma_r")
    fig.colorbar(im, ax=axes[2], label="|w| (mm), design wind")
    axes[2].plot([r[0] for r in reactions], [r[1] for r in reactions], "^",
                 color="#1F5A85", markersize=6, label="anchors")
    axes[2].legend(loc="upper right")
    axes[2].set_title("Deflection")

    # 4. von Mises stress
    s = stresses.reshape(mesh.nely, mesh.nelx) / 1e6
    im = axes[3].imshow(s, origin="lower", extent=extent, cmap="inferno_r")
    fig.colorbar(im, ax=axes[3], label="von Mises stress (MPa), design wind")
    axes[3].set_title("Bending stress")

    for ax in axes:
        ax.set_xlabel("width (m)")
        ax.set_ylabel("height (m)")
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def plot_history(history, path):
    if len(history) == 0:
        return
    its = [h[0] for h in history]
    comp = [h[1] for h in history]
    fig, ax = plt.subplots(figsize=(6, 3.5))
    ax.plot(its, comp, "-", color="#1F5A85")
    ax.set_xlabel("iteration")
    ax.set_ylabel("compliance (Nm)")
    ax.set_title("Convergence (last sizing step)")
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def make_output_folder():
    os.makedirs(config.OUTPUT_FOLDER, exist_ok=True)
    return config.OUTPUT_FOLDER
