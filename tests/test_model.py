"""Physical checks of the model.   python -m pytest tests   or   python tests/test_model.py"""
import sys
import tempfile
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from frostlab import model as M      # noqa: E402

AE = dict(entrained=True, surface=25.0)


def loss(ch=None, **mix):
    m, ch = M.MIX | mix, M.CHAMBER | (ch or {})
    return 100 * (1 - M.expose(m, ch, M.cycle(m, ch), snaps=1)["E"][-1])


def test_ice():
    T = np.linspace(-40, 5, 50)
    f = M.frozen(T, M.MIX)
    assert np.all(np.diff(f) <= 1e-12) and f[-1] == 0 and f[0] > .95


def test_cycle_follows_the_core():
    for p in "AB":
        c = M.cycle(M.MIX, M.CHAMBER | {"procedure": p})
        assert abs(c["core"].min() + 18) < 2 and abs(c["core"].max() - 4) < 2                       # the plant lags, C666 allows 2 °C
        assert all(ok for _, ok in M.standard(M.CHAMBER | {"procedure": p}, c)), (p, c["total"])


def test_heat_is_conserved():
    """Without ice, the heat lost by a cube equals the heat that left through its faces, within 3 %."""
    old = M.LATENT
    try:
        M.LATENT = 1.0
        c = M.cycle(M.MIX, M.CHAMBER | {"procedure": "B"}, [100, 100, 100], 400)
    finally:
        M.LATENT = old
    t, T, a = c["time"] * 60, c["T"].mean((1, 2, 3)), c["plant"]
    i = (t > 600) & (t < c["freeze"] * 60 - 600)
    surf = np.mean([c["T"][:, -1].mean((1, 2)), c["T"][:, :, -1].mean((1, 2)), c["T"][:, :, :, -1].mean((1, 2))], 0)
    flux = (a - surf) / (M.CELL / 2000 / M.KC + 1 / M.CHAMBER["h_air"]) * 6 / 0.1
    fell = M.RHO_C * (T[i][-1] - T[i][0])
    drawn = np.trapezoid(flux[i], t[i])
    assert abs(fell / drawn - 1) < .03, (fell, drawn)


def test_trends():
    assert loss() > loss(air=3.0, **AE) > loss(air=6.0, **AE)                      # air protects
    for mix in ({}, dict(air=4.0, **AE)):
        assert loss({"cycles": 100}, **mix) > loss({"cycles": 100, "procedure": "B"}, **mix)      # A is more severe than B
    assert loss({"cycles": 100}, wc=.60, fc=30.) > loss({"cycles": 100}, wc=.40, fc=53.)
    assert loss(ch={"cycles": 100}, air=3.0, **AE) < loss(air=3.0, **AE)
    assert loss(air=4.0, fc=60.0, **AE) < loss(air=4.0, fc=30.0, **AE)             # strength resists


def test_run():
    p = dict(mixes=[M.MIX, M.MIX | AE | dict(air=5.5, name="AE")], slots=[0, 0, 1], chamber=dict(cycles=60))
    a, b = M.run(p), M.run(p)
    assert len(a["cubes"]) == 3 and np.array_equal(a["cubes"][0]["E"], b["cubes"][0]["E"])                   # repeatable
    assert not np.array_equal(a["cubes"][0]["E"], a["cubes"][1]["E"])                                       # cubes of one mix differ
    r = a["cubes"][0]
    assert np.all(np.diff(r["E"]) <= 0) and np.all(np.diff(r["mass"]) >= 0) and r["mass"][0] == 0
    s = r["skin"]
    with tempfile.TemporaryDirectory() as d:                                     # a saved test opens and gives the same cubes
        M.save(d, a)
        q = M.load((Path(d) / "project.json").read_text(encoding="utf-8"))
        assert np.array_equal(M.run(q)["cubes"][2]["E"], a["cubes"][2]["E"])
        rows = (Path(d) / "summary.csv").read_text(encoding="utf-8-sig").splitlines()
        assert len(rows) == 4 and float(rows[1].split(",")[10]) == round(100 * a["cubes"][0]["E"][-1], 2)
        assert len(list(Path(d).iterdir())) == 5
    assert abs(s.area.sum() - 6 * s.size ** 2) < 1e-6
    for bad in (dict(slots=[None]), dict(chamber=dict(cold=-10.0)), dict(chamber=dict(size=105.0))):
        try:
            M.run(p | bad)
        except ValueError:
            continue
        raise AssertionError(bad)


if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"):
            f()
            print("ok", k)
