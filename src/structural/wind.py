"""
Wind pressure on the second skin, following EN 1991-1-4.

peak velocity pressure:  qp(z) = (1 + 7 Iv(z)) * 0.5 * rho * vm(z)^2
net pressure on the skin: w = qp * (cpe - cpi)
"""

import math
import config

AIR_DENSITY = 1.25  # kg/m3

# Terrain categories of EN 1991-1-4, Table 4.1: (z0, zmin)
TERRAIN = {
    0: (0.003, 1.0),
    1: (0.01, 1.0),
    2: (0.05, 2.0),
    3: (0.3, 5.0),
    4: (1.0, 10.0),
}


def peak_velocity_pressure(z, terrain_category):
    """Peak velocity pressure qp(z) in Pa."""
    z0, zmin = TERRAIN[terrain_category]
    z = max(z, zmin)

    # basic wind velocity
    vb = config.C_DIR * config.C_SEASON * config.V_B0

    # terrain factor and roughness factor
    kr = 0.19 * (z0 / 0.05) ** 0.07
    cr = kr * math.log(z / z0)

    # mean wind velocity (flat terrain, orography factor = 1)
    vm = cr * vb

    # turbulence intensity
    iv = 1.0 / math.log(z / z0)

    qp = (1.0 + 7.0 * iv) * 0.5 * AIR_DENSITY * vm ** 2
    return qp


def design_pressures():
    """Returns (characteristic pressure, design pressure) in Pa, as positive numbers."""
    qp = peak_velocity_pressure(config.BUILDING_HEIGHT, config.TERRAIN_CATEGORY)
    net_coefficient = abs(config.CP_EXTERNAL - config.CP_INTERNAL)
    characteristic = qp * net_coefficient
    design = config.GAMMA_WIND * characteristic
    return characteristic, design


if __name__ == "__main__":
    qp = peak_velocity_pressure(config.BUILDING_HEIGHT, config.TERRAIN_CATEGORY)
    wk, wd = design_pressures()
    print(f"qp(z={config.BUILDING_HEIGHT} m) = {qp / 1000:.2f} kN/m2")
    print(f"characteristic net pressure      = {wk / 1000:.2f} kN/m2")
    print(f"design net pressure (x{config.GAMMA_WIND})      = {wd / 1000:.2f} kN/m2")
