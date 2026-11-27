"""
SMOOTH (wavy) skin: one continuous depth field over the whole facade.

Instead of one depth per 15 x 15 cm box, the depth is defined at the CORNERS of the cells
(the nodes of the 15 cm grid) and varies continuously in between. Solid elements AND frames
take the depth of the surface where they are, so the skin is one continuous wavy slab
with the 13 x 13 cm openings cut through it.

The optimizer decides where the skin is thick or thin (from the wind and the supports).
The filter (SMOOTH_RADIUS) does not draw waves; it only makes sure that the depth changes
smoothly, like rmin in BESO: no steps, no noise.

Chain of the depth field:
    x  (design values at the grid nodes, what the optimizer changes)
    d = F x          (filter: smooth average of x within SMOOTH_RADIUS)
    t = P d          (depth of every plate element = bilinear interpolation of d)
Sensitivities go back the same way:  dC/dx = F^T P^T dC/dt.

Faces (shell s) have ONE thickness for the whole skin, as in the "ribs" mode.
"""

import numpy as np
from scipy.sparse import coo_matrix, csr_matrix
from scipy.sparse.linalg import spsolve
import config
import sections
import plate_fe


# ------------------------------------------------------------------
# Section of an element with depth t: solid (sandwich) or frame
# ------------------------------------------------------------------
def frame_share():
    return 2 * config.FRAME_WALL / config.CELL_SIZE


def element_factors(is_solid, t, s):
    """Bending factor fb, shear factor fs and their derivatives with respect to t."""
    if is_solid:
        fb = sections.solid_bending_factor(t, s)
        fs = sections.solid_shear_factor(t, s)
        dfb = sections.solid_bending_derivative_t(t, s)
        dfs = sections.solid_shear_derivative_t(t, s)
    else:
        a = frame_share()                 # the frame is solid plastic, 1 cm wide
        fb = a * t ** 3
        fs = a * t
        dfb = 3 * a * t ** 2
        dfs = a
    return fb, fs, dfb, dfs


def volume_per_area(is_solid, t, s):
    if is_solid:
        return sections.solid_volume_per_area(t, s)
    return sections.frame_area_share() * t


def volume_derivative(is_solid, t, s):
    if is_solid:
        return sections.solid_volume_derivative_t(t, s)
    return sections.frame_area_share()


