"""Fit the plant heat transfer to a documented cycle and the damage law to one test series (Xu et al. 2025, 10.3390/ma18153708).

Same concrete (w/c 0.45, 435 kg/m3 cement), four air contents, 100 x 100 x 400 mm prisms in water.
Targets are the authors' fitted curves P = P0((1+K)^n - 1), used only up to 40 % loss or 300 cycles, where they have data.
Writes frostlab/coefficients.json.   python validation/calibrate.py
"""
import json
import sys
from pathlib import Path

import numpy as np
from scipy.optimize import brentq, least_squares

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from frostlab import model as M      # noqa: E402

DIMS = [100, 100, 400]
SERIES = [(0.8, False, 9.05, .0161), (2.7, True, 2.96, .0124), (4.5, True, 2.40, .0100), (6.6, True, 1.35, .0056)]


def plant():
    """Heat transfer and warm setting that give 108 min freezing and 70 min thawing."""
    ch = dict(M.CHAMBER)

    def f(h):
        M.H_LIQUID = h
        return M.cycle(M.MIX, ch, DIMS, 2)["freeze"] - 108
    M.H_LIQUID = brentq(f, 25, 200, xtol=.5)
    ch["warm"] = brentq(lambda w: M.cycle(M.MIX, ch | {"warm": w}, DIMS, 2)["thaw"] - 70, 6.5, 30, xtol=.1)
    return M.H_LIQUID, ch


def curves(ch):
    out = []
    for air, ae, P0, K in SERIES:
        m = M.MIX | dict(air=air, entrained=ae, surface=M.SURFACE[ae])
        n = min(300, int(np.log(1 + 40 / P0) / np.log(1 + K)))
        i = np.arange(0, n + 1, 25)[1:]
        c = M.cycle(m, ch, DIMS, 2)
        c["drive"] = np.quantile(c["drive"], (np.arange(200) + .5) / 200)      # damage depends on the cell's drive only
        out.append((m, c, n, i, P0 * ((1 + K) ** i - 1)))
    return out


def simulate(q, ch, data):
    q = M.COEF | q | {"lab": 1.0}                     # this laboratory is the reference for the rate
    return [100 * (1 - M.expose(m, ch | {"cycles": n}, c, q=q, snaps=1)["E"][i]) for m, c, n, i, _ in data]


if __name__ == "__main__":
    h, ch = plant()
    print(f"H_LIQUID {h:.0f} W/m2K, warm setting {ch['warm']:.1f} C")
    data = curves(ch)
    names = ["rate", "exponent", "feedback", "escape_mm", "permeability"]

    def res(p):
        q = dict(zip(names, np.exp(p)))
        return np.concatenate([s - y for s, (*_, y) in zip(simulate(q, ch, data), data)])
    lo, hi = np.log([1e-6, .05, .01, .05, 1e-23]), np.log([1, 4, 300, 50, 1e-18])
    best = min((least_squares(res, np.log(x0), bounds=(lo, hi), diff_step=.01)
                for x0 in ([1.5e-3, .2, 5, 1, 1e-21], [1e-3, .7, 10, .3, 5e-22], [5e-4, 1, 20, 3, 3e-21])), key=lambda r: r.cost)
    q = dict(zip(names, np.exp(best.x)))
    sv = np.linalg.svd(best.jac, compute_uv=False)
    print({k: float(f"{v:.3g}") for k, v in q.items()}, "condition number", f"{sv[0] / sv[-1]:.0f}")
    y = np.concatenate([d[-1] for d in data])
    s = np.concatenate(simulate(q, ch, data))
    print(f"RMSE {np.sqrt(np.mean((s - y) ** 2)):.2f} points, R2 {1 - ((s - y) ** 2).sum() / ((y - y.mean()) ** 2).sum():.3f}")
    for (m, *_, i, t), r in zip(data, simulate(q, ch, data)):
        print(m["air"], "measured", np.round(t, 1), "model", np.round(r, 1))
    f = ROOT / "frostlab" / "coefficients.json"
    f.write_text(json.dumps(json.loads(f.read_text()) | {k: float(f"{v:.4g}") for k, v in q.items()}, indent=1))
