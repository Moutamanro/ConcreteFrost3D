"""Physics of the chamber: heat flow with ice formation -> pore pressure -> damage per cycle -> RDEM, mass, strength.

Units are SI inside the functions; mixes and dimensions come in as mm, %, kg/m3, MPa, deg C and minutes.
Sources of the equations are listed in README.md.
"""
import json
from pathlib import Path

import numpy as np

COEF = json.loads((Path(__file__).parent / "coefficients.json").read_text(encoding="utf-8"))
MIX = dict(name="Mix 1", wc=0.45, cement=435.0, air=0.8, entrained=False, surface=12.0, fc=45.0)
CHAMBER = dict(procedure="A", size=100.0, cycles=300, cold=-22.0, warm=15.0, core_low=-18.0, core_high=4.0,
               h_air=25.0, rate=1.0, scatter=5.0, seed=1)
SURFACE = {False: 12.0, True: 25.0}      # specific surface of the air voids, 1/mm: entrapped, entrained
H_LIQUID = 40.0                          # coolant to container and water to concrete, W/m2K; fitted in validation/calibrate.py
FILM = 0.002                             # water round a Procedure A specimen, m; C666 allows 1 to 3 mm
LAG = 180.0                              # time constant of the refrigeration plant, s
SETTLE = 3                               # laps in which the controller learns how early to switch, before the one recorded
SLOTS = 12                               # places in the rack: three shelves of four
CELL = 5.0                               # mm
LENGTH = 5.0                             # mm; the pore pressure is an average over blocks of this size, about that of the smaller coarse
                                         # aggregate. It belongs to the fitted coefficients: do not change it without fitting them again
KC, RHO_C = 1.8, 2300.0 * 950.0          # concrete: conductivity W/mK, volumetric heat J/m3K
LATENT = 334e3 * 1000.0                  # J/m3 of water
CONTROL_LIMIT = 24 * 3600.0              # give up when the core has not reached its target after this time, s


def check(mixes, slots, ch):
    """Reasons why this test cannot be run, as a list of sentences."""
    e = []
    if not any(s is not None for s in slots):
        e.append("The chamber is empty. Put at least one cube in it.")
    for m in mixes:
        if m["wc"] - 0.36 * hydration(m["wc"]) <= 0:
            e.append(f"{m['name']}: no capillary water at this w/c.")
        if m["air"] <= 0:
            e.append(f"{m['name']}: air content must be above zero.")
    if not ch["cold"] < ch["core_low"] - 1:
        e.append("The cold setting must be at least 1 °C below the core minimum, or the core never gets there.")
    if not ch["warm"] > ch["core_high"] + 1:
        e.append("The warm setting must be at least 1 °C above the core maximum, or the core never gets there.")
    if ch["size"] % (2 * CELL):
        e.append("The cube edge must be a multiple of 10 mm.")
    if not ch["core_low"] < 0 < ch["core_high"]:
        e.append("The core has to pass 0 °C in both directions.")
    return e


def load(text):
    """Project from JSON text; missing values take their defaults. Raises ValueError when it is not a project."""
    d = json.loads(text)
    if not isinstance(d, dict) or not all(k in d for k in ("mixes", "slots")):
        raise ValueError("This file is not a ConcreteFrost3D project.")

    def fill(base, given):
        return {k: type(v)(given.get(k, v)) for k, v in base.items()}
    try:
        mixes = [fill(MIX, m) for m in d["mixes"]]
        slots = [None if s is None else int(s) for s in d["slots"]]
        out = dict(mixes=mixes, slots=(slots + [None] * SLOTS)[:SLOTS], chamber=fill(CHAMBER, d.get("chamber", {})))
    except (TypeError, AttributeError) as e:
        raise ValueError(f"This file is not a readable project: {e}") from e
    if not 1 <= len(mixes) <= 4 or any(s is not None and not 0 <= s < len(mixes) for s in slots) or out["chamber"]["procedure"] not in ("A", "B"):
        raise ValueError("This project refers to mixes or procedures that do not exist.")
    return out


# ---- concrete -------------------------------------------------------------
def hydration(wc):
    """Ultimate degree of hydration (Mills 1966), used for 28 days of water curing."""
    return 1.031 * wc / (0.194 + wc)