class SmoothSkin:
    def __init__(self, model):
        self.model = model                # PlateModel: mesh, loads, Kb1, Ks1
        mesh = model.mesh
        self.mesh = mesh
        self.nx = mesh.n_cell_cols + 1    # grid nodes along the width
        self.ny = mesh.n_cell_rows + 1    # grid nodes along the height
        self.n_vars = self.nx * self.ny
        self.element_is_solid = np.array([mesh.cell_is_solid[r, c] for (r, c) in mesh.element_cell])
        self.element_area = mesh.a * mesh.b
        self.build_interpolation()
        self.build_filter()

    # --------------------------------------------------------------
    def grid_node(self, i, j):
        return j * self.nx + i

    def build_interpolation(self):
        """P: depth of each plate element from the depth at the grid nodes (bilinear,
        evaluated at the element centre). Also Pn: depth at each plate NODE (for the 3D model)."""
        mesh = self.mesh
        cell = config.CELL_SIZE

        def weights(x, y):
            gx, gy = x / cell, y / cell
            i0 = min(int(np.floor(gx)), self.nx - 2)
            j0 = min(int(np.floor(gy)), self.ny - 2)
            fx, fy = gx - i0, gy - j0
            return [(self.grid_node(i0, j0), (1 - fx) * (1 - fy)),
                    (self.grid_node(i0 + 1, j0), fx * (1 - fy)),
                    (self.grid_node(i0, j0 + 1), (1 - fx) * fy),
                    (self.grid_node(i0 + 1, j0 + 1), fx * fy)]

        rows, cols, vals = [], [], []
        for e in range(mesh.n_elements):
            xs, ys = [], []
            for n in mesh.element_nodes[e]:
                x, y = mesh.node_xy(n)
                xs.append(x)
                ys.append(y)
            for g, w in weights(np.mean(xs), np.mean(ys)):
                rows.append(e)
                cols.append(g)
                vals.append(w)
        self.P = csr_matrix(coo_matrix((vals, (rows, cols)), shape=(mesh.n_elements, self.n_vars)))

        rows, cols, vals = [], [], []
        for n in range(mesh.n_nodes):
            x, y = mesh.node_xy(n)
            for g, w in weights(x, y):
                rows.append(n)
                cols.append(g)
                vals.append(w)
        self.Pn = csr_matrix(coo_matrix((vals, (rows, cols)), shape=(mesh.n_nodes, self.n_vars)))

    def build_filter(self):
        """F: smooth average of the design values within SMOOTH_RADIUS (cone weights)."""
        radius = config.SMOOTH_RADIUS
        cell = config.CELL_SIZE
        rows, cols, vals = [], [], []
        reach = int(np.ceil(radius / cell))
        for j in range(self.ny):
            for i in range(self.nx):
                k = self.grid_node(i, j)
                total = 0.0
                row = []
                for jj in range(max(0, j - reach), min(self.ny, j + reach + 1)):
                    for ii in range(max(0, i - reach), min(self.nx, i + reach + 1)):
                        distance = cell * np.hypot(i - ii, j - jj)
                        if distance < radius:
                            w = radius - distance
                            row.append((self.grid_node(ii, jj), w))
                            total += w
                for m, w in row:
                    rows.append(k)
                    cols.append(m)
                    vals.append(w / total)
        self.F = csr_matrix(coo_matrix((vals, (rows, cols)), shape=(self.n_vars, self.n_vars)))

    # --------------------------------------------------------------
    def element_depths(self, x):
        return self.P @ (self.F @ x)

    def node_depths(self, x):
        return self.Pn @ (self.F @ x)

    def grid_depths(self, x):
        """Depth at the 15 cm grid nodes, as a 2D array, row 0 = bottom."""
        return (self.F @ x).reshape(self.ny, self.nx)

    def solve(self, t_elem, s):
        mesh = self.mesh
        model = self.model
        rows, cols, vals = [], [], []
        for e in range(mesh.n_elements):
            fb, fs, _, _ = element_factors(self.element_is_solid[e], t_elem[e], s)
            Ke = fb * model.Kb1 + fs * model.Ks1
            dofs = mesh.element_dofs[e]
            for i in range(12):
                for j in range(12):
                    rows.append(dofs[i])
                    cols.append(dofs[j])
                    vals.append(Ke[i, j])
        K = coo_matrix((vals, (rows, cols)), shape=(mesh.n_dofs, mesh.n_dofs)).tocsr()
        free = np.setdiff1d(np.arange(mesh.n_dofs), mesh.fixed_dofs)
        u = np.zeros(mesh.n_dofs)
        u[free] = spsolve(K[free, :][:, free], model.F[free])
        return u, K

    def volume(self, t_elem, s):
        total = 0.0
        for e in range(self.mesh.n_elements):
            total += self.element_area * volume_per_area(self.element_is_solid[e], t_elem[e], s)
        return total

    def sensitivities(self, x, t_elem, s, u):
        """dC/dx and dV/dx through the chain x -> d -> t."""
        mesh = self.mesh
        model = self.model
        dC_dt = np.zeros(mesh.n_elements)
        dV_dt = np.zeros(mesh.n_elements)
        for e in range(mesh.n_elements):
            solid = self.element_is_solid[e]
            _, _, dfb, dfs = element_factors(solid, t_elem[e], s)
            ue = u[mesh.element_dofs[e]]
            dK = dfb * model.Kb1 + dfs * model.Ks1
            dC_dt[e] = -(ue @ dK @ ue)
            dV_dt[e] = self.element_area * volume_derivative(solid, t_elem[e], s)
        dC_dx = self.F.T @ (self.P.T @ dC_dt)
        dV_dx = self.F.T @ (self.P.T @ dV_dt)
        return dC_dx, dV_dx

    def stresses(self, t_elem, u):
        """Von Mises stress in the outer face / frame edge (Pa), as in plate_fe."""
        mesh = self.mesh
        E, nu = config.E_MODULUS, config.POISSON
        Q = E / (1 - nu ** 2) * np.array([[1, nu, 0], [nu, 1, 0], [0, 0, (1 - nu) / 2]])
        Bb0, _ = plate_fe.B_matrices(0.0, 0.0, mesh.a, mesh.b)
        out = np.zeros(mesh.n_elements)
        for e in range(mesh.n_elements):
            curvature = Bb0 @ u[mesh.element_dofs[e]]
            sx, sy, txy = Q @ curvature * t_elem[e] / 2
            out[e] = np.sqrt(sx ** 2 + sy ** 2 - sx * sy + 3 * txy ** 2)
        return out

    # --------------------------------------------------------------
    def optimize(self, s, mean_depth, x_start=None, verbose=False):
        """Stiffest smooth skin with faces s and the plastic of a uniform skin of mean_depth."""
        x = np.full(self.n_vars, mean_depth) if x_start is None else x_start.copy()
        v_max = self.volume(np.full(self.mesh.n_elements, mean_depth), s)
        history = []
        for it in range(1, config.MAX_ITERATIONS + 1):
            t = self.element_depths(x)
            u, K = self.solve(t, s)
            C = self.model.F @ u
            history.append((it, C, np.max(np.abs(u[0::3]))))
            if verbose:
                print(f"  it {it:3d}  compliance {C:10.2f}  depth {t.min() * 100:.1f}-{t.max() * 100:.1f} cm")
            dC, dV = self.sensitivities(x, t, s, u)

            low, high = 1e-12, 1e12
            while (high - low) / (high + low) > 1e-6:
                lam = 0.5 * (low + high)
                B = np.maximum(-dC, 1e-30) / (lam * np.maximum(dV, 1e-30))
                x_new = x * B ** config.DAMPING
                x_new = np.clip(x_new, x - config.MOVE_LIMIT, x + config.MOVE_LIMIT)
                x_new = np.clip(x_new, config.DEPTH_MIN, config.DEPTH_MAX)
                if self.volume(self.element_depths(x_new), s) > v_max:
                    low = lam
                else:
                    high = lam
            change = np.max(np.abs(x_new - x))
            x = x_new
            if change < config.TOLERANCE:
                break
        return x, history

    def check(self, x, s):
        """(passes, SLS deflection, max ULS stress, u, K, t)"""
        t = self.element_depths(x)
        u, K = self.solve(t, s)
        w_sls = np.max(np.abs(u[0::3])) / config.GAMMA_WIND
        stress = np.max(self.stresses(t, u))
        ok = (w_sls <= self.mesh.height / config.DEFLECTION_LIMIT
              and stress <= config.STRENGTH / config.MATERIAL_FACTOR)
        return ok, w_sls, stress, u, K, t

    def size(self):
        """Thinnest faces (one value) for which the smooth skin with mean depth DEPTH_MEAN passes.
        If 20 mm faces are not enough, keep them and increase the mean depth."""
        s_low, s_high = config.SHELL_MIN, config.SHELL_MAX
        mean = config.DEPTH_MEAN
        x, hist = self.optimize(s_high, mean)
        ok = self.check(x, s_high)[0]
        if not ok:
            print(f"with {s_high * 1000:.0f} mm faces and mean depth {mean * 100:.0f} cm: fails -> more depth")
            d_low, d_high = mean, config.DEPTH_MAX
            x, hist = self.optimize(s_high, d_high)
            if not self.check(x, s_high)[0]:
                print("even the deepest smooth skin does not pass")
                return x, s_high, d_high, hist
            best = (x, s_high, d_high, hist)
            for step in range(1, config.SIZING_STEPS + 1):
                d_try = 0.5 * (d_low + d_high)
                x, hist = self.optimize(s_high, d_try, best[0])
                ok = self.check(x, s_high)[0]
                print(f"sizing step {step}: mean depth {d_try * 100:.1f} cm -> {'PASSES' if ok else 'fails'}")
                if ok:
                    d_high, best = d_try, (x, s_high, d_try, hist)
                else:
                    d_low = d_try
            return best

        best = (x, s_high, mean, hist)
        for step in range(1, config.SIZING_STEPS + 1):
            s_try = 0.5 * (s_low + s_high)
            x, hist = self.optimize(s_try, mean, best[0])
            ok = self.check(x, s_try)[0]
            print(f"sizing step {step}: faces {s_try * 1000:.1f} mm -> {'PASSES' if ok else 'fails'}")
            if ok:
                s_high, best = s_try, (x, s_try, mean, hist)
            else:
                s_low = s_try
        return best
