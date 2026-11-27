"""
Reads the T.O.DAY layout and builds the finite element mesh of the second skin.

Each 15 x 15 cm cell is split into SUBDIVISIONS x SUBDIVISIONS plate elements.
Every plate element remembers which cell it belongs to and whether that cell is
solid (1) or a frame (0).
"""

import numpy as np
import config


def read_layout(path):
    """Reads the 0/1 grid. Returns a 2D array with row 0 = BOTTOM of the skin
    and column 0 = LEFT of the skin."""
    rows = []
    with open(path) as f:
        for line in f:
            line = line.strip()
            if line == "":
                continue
            values = [int(round(float(v))) for v in line.replace(";", ",").split(",")]
            rows.append(values)
    data = np.array(rows)

    if config.LAYOUT_FORMAT == "today":
        # T.O.DAY final_design.csv: one row per facade column, values from bottom to top
        layout = data.T
    else:
        # "picture": written top row first, so flip it to have row 0 at the bottom
        layout = np.flipud(data)
    return layout


class Mesh:
    def __init__(self, layout):
        self.layout = layout
        self.n_cell_rows, self.n_cell_cols = layout.shape

        s = config.SUBDIVISIONS
        self.nelx = self.n_cell_cols * s          # plate elements along the width
        self.nely = self.n_cell_rows * s          # plate elements along the height
        self.a = config.CELL_SIZE / s             # element width
        self.b = config.CELL_SIZE / s             # element height

        self.width = self.n_cell_cols * config.CELL_SIZE
        self.height = self.n_cell_rows * config.CELL_SIZE

        self.n_nodes = (self.nelx + 1) * (self.nely + 1)
        self.n_dofs = 3 * self.n_nodes            # per node: w, beta_x, beta_y

        self.build_elements()
        self.build_cells()
        self.build_anchors()

    def node_id(self, i, j):
        """Node in column i (x) and row j (y)."""
        return j * (self.nelx + 1) + i

    def node_xy(self, node):
        i = node % (self.nelx + 1)
        j = node // (self.nelx + 1)
        return i * self.a, j * self.b

    def build_elements(self):
        """Element connectivity (counter-clockwise) and the dofs of each element."""
        self.element_nodes = []
        self.element_dofs = []
        self.element_cell = []        # (cell_row, cell_col) of each element
        s = config.SUBDIVISIONS
        for ey in range(self.nely):
            for ex in range(self.nelx):
                n1 = self.node_id(ex, ey)
                n2 = self.node_id(ex + 1, ey)
                n3 = self.node_id(ex + 1, ey + 1)
                n4 = self.node_id(ex, ey + 1)
                nodes = [n1, n2, n3, n4]
                dofs = []
                for n in nodes:
                    dofs += [3 * n, 3 * n + 1, 3 * n + 2]
                self.element_nodes.append(nodes)
                self.element_dofs.append(dofs)
                self.element_cell.append((ey // s, ex // s))
        self.n_elements = len(self.element_nodes)

    def build_cells(self):
        """List of solid cells (the design variables) and their elements."""
        self.cell_is_solid = self.layout == 1
        self.solid_cells = []                 # list of (row, col)
        for r in range(self.n_cell_rows):
            for c in range(self.n_cell_cols):
                if self.cell_is_solid[r, c]:
                    self.solid_cells.append((r, c))
        self.n_solids = len(self.solid_cells)

        # design variable index of each solid cell
        self.cell_variable = -np.ones(self.layout.shape, dtype=int)
        for k, (r, c) in enumerate(self.solid_cells):
            self.cell_variable[r, c] = k

        # elements of each design variable
        self.variable_elements = [[] for _ in range(self.n_solids)]
        for e, (r, c) in enumerate(self.element_cell):
            k = self.cell_variable[r, c]
            if k >= 0:
                self.variable_elements[k].append(e)

    def build_anchors(self):
        """Anchor nodes on the bottom (y = 0) and top (y = H) edge, and optionally on the sides."""
        step = config.ANCHOR_EVERY_CELLS * config.SUBDIVISIONS
        self.anchor_nodes = []
        for j in [0, self.nely]:
            for i in range(0, self.nelx + 1, step):
                self.anchor_nodes.append(self.node_id(i, j))
            # always anchor the last corner too
            last = self.node_id(self.nelx, j)
            if last not in self.anchor_nodes:
                self.anchor_nodes.append(last)
        # optional anchors on the left and right edge (columns or side walls of the bay)
        if config.ANCHOR_SIDES:
            for i in [0, self.nelx]:
                for j in range(step, self.nely, step):
                    node = self.node_id(i, j)
                    if node not in self.anchor_nodes:
                        self.anchor_nodes.append(node)
        # only w (the out-of-plane displacement) is fixed at the anchors
        self.fixed_dofs = sorted(3 * n for n in self.anchor_nodes)
