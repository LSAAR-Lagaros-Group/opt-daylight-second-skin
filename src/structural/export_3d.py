"""
3D model of the optimised skin for Rhino: an OBJ file (+ MTL with colours).

- solid cell: a box 15 x 15 cm with its optimised depth
- frame cell: a square frame (4 walls) with FRAME_DEPTH
- anchors: small blocks on the top and bottom edge

Axes: x = width, z = height, y = depth (positive y = towards the building). Units: metres.
SKIN_ALIGNMENT in config.py:
    "centre": every element is centred on the middle plane y = 0, so the relief shows
              on both sides, outside and inside (this is also what the plate model assumes)
    "outer" : flat outer face at y = 0, the depth grows towards the building

Run after main.py:  python export_3d.py
"""

import os
import numpy as np
import config
import geometry
import results

# colours (r, g, b) of the depth classes of the solid elements, light -> dark
DEPTH_CLASSES = [
    (0.04, 0.08, "depth_04_08cm", (0.85, 0.89, 0.93)),
    (0.08, 0.12, "depth_08_12cm", (0.62, 0.73, 0.83)),
    (0.12, 0.16, "depth_12_16cm", (0.36, 0.53, 0.69)),
    (0.16, 0.201, "depth_16_20cm", (0.12, 0.35, 0.52)),
]
FRAME_COLOUR = (0.80, 0.80, 0.78)
ANCHOR_COLOUR = (0.78, 0.41, 0.18)


class ObjWriter:
    def __init__(self):
        self.vertices = []
        self.groups = {}        # material name -> list of faces

    def add_box(self, x0, x1, y0, y1, z0, z1, material):
        start = len(self.vertices) + 1          # OBJ counts from 1
        for z in (z0, z1):
            for y in (y0, y1):
                for x in (x0, x1):
                    self.vertices.append((x, y, z))
        # corner numbers: 0..7 = (x, y, z) bits
        v = [start + i for i in range(8)]
        faces = [
            (v[0], v[2], v[3], v[1]),   # bottom z0
            (v[4], v[5], v[7], v[6]),   # top z1
            (v[0], v[1], v[5], v[4]),   # front y0 (outer face)
            (v[2], v[6], v[7], v[3]),   # back y1
            (v[0], v[4], v[6], v[2]),   # left x0
            (v[1], v[3], v[7], v[5]),   # right x1
        ]
        self.groups.setdefault(material, []).extend(faces)

    def write(self, obj_path, mtl_path, colours):
        with open(mtl_path, "w") as f:
            for name, rgb in colours.items():
                f.write(f"newmtl {name}\nKd {rgb[0]:.3f} {rgb[1]:.3f} {rgb[2]:.3f}\n\n")
        with open(obj_path, "w") as f:
            f.write(f"mtllib {os.path.basename(mtl_path)}\n")
            for (x, y, z) in self.vertices:
                f.write(f"v {x:.4f} {y:.4f} {z:.4f}\n")
            for name, faces in self.groups.items():
                f.write(f"g {name}\nusemtl {name}\n")
                for face in faces:
                    f.write("f " + " ".join(str(i) for i in face) + "\n")


def depth_class(t):
    for low, high, name, rgb in DEPTH_CLASSES:
        if low - 1e-9 <= t < high:
            return name
    return DEPTH_CLASSES[-1][2]


def read_thickness(mesh):
    """Reads <output folder>/depth_cm.csv back into a grid with row 0 = bottom (metres)."""
    path = os.path.join(config.OUTPUT_FOLDER, "depth_cm.csv")
    data = np.loadtxt(path, delimiter=",") / 100.0
    if config.LAYOUT_FORMAT == "today":
        return data.T
    return np.flipud(data)


def depth_range(t):
    """Front and back y of an element with depth t."""
    if config.SKIN_ALIGNMENT == "centre":
        return -t / 2, t / 2
    return 0.0, t


def build_model(mesh, depth_grid):
    obj = ObjWriter()
    a = config.CELL_SIZE
    w = config.FRAME_WALL
    for r in range(mesh.n_cell_rows):
        for c in range(mesh.n_cell_cols):
            x0, x1 = c * a, (c + 1) * a
            z0, z1 = r * a, (r + 1) * a
            if mesh.cell_is_solid[r, c]:
                t = depth_grid[r, c]
                y0, y1 = depth_range(t)
                obj.add_box(x0, x1, y0, y1, z0, z1, depth_class(t))
            else:
                y0, y1 = depth_range(config.FRAME_DEPTH)
                obj.add_box(x0, x1, y0, y1, z0, z0 + w, "frame")          # bottom wall
                obj.add_box(x0, x1, y0, y1, z1 - w, z1, "frame")          # top wall
                obj.add_box(x0, x0 + w, y0, y1, z0 + w, z1 - w, "frame")  # left wall
                obj.add_box(x1 - w, x1, y0, y1, z0 + w, z1 - w, "frame")  # right wall

    # anchors: 4 x 4 cm blocks, 6 cm beyond the top and bottom edge, on the middle plane
    for n in mesh.anchor_nodes:
        x, z = mesh.node_xy(n)
        y0 = -0.02 if config.SKIN_ALIGNMENT == "centre" else 0.04
        if z == 0:
            obj.add_box(x - 0.02, x + 0.02, y0, y0 + 0.04, -0.06, 0.0, "anchor")
        else:
            obj.add_box(x - 0.02, x + 0.02, y0, y0 + 0.04, z, z + 0.06, "anchor")
    return obj


def main():
    layout = geometry.read_layout(config.LAYOUT_CSV)
    mesh = geometry.Mesh(layout)
    depth_grid = read_thickness(mesh)
    obj = build_model(mesh, depth_grid)

    colours = {name: rgb for (_, _, name, rgb) in DEPTH_CLASSES}
    colours["frame"] = FRAME_COLOUR
    colours["anchor"] = ANCHOR_COLOUR
    obj_path = os.path.join(config.OUTPUT_FOLDER, "skin_optimised.obj")
    mtl_path = os.path.join(config.OUTPUT_FOLDER, "skin_optimised.mtl")
    obj.write(obj_path, mtl_path, colours)
    print(f"written {obj_path} ({len(obj.vertices)} vertices)")


if __name__ == "__main__":
    main()
