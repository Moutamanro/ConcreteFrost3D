"""Numerical checks: heat solver against the exact solution, grid refinement, and cubes with random strength against the homogeneous cube.
python validation/verify.py      (about 2 minutes)
"""
import sys
from pathlib import Path

import numpy as np
from scipy.optimize import brentq

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from frostlab import model as M      # noqa: E402

AE = dict(air=4.0, entrained=True, surface=25.0)


def exact(t, x, L, h, T0, Ta):
    """Cooling of a cube of half edge L without ice at (x, x, x): product of three slab series (Carslaw and Jaeger)."""
    roots = [brentq(lambda z: z * np.tan(z) - h * L / M.KC, n * np.pi + 1e-9, (n + .5) * np.pi - 1e-9) for n in range(40)]
    s = sum(4 * np.sin(z) / (2 * z + np.sin(2 * z)) * np.exp(-z * z * M.KC / M.RHO_C * t / L ** 2) * np.cos(z * x / L) for z in roots)
    return Ta + (T0 - Ta) * s ** 3


def cooling(cell, L=.05, h=25., T0=20., Ta=-22., end=5400.):
    n = round(L * 1000 / cell)
    dx = np.full(3, cell / 1000)
    T, t, worst = np.full((n,) * 3, T0), 0.0, 0.0
    dt = min(4.0, .8 * M.RHO_C / (2 * M.KC * (1 / dx ** 2).sum() + h / dx[0]))
    while t < end:
        q = M.conduction(T, dx)
        for a in range(3):
            f = tuple(-1 if i == a else slice(None) for i in range(3))
            q[f] += (Ta - T[f]) / (dx[0] / 2 / M.KC + 1 / h) / dx[0]
        T, t = T + dt * q / M.RHO_C, t + dt
        if t > 120:
            worst = max(worst, abs(T[0, 0, 0] - exact(t, dx[0] / 2, L, h, T0, Ta)))
    return worst


print("Largest error at the centre of a 100 mm cube cooling from 20 to -22 C, without ice")
for cell in (10., 5., 2.5):
    print(f"  {cell:4} mm cells  {cooling(cell):.3f} C")

print("Modulus (%) of a homogeneous 100 mm cube after 300 cycles. The pressure is averaged over 5 mm, whatever the cell size")
print("  w/c  procedure  cells            2 % air   3 %   4 %   5 %   6 %   7 %")
for wc, fc in ((.45, 45.), (.60, 28.)):
    for p in "AB":
        for cell, length in ((5., 5.), (2.5, 5.), (2.5, 2.5)):
            M.CELL, M.LENGTH = cell, length
            m, ch = M.MIX | dict(wc=wc, cement=400., fc=fc), M.CHAMBER | {"procedure": p}
            c = M.cycle(m, ch)
            E = [M.expose(m | dict(air=float(a), surface=M.SURFACE[a > 2]), ch, c, snaps=1)["E"][-1] for a in range(2, 8)]
            print(f"  {wc:.2f} {p:>5}      {cell} mm" + ("              " if length == 5 else ", no averaging") + "".join(f"{100 * v:6.1f}" for v in E), flush=True)
M.CELL = M.LENGTH = 5.0

print("Modulus (%) after 300 cycles: homogeneous cube, mean of 8 cubes with 15 % local variation of strength")
for air in (2.7, 4.5, 5.5, 6.6):
    m, ch = M.MIX | AE | {"air": air}, M.CHAMBER | {"scatter": 0.0}
    c = M.cycle(m, ch)
    r = np.mean([M.expose(m, ch, c, seed, snaps=1)["E"][-1] for seed in range(8)])
    print(f"  {air} % air  {100 * M.expose(m, ch, c, snaps=1)['E'][-1]:5.1f}  {100 * r:5.1f}")
