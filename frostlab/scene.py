"""The chamber and its cubes in 3D. Shapes and colours come from the stored results; only the stone pattern in scaled spots is decoration."""
import numpy as np
import pyvista as pv
from matplotlib.colors import LinearSegmentedColormap, to_rgb

from . import model as M, theme as T

LAYERS = {"Appearance": "look", "Damage": "D", "Temperature": "T"}
DAMAGE = LinearSegmentedColormap.from_list("damage", [T.CONCRETE, "#E8BFA8", "#FA8A55", T.ACCENT])
COLS = 4


def pitch(size):
    return 1.6 * size, 1.7 * size


def origin(slot, size):
    """Lower corner of a place in the rack; place 1 is top left."""
    px, pz = pitch(size)
    return np.array([slot % COLS * px, 0.0, (M.SLOTS // COLS - 1 - slot // COLS) * pz])


def cold_warm(lo, hi):
    """Blue below 0 °C, white at 0, sand above."""
    z = -lo / (hi - lo)
    return LinearSegmentedColormap.from_list("t", [(0, "#0B3C6F"), (z * .6, "#5FA5D6"), (z, "#FFFFFF"), (1, "#D08A4E")])


def chamber(pl, size):
    """Walls, open front and wire shelves."""
    px, pz = pitch(size)
    n = M.SLOTS // COLS
    g = 0.3 * size
    b = (-g, COLS * px - .6 * size + g, -g, size + g, -g, n * pz - .7 * size + 1.2 * g)
    box = pv.Box(b)
    pl.add_mesh(box.extract_cells([i for i in range(6) if abs(box.extract_cells([i]).bounds[3] - b[2]) > 1e-6]), color="#F1F2F3",
                ambient=.55, diffuse=.45, show_edges=False)
    pl.add_mesh(box.extract_feature_edges(30), color=T.INK, line_width=2)
    lines = pv.MultiBlock()
    for i in range(n):
        z = i * pz - .02 * size
        for y in np.linspace(-.1 * size, 1.1 * size, 7):
            lines.append(pv.Line((b[0], y, z), (b[1], y, z)))
    pl.add_mesh(lines.combine(), color=T.MUTED, line_width=2)


def stones(skin):
    """0 for mortar, 1 to 3 for three kinds of stone, per surface point: random spheres of 3 to 9 mm radius."""
    if not hasattr(skin, "stones"):
        from scipy.spatial import cKDTree
        rng = np.random.default_rng(int(skin.weak[0] * 1e6))
        n = int(skin.size ** 3 / 2200)
        d, i = cKDTree(rng.uniform(0, skin.size, (n, 3))).query(skin.ijk * M.TILE)
        skin.stones = np.where(d < rng.uniform(3, 9, n)[i], rng.integers(1, 4, n)[i], 0)
        skin.grain = rng.normal(0, .015, (len(d), 1))
    return skin.stones


def look(skin, depth, surface_T, wet):
    """Colour per surface point: concrete, stones where the skin has scaled off, frost where the surface is below zero in air."""
    under = np.array([to_rgb(c) for c in ("#D3CDBF", "#8A7867", "#6C7278", "#A79C8C")])[stones(skin)]
    bare = np.clip((depth - .3) / .9, 0, 1)[:, None]
    c = np.array(to_rgb("#C4C5C2")) * (1 - bare) + under * bare + skin.grain
    if surface_T is not None and not wet:
        frost = np.clip(-surface_T / 12, 0, .75)[:, None]
        c = c * (1 - frost) + np.array([.96, .98, 1.0]) * frost
    return (255 * np.clip(c, 0, 1)).astype(np.uint8)


def surface_mesh(skin, depth, rgb):
    n = len(skin.quads)
    m = pv.PolyData(skin.points(depth), np.c_[np.full(n, 4), skin.quads].ravel())
    m.point_data["rgb"] = rgb
    return m


def block(values, size, cut):
    """Cell values as a block, optionally without its front upper right octant."""
    n = len(values)
    g = pv.ImageData(dimensions=(n + 1,) * 3, spacing=(size / n,) * 3)
    g.cell_data["v"] = values.ravel(order="F")
    g = g.cell_data_to_point_data()
    if cut:
        c = g.cell_centers().points
        g = g.extract_cells(~((c[:, 0] > size / 2) & (c[:, 1] < size / 2) & (c[:, 2] > size / 2)))
    return g


def draw(pl, project, res, j, f, layer, cut, only, skins):
    """Draw the rack (or one cube) at stored cycle j and time frame f. res=None draws the untested cubes."""
    pl.suppress_rendering = True                       # one render at the end, by the caller
    pl.clear_actors()
    for t in list(pl.scalar_bars.keys()):
        pl.remove_scalar_bar(t, render=False)
    ch = M.CHAMBER | project["chamber"]
    size, key, wet = ch["size"], LAYERS[layer], ch["procedure"] == "A"
    tested = {r["slot"]: r for r in res["cubes"]} if res else {}
    if only is None:
        chamber(pl, size)
    lo, hi = -20.0, 10.0
    for slot, k in enumerate(project["slots"]):
        if k is None or (only is not None and slot != only):
            continue
        at, r = origin(slot, size), tested.get(slot)
        Tc = M.mirror(res["cycles"][k]["T"][f]) if r else None
        D = r["D"][j] if r else None
        if key == "look" or r is None:
            s = r["skin"] if r else skins(size, slot)
            d = s.depth(D) if r else np.zeros(len(s.ijk))
            Ts = None
            if r:
                i = np.clip((s.ijk * M.TILE / M.CELL).astype(int), 0, len(Tc) - 1)
                Ts = Tc[tuple(i.T)]
            m = surface_mesh(s, d, look(s, d, Ts, wet))
            pl.add_mesh(m.translate(at), scalars="rgb", rgb=True, ambient=.30, diffuse=.85, specular=.05)
        else:
            kw = dict(cmap=DAMAGE, clim=[0, 1]) if key == "D" else dict(cmap=cold_warm(lo, hi), clim=[lo, hi])
            pl.add_mesh(block(D if key == "D" else Tc, size, cut).translate(at), scalars="v", show_scalar_bar=False, ambient=.4, diffuse=.7, **kw)
        if wet and key == "look":                      # Procedure A: container with water, white once it has frozen
            ice = Tc is not None and Tc[-1].mean() < -1
            g = .06 * size
            pl.add_mesh(pv.Box((at[0] - g, at[0] + size + g, -g, size + g, at[2] - .02 * size, at[2] + size + g)),
                        color="#F4FAFF" if ice else "#5FA5D6", opacity=.35 if ice else .07, ambient=.6)
        if only is None:
            pl.add_mesh(pv.Box((at[0], at[0] + size, -.32 * size, -.30 * size, at[2] - .13 * size, at[2] - .08 * size)), color=T.MIXES[k], ambient=1, diffuse=0)
    if res and key != "look" and pl.actors:
        name = "Damage" if key == "D" else "°C"
        kw = dict(cmap=DAMAGE, clim=[0, 1]) if key == "D" else dict(cmap=cold_warm(lo, hi), clim=[lo, hi])
        dot = pv.PolyData(at[None] + size / 2)
        dot["v"] = [0.0]
        pl.add_mesh(dot, scalars="v", opacity=0, scalar_bar_args=dict(title=name, color=T.INK, title_font_size=15, label_font_size=13, vertical=True,
                    position_x=.92, position_y=.25, height=.5, width=.045, fmt="%.2f" if key == "D" else "%.0f", n_labels=4 if key == "T" else 5), **kw)
        for bar in pl.scalar_bars.values():
            for q in (bar.GetTitleTextProperty(), bar.GetLabelTextProperty()):
                q.SetFontFamily(4)                     # VTK_FONT_FILE
                q.SetFontFile(str(T.ASSETS / "Barlow-Medium.ttf"))
    pl.suppress_rendering = False