def paste(m):
    """Paste volume per m3 of concrete."""
    return m["cement"] / 3150 + m["cement"] * m["wc"] / 1000


def capillary(m):
    """Capillary porosity of the paste (Powers; Hansen 1986)."""
    return (m["wc"] - 0.36 * hydration(m["wc"])) / (m["wc"] + 0.32)


def spacing(m):
    """Air-void spacing factor in mm (ASTM C457)."""
    r = paste(m) / (m["air"] / 100)
    return r / m["surface"] if r < 4.342 else 3 / m["surface"] * (1.4 * np.cbrt(1 + r) - 1)


def frozen(T, m):
    """Fraction of the capillary water that is ice at T: Gibbs-Thomson radius (Brun 1977) on a log-normal pore distribution."""
    from scipy.special import ndtr
    r50 = 20.0 * capillary(m) / 0.248             # nm; 20 nm at w/c 0.45
    r = 64.67 / np.maximum(-np.asarray(T, float), 1e-6) + 0.57
    return np.where(np.asarray(T) < 0, ndtr(np.log(r50 / r) / np.log(2.7)), 0.0)


def tensile(m):
    """Mean tensile strength from the cube-class relation of EN 1992-1-1, MPa."""
    return 0.3 * max(m["fc"] - 8, 4) ** (2 / 3)


# ---- one chamber cycle ----------------------------------------------------
def conduction(T, dx):
    """Heat gained by each cell from its neighbours, W/m3."""
    q = np.zeros_like(T)
    for a in range(3):
        d = KC * np.diff(T, axis=a) / dx[a] ** 2
        lo, hi = [slice(None)] * 3, [slice(None)] * 3
        lo[a], hi[a] = slice(None, -1), slice(1, None)
        q[tuple(lo)] += d
        q[tuple(hi)] -= d
    return q


def cycle(m, ch, dims=None, frames=60):
    """Resolve one steady cycle in an eighth of the specimen. The plant is switched by the core temperature, as in a real chamber.

    Returns the temperature frames, the chamber and core histories and `drive`: the largest viscosity x freezing rate per cell.
    """
    L = np.array(dims or [ch["size"]] * 3, float)
    n = np.maximum(2, np.round(L / 2 / CELL).astype(int))
    dx = L / 2 / n / 1000
    water = capillary(m) * paste(m)               # m3 per m3 of concrete
    tab = np.linspace(-60, 40, 10001)
    F = frozen(tab, m)
    H = RHO_C * tab - LATENT * water * F          # enthalpy; monotonic, so it can be inverted
    f_of = lambda h: np.interp(h, H, F)
    A = ch["procedure"] == "A"
    T = np.full(n, float(ch["core_high"]))
    h = np.interp(T, tab, H)
    # water film: enthalpy per area on the three outer faces
    cap = 4.19e6 * FILM
    film = [np.full(np.delete(n, a), cap * ch["core_high"]) for a in range(3)]
    film_T = lambda q: np.where(q > 0, q / cap, np.where(q < -LATENT * FILM, (q + LATENT * FILM) / (0.5 * cap), 0.0))
    dt = min(4.0, 0.8 * RHO_C / (2 * KC * (1 / dx ** 2).sum() + H_LIQUID / dx.min()))
    plant, t, freezing, hist, marks, drive = float(ch["warm"]), 0.0, True, [], [], 0.0
    fr = f_of(h)
    keep, lap, start = [], 0, 0.0
    low, high, least, most = float(ch["core_low"]), float(ch["core_high"]), 0.0, 0.0      # switching points, extremes of this lap
    while True:
        plant += dt / LAG * ((ch["cold"] if freezing else ch["warm"]) - plant)
        q = conduction(T, dx)
        for a in range(3):
            face = [slice(None)] * 3
            face[a] = -1
            face, inner = tuple(face), dx[a] / 2 / KC
            if A:
                Tf = film_T(film[a])
                k_film = np.where(Tf < 0, 2.2, 0.6)
                g = 1 / (inner + FILM / 2 / k_film)
                flux = g * (Tf - T[face])
                film[a] += dt * (H_LIQUID * (plant - Tf) - flux)
            else:
                flux = (plant - T[face]) / (inner + 1 / (ch["h_air"] if freezing else H_LIQUID))
            q[face] += flux / dx[a]
        h += dt * q
        T = np.interp(h, H, tab)
        new = f_of(h)
        if lap == SETTLE:
            visc = 2.414e-5 * 10 ** (247.8 / (T + 273.15 - 140))
            drive = np.maximum(drive, average(visc * (new - fr) / dt))
            hist.append((t - start, plant, T[0, 0, 0]))
            keep.append(T.astype(np.float32))
        fr = new
        t += dt
        core = T[0, 0, 0]
        least, most = min(least, core), max(most, core)
        if freezing and core <= low:
            freezing = False
            marks.append(t - start)
        elif not freezing and core >= high:
            if lap == SETTLE:
                break
            if lap:                                    # switch earlier by the overshoot of the last lap
                low = min(-1.0, low + ch["core_low"] - least)
                high = max(-1.5, high + ch["core_high"] - most)
            freezing, lap, start, least, most = True, lap + 1, t, 0.0, 0.0
        if t - start > CONTROL_LIMIT:
            raise ValueError("The core does not reach its target temperature within 24 hours. Widen the chamber settings or use a smaller cube.")
    hist = np.array(hist)
    i = np.unique(np.linspace(0, len(hist) - 1, frames).astype(int))
    total = t - start
    return dict(time=hist[i, 0] / 60, plant=hist[i, 1], core=hist[i, 2], T=np.array([keep[j] for j in i]), drive=drive,
                freeze=marks[-1] / 60, thaw=(total - marks[-1]) / 60, total=total / 60)


