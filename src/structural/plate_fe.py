"""
Finite elements for the second skin as a plate in bending (Mindlin-Reissner plate).

Why Mindlin: the skin is thick compared to the elements (up to 20 cm deep, 15 cm wide),
so shear deformation matters. A Mindlin plate includes it.

Each node has 3 dofs: w (out-of-plane displacement), beta_x, beta_y (rotations).
Element: 4-node rectangle, bending and shear both with 2 x 2 Gauss points.
Note: full integration of the shear part can "lock" (become too stiff) when the plate is
much thinner than the element. Here the elements are 7.5 cm and the skin is 4-20 cm deep,
so the plate is thick compared to the element and locking is not a problem.
(A 1-point shear rule would avoid locking but gives zero-energy "hourglass" modes,
which made the stiffness matrix singular with point anchors.)

The stiffness of one element is written as
    K_e = fb * Kb1  +  fs * Ks1
Kb1, Ks1 are the bending and shear matrices of a solid plate with thickness 1.
fb and fs come from sections.py: they describe the printed section (shell + infill)
of a solid cell or of a frame cell. For solid plastic fb = t^3 and fs = t.
"""

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import spsolve
import config
import sections

NODE_XI = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
SHEAR_CORRECTION = 5.0 / 6.0


def shape_functions(xi, eta):
    N = []
    dN_dxi = []
    dN_deta = []
    for (xi_i, eta_i) in NODE_XI:
        N.append(0.25 * (1 + xi * xi_i) * (1 + eta * eta_i))
        dN_dxi.append(0.25 * xi_i * (1 + eta * eta_i))
        dN_deta.append(0.25 * eta_i * (1 + xi * xi_i))
    return N, dN_dxi, dN_deta


def B_matrices(xi, eta, a, b):
    """Bending B (3 x 12) and shear B (2 x 12) at one point of a rectangle a x b."""
    N, dN_dxi, dN_deta = shape_functions(xi, eta)
    Bb = np.zeros((3, 12))
    Bs = np.zeros((2, 12))
    for i in range(4):
        dNx = dN_dxi[i] * 2.0 / a
        dNy = dN_deta[i] * 2.0 / b
        w, bx, by = 3 * i, 3 * i + 1, 3 * i + 2
        # curvatures
        Bb[0, bx] = dNx            # kappa_x  = d(beta_x)/dx
        Bb[1, by] = dNy            # kappa_y  = d(beta_y)/dy
        Bb[2, bx] = dNy            # kappa_xy = d(beta_x)/dy + d(beta_y)/dx
        Bb[2, by] = dNx
        # transverse shear strains
        Bs[0, w] = dNx             # gamma_x = dw/dx - beta_x
        Bs[0, bx] = -N[i]
        Bs[1, w] = dNy             # gamma_y = dw/dy - beta_y
        Bs[1, by] = -N[i]
    return Bb, Bs


def material_matrices():
    """Bending matrix per t^3 and shear matrix per t."""
    E = config.E_MODULUS
    nu = config.POISSON
    G = E / (2 * (1 + nu))
    Cb = E / (12 * (1 - nu ** 2)) * np.array([[1, nu, 0],
                                             [nu, 1, 0],
                                             [0, 0, (1 - nu) / 2]])
    Cs = SHEAR_CORRECTION * G * np.eye(2)
    return Cb, Cs


def unit_element_matrices(a, b):
    """Kb1 and Ks1: element matrices for thickness t = 1."""
    Cb, Cs = material_matrices()
    det_J = a * b / 4.0
    g = 1.0 / np.sqrt(3.0)

    Kb1 = np.zeros((12, 12))
    for xi in (-g, g):
        for eta in (-g, g):
            Bb, _ = B_matrices(xi, eta, a, b)
            Kb1 += Bb.T @ Cb @ Bb * det_J

    Ks1 = np.zeros((12, 12))
    for xi in (-g, g):
        for eta in (-g, g):
            _, Bs = B_matrices(xi, eta, a, b)
            Ks1 += Bs.T @ Cs @ Bs * det_J
    return Kb1, Ks1


