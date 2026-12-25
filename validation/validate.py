"""Compare with control mixes of other laboratories (validation/controls.csv), none of them used to fit the damage law.

For each study: the prediction, and the factor on the damage rate that would reproduce the measured value. The factors give
the between-laboratory centre and spread (lab, lab_sd) used in the app. Also sets the scaling depth. Writes frostlab/coefficients.json.
Assumed where not reported: 400 kg/m3 cement; air 2.0 % without and 5.5 % with entrainment; fc from the gel-space ratio, 45 MPa at w/c 0.45.
python validation/validate.py
"""
import csv
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from frostlab import model as M      # noqa: E402

DIMS = [100, 100, 400]
FACTORS = np.exp(np.linspace(np.log(.05), np.log(8), 60))


def gel_space(wc):
    a = M.hydration(wc)
    return .68 * a / (.32 * a + wc)


def mix(r):
    ae, wc = r["entrained"] == "yes", float(r["wc"])
    return M.MIX | dict(wc=wc, cement=400., entrained=ae, surface=M.SURFACE[ae], air=float(r["air"] or (5.5 if ae else 2.)),
                        fc=45 * (gel_space(wc) / gel_space(.45)) ** 3)


rows = list(csv.DictReader(open(ROOT / "validation" / "controls.csv", encoding="utf-8")))
y = np.array([float(r["rdem_loss"]) for r in rows])
cyc = []
for r in rows:
    c = M.cycle(mix(r), M.CHAMBER, DIMS, 2)
    c["drive"] = np.quantile(c["drive"], (np.arange(200) + .5) / 200)
    cyc.append(c)
coef = json.loads((ROOT / "frostlab" / "coefficients.json").read_text())
found = {}
for power in (1, 2, 3):
    q = coef | dict(k_power=power, lab=1.0)
    t = np.array([[100 * (1 - M.expose(mix(r), M.CHAMBER | {"cycles": int(r["cycles"])}, c, q=q, factor=f, snaps=1)["E"][-1])
                   for f in FACTORS] for r, c in zip(rows, cyc)])
    f = np.array([np.exp(np.interp(v, a, np.log(FACTORS))) if a[0] < v < a[-1] else np.nan for a, v in zip(t, y)])
    ok = np.isfinite(f)
    lf = np.append(np.log(f[ok]), 0.0)                     # 0: the calibration laboratory itself
    out = []
    for i in range(len(rows)):                              # leave one study out: predict it with the centre of the others
        rest = np.append(np.log(np.delete(f, i)[np.isfinite(np.delete(f, i))]), 0.0)
        out.append(np.interp(rest.mean(), np.log(FACTORS), t[i]))
    out = np.array(out)
    base = np.array([np.median(np.delete(y, i)) for i in range(len(y))])
    print(f"permeability ~ capillary porosity^{power}: {ok.sum()} of {len(rows)} reproducible, centre {np.exp(lf.mean()):.2f}, "
          f"sd of ln factor {lf.std(ddof=1):.2f}; left-out error: mean {np.abs(out - y).mean():.1f}, median {np.median(np.abs(out - y)):.1f} points "
          f"(guessing the median loss: {np.abs(base - y).mean():.1f}, {np.median(np.abs(base - y)):.1f})")
    found[power] = (f, out, lf)
f, out, lf = found[2]
print(f"{'study':12}{'w/c':>6}{'cycles':>8}{'measured':>10}{'left-out prediction':>21}{'rate factor':>13}")
for r, a, b, c in zip(rows, y, out, f):
    print(f"{r['author']:12}{float(r['wc']):6.3f}{r['cycles']:>8}{a:10.1f}{b:21.1f}{c:13.2f}")
coef.update(k_power=2.0, lab=float(f"{np.exp(lf.mean()):.3g}"), lab_sd=float(f"{lf.std(ddof=1):.3g}"))

# Scaling depth: mass loss = 6.8 % x -ln(RDEM) on 100 x 100 x 400 mm prisms (geometric mean of 6 studies), times 60/45 for a cube's surface
M.COEF.update(coef, scale_mm=1.0)
ratio = []
for air, ae in ((2., False), (4.5, True)):
    m = M.MIX | dict(air=air, entrained=ae, surface=M.SURFACE[ae])
    r = M.run(dict(mixes=[m], slots=[0], chamber=M.CHAMBER))["cubes"][0]
    i = [j for j, n in enumerate(r["at"]) if .6 < r["E"][n] < .95]
    ratio += [r["mass"][j] / -np.log(r["E"][r["at"][j]]) for j in i]
coef["scale_mm"] = float(f"{6.8 * 60 / 45 / np.median(ratio):.3g}")
(ROOT / "frostlab" / "coefficients.json").write_text(json.dumps(coef, indent=1))
print(coef)