def average(a):
    """Mean over blocks of LENGTH, so that a finer grid does not change what the damage law sees."""
    k = round(LENGTH / CELL)
    if k <= 1:
        return a
    n = [v // k for v in a.shape]
    return a.reshape(n[0], k, n[1], k, n[2], k).mean((1, 3, 5))


def mirror(a):
    """Eighth of the specimen -> whole specimen (last three axes)."""
    for ax in (-3, -2, -1):
        a = np.concatenate([np.flip(a, ax), a], ax)
    return a


def standard(ch, c):
    """C666 limits on the cycle, as (text, met)."""
    share = 0.25 if ch["procedure"] == "A" else 0.20
    return [("Cycle between 2 and 5 h", 120 <= c["total"] <= 300),
            (f"Thawing at least {share:.0%} of the cycle", c["thaw"] >= share * c["total"]),
            ("Core from 4 ± 2 to -18 ± 2 °C", abs(ch["core_low"] + 18) <= 2 and abs(ch["core_high"] - 4) <= 2)]


# ---- damage ---------------------------------------------------------------
def pressure(m, drive, q=COEF):
    """Peak hydraulic pressure in sound paste, MPa (Powers 1949), for flow to the nearest air void."""
    Vc = capillary(m)
    k = q["permeability"] * (Vc / 0.248) ** q["k_power"]                            # m2, relative to w/c 0.45
    s, rb = spacing(m) * 1e-3, 3 / m["surface"] * 1e-3
    s = s / (1 + s / (q["escape_mm"] * 1e-3))                                       # water also escapes to interfaces and cracks
    return 0.09 * Vc * drive / (3 * k) * (s ** 3 / rb + 1.5 * s ** 2) * 1e-6


def rdem(D):
    """Relative dynamic modulus of the whole specimen from local damage: geometric mean, between the Voigt and Reuss bounds."""
    return float(np.exp(np.log1p(-D).mean()))


def noise(shape, rng, sigma):
    """Unit-variance Gaussian field correlated over `sigma` cells."""
    from scipy.ndimage import gaussian_filter
    a = gaussian_filter(rng.standard_normal(shape), sigma, mode="wrap")          # wrap keeps the variance even up to the edges
    return (a - a.mean()) / a.std()


def expose(m, ch, c, seed=None, snaps=60, q=COEF, factor=1.0):
    """Damage of one specimen over all cycles. seed=None gives the nominal, homogeneous specimen.

    A cell is damaged in a cycle only if the pore pressure exceeds its tensile strength; the damage grows with that excess,
    with the water that freezes, and with the damage already there.
    """
    drive = c["drive"] if seed is None else mirror(c["drive"])       # a homogeneous specimen is symmetric
    m, strength = dict(m), 1.0
    if seed is not None:
        rng = np.random.default_rng(seed)
        s = ch["scatter"] / 100
        m["air"] *= float(np.exp(s * rng.standard_normal()))
        m["fc"] *= float(np.exp(s * rng.standard_normal()))
        strength = np.exp(0.15 * noise(drive.shape, rng, 1.2))       # local strength, 15 % variation
    p = pressure(m, drive, q)
    over = p / (tensile(m) * strength) - 1
    ice = capillary(m) * paste(m) / 0.0827                           # freezable water, relative to the calibration concrete
    g = q["rate"] * ice * q["lab"] * ch["rate"] * factor * np.where(over > 0, np.maximum(over, 0) ** q["exponent"], 0)
    N = int(ch["cycles"])
    D = np.zeros(drive.shape)
    at = np.unique(np.linspace(0, N, min(snaps, N) + 1).astype(int))
    E, fields = np.ones(N + 1), [D.astype(np.float32)]
    for i in range(1, N + 1):
        D = np.minimum(0.95, D + g * (1 + q["feedback"] * D))
        E[i] = rdem(D)
        if i in at:
            fields.append(D.astype(np.float32))
    return dict(mix=m, E=E, D=np.array(fields), at=at, pressure=float(p.max()), over=float((over > 0).mean()))


# ---- surface scaling ------------------------------------------------------
TILE = 2.5       # mm


class Skin:
    """Surface of one cube as a closed lattice of points. Scaling moves points inwards; the volume passed is the mass loss."""

    def __init__(self, size, seed):
        self.size, n = size, int(round(size / TILE))
        g = np.stack(np.meshgrid(*[np.arange(n + 1)] * 3, indexing="ij"), -1).reshape(-1, 3)
        on = ((g == 0) | (g == n)).any(1)
        self.ijk, number = g[on], np.full((n + 1,) * 3, -1)
        number[tuple(self.ijk.T)] = np.arange(on.sum())
        u, v = [a.ravel() for a in np.meshgrid(np.arange(n), np.arange(n), indexing="ij")]
        quads = []
        for ax in range(3):
            for side in (0, n):
                c = []
                for du, dv in ((0, 0), (1, 0), (1, 1), (0, 1)):
                    i = [u + du, v + dv]
                    i.insert(ax, np.full(n * n, side))
                    c.append(number[tuple(i)])
                quads.append(np.stack(c if (side > 0) == (ax != 1) else c[::-1], 1))       # outward normals
        self.quads = np.concatenate(quads)
        self.normal = np.where(self.ijk == 0, 1, np.where(self.ijk == n, -1, 0))             # points inwards
        w = np.where((self.ijk == 0) | (self.ijk == n), 0.5, 1.0)
        faces = np.abs(self.normal)
        # trapezoidal area of each point on each face it belongs to
        self.area = sum(faces[:, a] * np.delete(w, a, 1).prod(1) for a in range(3)) * TILE ** 2
        rng = np.random.default_rng(seed + 10 ** 6)
        self.weak = np.exp(0.6 * noise((n + 1,) * 3, rng, 1.6)[tuple(self.ijk.T)])           # local weakness of the skin

    def depth(self, D):
        """Scaling depth per point, mm, from the damage of the cells below it. Edges and corners are attacked from two and three sides."""
        from scipy.ndimage import map_coordinates
        d = map_coordinates(D, self.ijk.T * TILE / CELL - 0.5, order=1, mode="nearest")
        sides = np.abs(self.normal).sum(1)
        return np.minimum(COEF["scale_mm"] * sides * np.maximum(0, -np.log1p(-d) * self.weak - 0.3), 0.2 * self.size)

    def points(self, depth):
        return self.ijk * TILE + self.normal * depth[:, None]

    def loss(self, depth):
        """Mass loss, %."""
        return 100 * float((depth * self.area).sum()) / self.size ** 3


# ---- the test -------------------------------------------------------------
def run(project, progress=lambda done, total, text: None):
    """Test every cube in the rack. Returns cycles and uncertainty bands per mix, and one record per cube."""
    mixes, slots, ch = project["mixes"], project["slots"], CHAMBER | project["chamber"]
    err = check(mixes, slots, ch)
    if err:
        raise ValueError("\n".join(err))
    used = sorted({s for s in slots if s is not None})
    total, done = len(used) + sum(s is not None for s in slots), 0
    cycles, bands, cubes = {}, {}, []
    for k in used:
        progress(done, total, f"Temperature and ice in {mixes[k]['name']}")
        c = cycles[k] = cycle(mixes[k], ch)
        bands[k] = [expose(mixes[k], ch, c, factor=f, snaps=1)["E"] for f in (np.exp(-COEF["lab_sd"]), 1, np.exp(COEF["lab_sd"]))]
        done += 1
    for slot, k in enumerate(slots):
        if k is None:
            continue
        progress(done, total, f"Cube {slot + 1}, {mixes[k]['name']}")
        seed = 1000 * int(ch["seed"]) + slot
        r = expose(mixes[k], ch, cycles[k], seed)
        skin = Skin(ch["size"], seed)
        r.update(slot=slot, k=k, skin=skin, mass=np.array([skin.loss(skin.depth(D)) for D in r["D"]]))
        r["strength"] = r["E"] ** COEF["strength_power"]
        r["fail"] = int(np.argmax(r["E"] < 0.6)) if (r["E"] < 0.6).any() else None
        end = min(r["fail"] or ch["cycles"], ch["cycles"])
        r["DF"] = 100 * r["E"][end] * end / 300 if ch["cycles"] >= 300 or r["fail"] else None     # C666: DF = P N / 300
        cubes.append(r)
        done += 1
    progress(total, total, "")
    return dict(project=project, chamber=ch, cycles=cycles, bands=bands, cubes=cubes)


HEAD = ["cube", "mix", "wc", "air_%", "fc_MPa", "cycle", "rdem_%", "mass_loss_%", "strength_%"]


def table(res):
    """Rows for the results file: one per cube and stored cycle."""
    return [[r["slot"] + 1, r["mix"]["name"], r["mix"]["wc"], round(r["mix"]["air"], 2), round(r["mix"]["fc"], 1), int(n), round(100 * r["E"][n], 2),
             round(r["mass"][j], 3), round(100 * r["strength"][n], 2)] for r in res["cubes"] for j, n in enumerate(r["at"])]


def summary(res):
    """Header and rows: one per cube, at the end of the test."""
    ch = res["chamber"]
    head = ["cube", "mix", "procedure", "edge_mm", "wc", "cement_kg/m3", "air_%", "fc_MPa", "spacing_factor_mm", "cycles", "rdem_%",
            "mass_loss_%", "strength_%", "cycle_at_60_%", "durability_factor"]
    return head, [[r["slot"] + 1, r["mix"]["name"], ch["procedure"], ch["size"], r["mix"]["wc"], r["mix"]["cement"], round(r["mix"]["air"], 2),
                   round(r["mix"]["fc"], 1), round(spacing(r["mix"]), 3), ch["cycles"], round(100 * r["E"][-1], 2), round(r["mass"][-1], 3),
                   round(100 * r["strength"][-1], 2), r["fail"] or "", "" if r["DF"] is None else round(r["DF"], 1)] for r in res["cubes"]]


def write_csv(path, head, rows):
    import csv
    with open(path, "w", newline="", encoding="utf-8-sig") as f:        # the mark makes Excel read the names correctly
        w = csv.writer(f)
        w.writerow(head)
        w.writerows(rows)


def save(folder, res):
    """Write a finished test to a folder. project.json reopens it: the same inputs and seed give the same cubes."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "project.json").write_text(json.dumps(res["project"], indent=1), encoding="utf-8")
    write_csv(folder / "summary.csv", *summary(res))
    write_csv(folder / "history.csv", HEAD, table(res))
    names = {k: res["project"]["mixes"][k]["name"] for k in res["cycles"]}
    write_csv(folder / "temperature.csv", ["mix", "minute", "chamber_C", "core_C"],
              [[names[k], *(round(float(v), 2) for v in x)] for k, c in res["cycles"].items() for x in zip(c["time"], c["plant"], c["core"])])
    write_csv(folder / "laboratory_range.csv", ["mix", "cycle", "rdem_low_%", "rdem_typical_%", "rdem_high_%"],
              [[names[k], n, *(round(100 * float(v), 2) for v in x)] for k, b in res["bands"].items() for n, x in enumerate(zip(*b[::-1]))])