class PlateModel:
    def __init__(self, mesh, pressure):
        self.mesh = mesh
        self.pressure = pressure
        self.Kb1, self.Ks1 = unit_element_matrices(mesh.a, mesh.b)
        self.Cb, self.Cs = material_matrices()

        # frame cells: only the walls carry wind
        self.frame_area_share = sections.frame_area_share()

        self.build_load_vector()

    def element_section(self, e, depth, shell):
        """Depth t, bending factor fb and shear factor fs of element e (see sections.py)."""
        r, c = self.mesh.element_cell[e]
        k = self.mesh.cell_variable[r, c]
        if k >= 0:
            t = depth[k]
            s = shell[k]
            return t, sections.solid_bending_factor(t, s), sections.solid_shear_factor(t, s)
        return config.FRAME_DEPTH, sections.frame_bending_factor(), sections.frame_shear_factor()

    def element_stiffness(self, fb, fs):
        return fb * self.Kb1 + fs * self.Ks1

    def solid_stiffness_derivatives(self, t, s):
        """dK_e/dt and dK_e/ds for an element of a solid cell"""
        dK_dt = (sections.solid_bending_derivative_t(t, s) * self.Kb1
                 + sections.solid_shear_derivative_t(t, s) * self.Ks1)
        dK_ds = (sections.solid_bending_derivative_s(t, s) * self.Kb1
                 + sections.solid_shear_derivative_s(t, s) * self.Ks1)
        return dK_dt, dK_ds

    def build_load_vector(self):
        """Uniform wind pressure. Solid cells take the full pressure,
        frame cells only on the area of their walls."""
        mesh = self.mesh
        F = np.zeros(mesh.n_dofs)
        nodal_area = mesh.a * mesh.b / 4.0
        for e in range(mesh.n_elements):
            r, c = mesh.element_cell[e]
            share = 1.0 if mesh.cell_is_solid[r, c] else self.frame_area_share
            for n in mesh.element_nodes[e]:
                F[3 * n] += self.pressure * share * nodal_area
        self.F = F

    def assemble(self, depth, shell):
        mesh = self.mesh
        rows, cols, vals = [], [], []
        for e in range(mesh.n_elements):
            t, fb, fs = self.element_section(e, depth, shell)
            Ke = self.element_stiffness(fb, fs)
            dofs = mesh.element_dofs[e]
            for i in range(12):
                for j in range(12):
                    rows.append(dofs[i])
                    cols.append(dofs[j])
                    vals.append(Ke[i, j])
        K = coo_matrix((vals, (rows, cols)), shape=(mesh.n_dofs, mesh.n_dofs)).tocsr()
        return K

    def solve(self, depth, shell):
        """Returns the displacement vector u and the full stiffness matrix K."""
        mesh = self.mesh
        K = self.assemble(depth, shell)
        fixed = mesh.fixed_dofs
        free = np.setdiff1d(np.arange(mesh.n_dofs), fixed)
        u = np.zeros(mesh.n_dofs)
        K_free = K[free, :][:, free]
        u[free] = spsolve(K_free, self.F[free])
        return u, K

    def reactions(self, K, u):
        """Force at each anchor (N), positive against the wind."""
        R = K @ u - self.F
        result = []
        for n in self.mesh.anchor_nodes:
            x, y = self.mesh.node_xy(n)
            result.append((x, y, R[3 * n]))
        return result

    def element_stresses(self, depth, shell, u):
        """Von Mises bending stress at the element centre, in the outer shell (Pa).
        The shell is plain plastic and sits at the outer face, z = t/2, so
        stress = Q * curvature * t/2, with Q the plane-stress matrix of PETG.
        For a frame cell this is the stress at the edge of the frame walls."""
        mesh = self.mesh
        E = config.E_MODULUS
        nu = config.POISSON
        Q = E / (1 - nu ** 2) * np.array([[1, nu, 0],
                                         [nu, 1, 0],
                                         [0, 0, (1 - nu) / 2]])
        Bb0, _ = B_matrices(0.0, 0.0, mesh.a, mesh.b)
        stresses = np.zeros(mesh.n_elements)
        for e in range(mesh.n_elements):
            t, fb, fs = self.element_section(e, depth, shell)
            ue = u[mesh.element_dofs[e]]
            curvature = Bb0 @ ue
            s = Q @ curvature * t / 2
            sx, sy, txy = s[0], s[1], s[2]
            stresses[e] = np.sqrt(sx ** 2 + sy ** 2 - sx * sy + 3 * txy ** 2)
        return stresses
