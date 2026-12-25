"""Desktop interface: Concrete, Chamber, Results. Its look is in theme.py, the 3D view in scene.py."""
import json
import sys
import traceback
from pathlib import Path

import numpy as np
from PySide6 import QtCore, QtGui, QtWidgets as W
from PySide6.QtCore import Qt
from pyvistaqt import QtInteractor
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure

from . import model as M, scene, theme as T

APP = "ConcreteFrost3D"
CURVES = {"Relative dynamic modulus": "E", "Mass loss": "mass", "Compressive strength": "strength"}
START = dict(mixes=[M.MIX | dict(name="Plain", air=2.0), M.MIX | dict(name="Air-entrained", air=5.5, entrained=True, surface=25.0)],
             slots=[0, 0, 0, None, 1, 1, 1] + [None] * 5, chamber=dict(M.CHAMBER))


def label(text, name=None, wrap=True):
    q = W.QLabel(text)
    q.setWordWrap(wrap)
    if name:
        q.setObjectName(name)
    return q


class Wheelless(QtCore.QObject):
    """Scrolling the form must not change a number under the pointer."""

    def eventFilter(self, o, e):
        if e.type() == QtCore.QEvent.Wheel and not o.hasFocus():
            e.ignore()
            return True
        return False


class Worker(QtCore.QThread):
    step = QtCore.Signal(int, int, str)
    ready = QtCore.Signal(object)
    failed = QtCore.Signal(str)

    def __init__(self, project):
        super().__init__()
        self.project = project

    def run(self):
        try:
            self.ready.emit(M.run(self.project, self.step.emit))
        except ValueError as e:
            self.failed.emit(str(e))
        except Exception:
            self.failed.emit("The calculation stopped unexpectedly.\n\n" + traceback.format_exc())


class Window(W.QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(APP)
        self.resize(1520, 940)
        self.setMinimumSize(1040, 700)
        self.p = json.loads(json.dumps(START))
        self.mix, self.cube = 0, 0
        self.res = self.worker = self.path = None
        self.filling, self.fields, self.skins = False, [], {}
        self.nowheel = Wheelless(self)
        self.timer = QtCore.QTimer(self, interval=150, singleShot=True, timeout=self.draw)
        self.player = QtCore.QTimer(self, interval=110, timeout=self.tick)
        self._layout()
        self.fill()
        self.show_stage(1)
        self.draw()
        self.home()

    # ---- form ----------------------------------------------------------
    def field(self, form, text, where, key, unit="", lo=0.0, hi=1e4, dec=0, step=1.0, tip=""):
        """Number bound to the selected mix (where='mix') or to the chamber."""
        w = W.QDoubleSpinBox(decimals=dec, minimum=lo, maximum=hi, singleStep=step, suffix=" " + unit if unit else "")
        w.setKeyboardTracking(False)
        w.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        w.setLocale(QtCore.QLocale.c())
        w.setGroupSeparatorShown(False)
        w.setMinimumWidth(90)
        w.setToolTip(tip)
        w.setAccessibleName(text)
        w.setFocusPolicy(Qt.StrongFocus)
        w.installEventFilter(self.nowheel)
        form.addRow(text, w)
        form.labelForField(w).setMinimumWidth(T.LABEL)
        form.labelForField(w).setToolTip(tip)
        base = M.MIX if where == "mix" else M.CHAMBER

        def changed(v):
            if not self.filling:
                self.store(where)[key] = type(base[key])(v)
                self.edited()
        w.valueChanged.connect(changed)
        self.fields.append((w, where, key))
        return w

    def store(self, where):
        return self.p["mixes"][self.mix] if where == "mix" else self.p["chamber"]

    def page(self, title):
        body = W.QWidget(objectName="page")
        v = W.QVBoxLayout(body)
        v.setContentsMargins(T.S4, T.S3, T.S4, T.S4)
        v.setSpacing(0)
        v.addWidget(label(title, "title"))
        v.addSpacing(T.S3)
        sc = W.QScrollArea(widgetResizable=True)
        sc.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        sc.setWidget(body)
        self.stack.addWidget(sc)
        return v

    def section(self, v, *a, **k):
        s = T.Section(*a, **k)
        v.addWidget(s)
        return s.form

    @staticmethod
    def segments(options, picked):
        """Row of joined buttons, one of them on. Returns the row and its button group."""
        g, row = W.QButtonGroup(), W.QHBoxLayout()
        row.setSpacing(0)
        for i, t in enumerate(options):
            b = W.QPushButton(t, objectName="seg", checkable=True)
            if not i:
                b.setStyleSheet("margin-left: 0;")
            g.addButton(b, i)
            row.addWidget(b)
        g.idClicked.connect(picked)
        row.group = g
        return row

    # ---- layout --------------------------------------------------------
    def _layout(self):
        root = W.QWidget(objectName="surface")
        outer = W.QVBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        outer.addWidget(self._masthead())
        h = W.QHBoxLayout()
        h.setSpacing(0)
        outer.addLayout(h, 1)
        rail = W.QWidget(objectName="rail")
        rail.setFixedWidth(T.RAIL)
        rv = W.QVBoxLayout(rail)
        rv.setContentsMargins(0, 0, 0, 0)
        rv.setSpacing(0)
        self.stages = W.QButtonGroup(self)
        for i, t in enumerate(("Concrete", "Chamber", "Results")):
            b = T.StageButton(i + 1, t)
            self.stages.addButton(b, i)
            rv.addWidget(b)
        self.stages.idClicked.connect(self.show_stage)
        rv.addStretch()
        self.marker = W.QFrame(rail)
        self.marker.setStyleSheet(f"background: {T.ACCENT};")
        self.marker.setGeometry(0, 0, 6, 92)
        self.marker.setAttribute(Qt.WA_TransparentForMouseEvents)
        h.addWidget(rail)
        self.panel = W.QWidget(objectName="panel")
        v = W.QVBoxLayout(self.panel)
        v.setContentsMargins(0, 0, 1, 0)
        v.setSpacing(0)
        self.stack = W.QStackedWidget()
        v.addWidget(self.stack, 1)
        v.addWidget(self._footer())
        h.addWidget(self.panel)
        h.addWidget(self._view(), 1)
        self.setCentralWidget(root)
        self._page_concrete()
        self._page_chamber()
        self._page_results()
        for key, f in (("Ctrl+O", self.open), ("Ctrl+S", self.save), ("Ctrl+Shift+S", self.save_as), ("F5", self.run), ("Ctrl+E", self.save_results)):
            QtGui.QShortcut(QtGui.QKeySequence(key), self, f)

    def _masthead(self):
        bar = W.QWidget(objectName="mast")
        bar.setAttribute(Qt.WA_StyledBackground)
        bar.setFixedHeight(48)
        m = W.QHBoxLayout(bar)
        m.setContentsMargins(15, 0, T.S3, 1)
        m.setSpacing(T.S1)
        m.addWidget(label(APP, "brand", False))
        m.addSpacing(T.S3)
        self.project_name = label("", "project", False)
        m.addWidget(self.project_name)
        m.addStretch()
        for t, tip, f in (("Open", "Open a project (Ctrl+O)", self.open), ("Save", "Save the project (Ctrl+S)", self.save),
                          ("Save as", "Save under a new name (Ctrl+Shift+S)", self.save_as), ("Method", "What the simulation does and its limits", self.about)):
            b = W.QPushButton(t, objectName="plain", toolTip=tip)
            b.clicked.connect(lambda _=False, f=f: f())
            m.addWidget(b)
        return bar

    def _footer(self):
        foot = W.QWidget(objectName="foot")
        foot.setAttribute(Qt.WA_StyledBackground)
        v = W.QVBoxLayout(foot)
        v.setContentsMargins(T.S4, T.S3, T.S4, T.S3)
        v.setSpacing(T.S2)
        self.problem = label("", "error")
        self.problem.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.problem.hide()
        v.addWidget(self.problem)
        self.run_btn = W.QPushButton("Run the test", objectName="run", toolTip="Run the test (F5)")
        self.run_btn.setCursor(Qt.PointingHandCursor)
        self.run_btn.clicked.connect(self.run)
        v.addWidget(self.run_btn)
        self.prog = W.QProgressBar(textVisible=False)
        self.prog.setAccessibleName("Progress")
        v.addWidget(self.prog)
        self.status = label("", "note")
        self.status.setMinimumHeight(34)
        self.status.setAlignment(Qt.AlignTop)
        v.addWidget(self.status)
        return foot

    def _view(self):
        right = W.QWidget(objectName="surface")
        v = W.QVBoxLayout(right)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)
        self.band = T.Readouts()
        v.addWidget(self.band)
        tools = W.QWidget(objectName="tools")
        tools.setAttribute(Qt.WA_StyledBackground)
        self.tools = W.QGridLayout(tools)
        self.tools.setContentsMargins(T.S3, T.S2, T.S3, T.S2)
        self.tools.setSpacing(T.S2)
        self.tools.setColumnStretch(1, 1)
        t, self.tool_right = W.QHBoxLayout(), W.QWidget()
        t.setSpacing(T.S3)
        self.tools.addLayout(t, 0, 0)
        self.scope = self.segments(("Whole chamber", "One cube"), lambda _: (self.draw(), self.home()))
        self.scope.group.button(0).setChecked(True)
        t.addLayout(self.scope)
        self.which = W.QComboBox(toolTip="Cube shown in the figures and in the single view")
        self.which.setAccessibleName("Selected cube")
        self.which.setMinimumWidth(190)
        self.which.activated.connect(lambda i: self.select(self.which.itemData(i)))
        t.addWidget(self.which)
        t = W.QHBoxLayout(self.tool_right)
        t.setContentsMargins(0, 0, 0, 0)
        t.setSpacing(T.S3)
        self.layer = self.segments(tuple(scene.LAYERS), lambda i: (self.cut.setEnabled(i > 0), self.draw()))
        self.layer.group.button(0).setChecked(True)
        t.addLayout(self.layer)
        self.cut = W.QCheckBox("Cut open", checked=True, enabled=False, toolTip="Remove a corner to see inside, for damage and temperature")
        self.cut.toggled.connect(self.draw)
        t.addWidget(self.cut)
        t.addStretch()
        b = W.QPushButton("Reset view")
        b.clicked.connect(self.home)
        t.addWidget(b)
        v.addWidget(tools)

        split = W.QSplitter(Qt.Vertical)
        self.plot = QtInteractor(split)
        self.plot.set_background(T.STAGE)
        if sys.platform == "win32":
            self.plot.enable_anti_aliasing("ssaa")
        split.addWidget(self.plot)
        low = W.QWidget(objectName="surface")
        low.setMinimumHeight(290)
        lv = W.QVBoxLayout(low)
        lv.setContentsMargins(T.S3, T.S2, T.S3, T.S2)
        lv.setSpacing(T.S1)
        g = W.QGridLayout()
        g.setHorizontalSpacing(T.S3)
        self.play, self.cyc, self.cyc_txt = self._slider(g, 0, "Play the test", "Cycle")
        self.play1, self.clock, self.clock_txt = self._slider(g, 1, "Play one cycle", "Time in the cycle")
        lv.addLayout(g)
        self.fig = Figure(figsize=(8, 2.4), dpi=100, facecolor=T.SURFACE, layout="constrained")
        self.canvas = FigureCanvasQTAgg(self.fig)
        self.canvas.setAccessibleName("Curves of the test")
        for e in ("button_press_event", "motion_notify_event"):
            self.canvas.mpl_connect(e, self.scrub)
        self.curve = W.QComboBox(self.canvas)
        self.curve.addItems(list(CURVES))
        self.curve.setAccessibleName("Curve shown")
        self.curve.setFixedWidth(220)
        self.curve.move(8, 0)
        self.curve.currentIndexChanged.connect(lambda _: self.chart())
        self.curve.hide()
        lv.addWidget(self.canvas, 1)
        split.addWidget(low)
        split.setStretchFactor(0, 3)
        split.setStretchFactor(1, 1)
        split.setSizes([540, 300])
        split.setHandleWidth(1)
        split.setChildrenCollapsible(False)
        v.addWidget(split, 1)
        return right

    def _slider(self, grid, row, button, name):
        b = W.QPushButton(button, enabled=False)
        b.setFixedWidth(140)
        b.clicked.connect(lambda: self.toggle(row))
        s = W.QSlider(Qt.Horizontal, minimum=0, maximum=0, enabled=False)
        s.setAccessibleName(name)
        s.valueChanged.connect(lambda _: self.draw())
        t = label("", "note", False)
        t.setMinimumWidth(150)
        for i, w in enumerate((b, s, t)):
            grid.addWidget(w, row, i)
        return b, s, t

    def resizeEvent(self, e):
        super().resizeEvent(e)
        bp = next(b for b in T.BREAKPOINTS if self.width() >= b[0])
        if bp is not getattr(self, "bp", None):
            self.bp = bp
            self.panel.setFixedWidth(bp[1])
            self.band.shown = bp[2]
            self.tools.removeWidget(self.tool_right)
            self.tools.addWidget(self.tool_right, *((0, 1) if bp[3] else (1, 0, 1, 2)))
            self.chart()

    def _page_concrete(self):
        v = self.page("Concrete")
        f = self.section(v, "Mixes", "Up to four mixes can share the chamber.")
        self.mix_row = self.segments("1234", self.pick_mix)
        f.addRow(self.mix_row)
        r = W.QHBoxLayout()
        self.add_btn, self.del_btn = W.QPushButton("Add a mix"), W.QPushButton("Remove this mix")
        self.add_btn.clicked.connect(self.add_mix)
        self.del_btn.clicked.connect(self.del_mix)
        r.addWidget(self.add_btn)
        r.addWidget(self.del_btn)
        f.addRow(r)
        f = self.section(v, "Composition")
        self.name = W.QLineEdit(maxLength=24)
        self.name.setAccessibleName("Name")
        self.name.editingFinished.connect(self.rename)
        f.addRow("Name", self.name)
        self.field(f, "Water–cement ratio", "mix", "wc", "", .25, .80, 2, .01)
        self.field(f, "Cement", "mix", "cement", "kg/m³", 150, 700, 0, 10)
        self.field(f, "Air content", "mix", "air", "%", .3, 12, 1, .1, "Measured on the fresh concrete.")
        self.ae = W.QCheckBox("Air-entraining admixture")
        self.ae.setToolTip("Sets the specific surface of the air voids to 25 per mm with the admixture and 12 per mm without.")
        self.ae.toggled.connect(self.entrain)
        f.addRow(self.ae)
        self.field(f, "Void surface", "mix", "surface", "1/mm", 5, 60, 0, 1, "Specific surface of the air voids (ASTM C457). Enter your own if you have measured it.")
        f = self.section(v, "Strength")
        self.field(f, "Compressive", "mix", "fc", "MPa", 12, 120, 0, 1, "Mean value at the start of the test. It sets the tensile strength that resists the ice.")
        self.derived = label("", "warn")
        v.addWidget(self.derived)
        v.addStretch()

    def _page_chamber(self):
        v = self.page("Chamber")
        f = self.section(v, "Cubes", "Choose a mix, then click a place in the rack to put a cube in or take it out.")
        self.brush = W.QComboBox()
        self.brush.setAccessibleName("Mix to place")
        f.addRow("Mix to place", self.brush)
        f.labelForField(self.brush).setMinimumWidth(T.LABEL)
        g = W.QGridLayout()
        g.setSpacing(T.S1)
        self.slot_btn = []
        for i in range(M.SLOTS):
            b = W.QPushButton(objectName="slot")
            b.clicked.connect(lambda _=False, i=i: self.place(i))
            self.slot_btn.append(b)
            g.addWidget(b, i // scene.COLS, i % scene.COLS)
        f.addRow(g)
        r = W.QHBoxLayout()
        for t, fn in (("Fill empty places", self.fill_rack), ("Empty the chamber", self.clear_rack)):
            b = W.QPushButton(t)
            b.clicked.connect(fn)
            r.addWidget(b)
        f.addRow(r)
        self.field(f, "Cube edge", "ch", "size", "mm", 50, 150, 0, 10, "In steps of 10 mm.")
        f = self.section(v, "ASTM C666")
        self.proc = self.segments(("A  In water", "B  In air"), self.set_procedure)
        self.proc.group.button(0).setToolTip("Rapid freezing and thawing in water")
        self.proc.group.button(1).setToolTip("Rapid freezing in air and thawing in water")
        f.addRow(self.proc)
        self.field(f, "Cycles", "ch", "cycles", "", 10, 1000, 0, 50, "C666 runs 300 cycles, or stops at a relative dynamic modulus of 60 %.")
        f = self.section(v, "Plant settings", folded=True)
        self.field(f, "Cold setting", "ch", "cold", "°C", -60, -5, 1, 1)
        self.field(f, "Warm setting", "ch", "warm", "°C", 5, 40, 1, 1)
        self.field(f, "Core minimum", "ch", "core_low", "°C", -40, -2, 1, 1, "The plant changes over when the cube centre gets here. C666: -18 ± 2 °C.")
        self.field(f, "Core maximum", "ch", "core_high", "°C", 1, 20, 1, 1, "C666: 4 ± 2 °C.")
        self.field(f, "Air-side transfer", "ch", "h_air", "W/m²K", 5, 200, 0, 5, "Heat transfer while freezing in air, Procedure B.")
        f = self.section(v, "Variation", folded=True)
        self.field(f, "Damage rate", "ch", "rate", "×", .05, 10, 2, .1, "1.00 is a typical laboratory. Change it to match a mix you have tested in your own chamber.")
        self.field(f, "Between cubes", "ch", "scatter", "%", 0, 30, 1, 1, "Standard deviation of air content and strength between cubes of one mix.")
        self.field(f, "Random seed", "ch", "seed", "", 0, 99999, 0, 1, "The same seed gives the same cubes.")
        v.addStretch()

    def _page_results(self):
        v = self.page("Results")
        self.empty = label("Results appear here after a test.", "empty")
        v.addWidget(self.empty)
        self.box = W.QWidget()
        bv = W.QVBoxLayout(self.box)
        bv.setContentsMargins(0, 0, 0, 0)
        v.addWidget(self.box)
        f = self.section(bv, "Save", "Saves all tables, charts and pictures in one folder, with the project so that the test can be opened again.")
        b = W.QPushButton("Save results", toolTip="Tables, charts, pictures and the project in one folder (Ctrl+E)")
        b.clicked.connect(self.save_results)
        f.addRow(b)
        for t, fn in (("Picture of the 3D view (PNG)", self.ex_png), ("Chart (PNG, PDF, SVG)", self.ex_chart)):
            b = W.QPushButton(t, objectName="list")
            b.clicked.connect(fn)
            f.addRow(b)
        f = self.section(bv, "Cubes", "Values at the cycle set below the 3D view. Click a row to select a cube.")
        self.tab = W.QTableWidget(0, 6)
        self.tab.setHorizontalHeaderLabels(["Cube", "Modulus\n%", "Mass\nloss %", "Strength\n%", "60 % at\ncycle", "DF"])
        self.tab.verticalHeader().hide()
        self.tab.setEditTriggers(W.QAbstractItemView.NoEditTriggers)
        self.tab.setSelectionBehavior(W.QAbstractItemView.SelectRows)
        self.tab.setSelectionMode(W.QAbstractItemView.SingleSelection)
        self.tab.horizontalHeader().setSectionResizeMode(W.QHeaderView.Stretch)
        self.tab.horizontalHeader().setSectionResizeMode(0, W.QHeaderView.Fixed)
        self.tab.setColumnWidth(0, 98)
        self.tab.horizontalHeader().setStyleSheet("QHeaderView::section { padding: 6px 0; font-size: 12px; font-weight: 500; }")
        self.tab.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.tab.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.tab.horizontalHeaderItem(4).setToolTip("Cycle at which the relative dynamic modulus falls below 60 %, the end of a C666 test")
        self.tab.horizontalHeaderItem(5).setToolTip("Durability factor, modulus x cycles / 300. Needs 300 cycles or a failed cube.")
        self.tab.cellClicked.connect(lambda r, _: self.select(self.res["cubes"][r]["slot"]))
        f.addRow(self.tab)
        f = self.section(bv, "Cycle")
        self.cycle_txt = label("")
        f.addRow(self.cycle_txt)
        self.box.hide()
        v.addStretch()

    # ---- project -> form -----------------------------------------------
    def fill(self):
        """Write the project into every control."""
        self.filling = True
        n = len(self.p["mixes"])
        self.mix = min(self.mix, n - 1)
        for i, b in enumerate(self.mix_row.group.buttons()):
            b.setVisible(i < n)
            b.setChecked(i == self.mix)
        self.add_btn.setEnabled(n < 4)
        self.del_btn.setEnabled(n > 1)
        m = self.store("mix")
        self.name.setText(m["name"])
        self.ae.setChecked(m["entrained"])
        for w, where, key in self.fields:
            w.setValue(self.store(where)[key])
        self.proc.group.button("AB".index(self.p["chamber"]["procedure"])).setChecked(True)
        brush = max(0, self.brush.currentIndex())
        self.brush.clear()
        for i, x in enumerate(self.p["mixes"]):
            pm = QtGui.QPixmap(12, 12)
            pm.fill(QtGui.QColor(T.MIXES[i]))
            self.brush.addItem(QtGui.QIcon(pm), x["name"])
        self.brush.setCurrentIndex(min(brush, n - 1))
        self.which.clear()
        for i, (b, s) in enumerate(zip(self.slot_btn, self.p["slots"])):
            name = "" if s is None else self.p["mixes"][s]["name"]
            short = b.fontMetrics().elidedText(name, Qt.ElideRight, 66)
            b.setText(f"{i + 1}\n{short}")
            b.setToolTip(f"Place {i + 1}: {name or 'empty'}")
            b.setAccessibleName(b.toolTip())
            b.setStyleSheet(f"color: {T.MUTED};" if s is None else f"border-bottom: 5px solid {T.MIXES[s]}; font-weight: 600;")
            if s is not None:
                self.which.addItem(f"Cube {i + 1}, {name}", i)
        used = [i for i, s in enumerate(self.p["slots"]) if s is not None]
        if self.cube not in used and used:
            self.cube = used[0]
        self.which.setCurrentIndex(self.which.findData(self.cube))
        self.which.setEnabled(bool(used))
        self.project_name.setText(Path(self.path).stem if self.path else "")
        self.filling = False
        self.validate()

    def validate(self):
        m = self.store("mix")
        cap = M.capillary(m)
        if cap > 0:
            s = M.spacing(m)
            self.derived.setText(f"Spacing factor {s:.2f} mm" + (" (0.20 mm or less is the usual target). " if s > .2 else ", within the usual 0.20 mm target. ")
                                 + f"Freezable water about {1000 * cap * M.paste(m):.0f} kg/m³. Tensile strength {M.tensile(m):.1f} MPa.")
        else:
            self.derived.setText("")
        err = M.check(self.p["mixes"], self.p["slots"], self.p["chamber"])
        self.problem.setText("\n".join(err))
        self.problem.setVisible(bool(err))
        self.run_btn.setEnabled(not err and not self.worker)

    def edited(self):
        """An input changed: the stored results no longer belong to it."""
        if self.res:
            self.res = None
            self.player.stop()
            self.say("Inputs changed. Run the test again.")
            self.show_results()
        self.validate()
        self.timer.start()

    def pick_mix(self, i):
        self.mix = i
        self.fill()

    def add_mix(self):
        self.p["mixes"].append(self.store("mix") | dict(name=f"Mix {len(self.p['mixes']) + 1}"))
        self.mix = len(self.p["mixes"]) - 1
        self.fill()
        self.edited()

    def del_mix(self):
        k = self.mix
        del self.p["mixes"][k]
        self.p["slots"] = [None if s == k else s - (s is not None and s > k) if s is not None else None for s in self.p["slots"]]
        self.fill()
        self.edited()

    def rename(self):
        t = self.name.text().strip()
        if t and t != self.store("mix")["name"]:
            self.store("mix")["name"] = t
            self.fill()
            self.edited()

    def entrain(self, on):
        if not self.filling:
            self.store("mix").update(entrained=on, surface=M.SURFACE[on])
            self.fill()
            self.edited()

    def set_procedure(self, i):
        self.p["chamber"]["procedure"] = "AB"[i]
        self.edited()

    def place(self, i):
        k = self.brush.currentIndex()
        self.p["slots"][i] = None if self.p["slots"][i] == k else k
        self.fill()
        self.edited()

    def fill_rack(self):
        self.p["slots"] = [self.brush.currentIndex() if s is None else s for s in self.p["slots"]]
        self.fill()
        self.edited()

    def clear_rack(self):
        self.p["slots"] = [None] * M.SLOTS
        self.fill()
        self.edited()

    def select(self, slot):
        self.cube = slot
        self.which.setCurrentIndex(self.which.findData(slot))
        self.draw()
        if self.scope.group.checkedId() == 1:
            self.home()

    # ---- run -----------------------------------------------------------
    def run(self):
        if self.worker or not self.run_btn.isEnabled():
            return
        self.player.stop()
        self.worker = Worker(json.loads(json.dumps(self.p)))
        self.worker.step.connect(self.on_step)
        self.worker.ready.connect(self.on_ready)
        self.worker.failed.connect(self.on_failed)
        self.worker.finished.connect(self.on_finished)
        self.run_btn.setEnabled(False)
        self.run_btn.setText("Testing…")
        self.panel_enabled(False)
        self.worker.start()

    def panel_enabled(self, on):
        self.stack.setEnabled(on)

    def on_step(self, i, n, text):
        self.prog.setMaximum(n)
        self.prog.setValue(i)
        if text:
            self.say(text)

    def on_ready(self, res):
        self.res = res

    def on_failed(self, t):
        self.problem.setText(t)
        self.problem.show()
        self.say("The test did not finish.")

    def on_finished(self):
        self.worker = None
        self.run_btn.setText("Run the test")
        self.run_btn.setEnabled(True)
        self.panel_enabled(True)
        if not self.res:
            return
        self.show_results()
        self.show_stage(2)
        self.toggle(0)

    def show_results(self):
        on = self.res is not None
        self.empty.setVisible(not on)
        self.box.setVisible(on)
        for w, s in ((self.play, self.cyc), (self.play1, self.clock)):
            w.setEnabled(on)
            s.setEnabled(on)
            s.blockSignals(True)
            s.setMaximum(0)
            s.blockSignals(False)
        self.curve.setVisible(on)
        if not on:
            self.prog.setValue(0)
            self.name_buttons()
            return
        for s, n in ((self.cyc, len(self.res["cubes"][0]["at"])), (self.clock, len(next(iter(self.res["cycles"].values()))["time"]))):
            s.blockSignals(True)
            s.setMaximum(n - 1)
            s.setValue(0)
            s.blockSignals(False)
        self.tab.setRowCount(len(self.res["cubes"]))
        self.tab.setFixedHeight(self.tab.horizontalHeader().sizeHint().height() + self.tab.verticalHeader().length() + 2)
        out = []
        for k, c in self.res["cycles"].items():
            out.append(f"<b>{self.res['project']['mixes'][k]['name']}</b>: {c['total'] / 60:.1f} h, freezing {c['freeze']:.0f} min, thawing {c['thaw']:.0f} min.")
            miss = [t for t, ok in M.standard(self.res["chamber"], c) if not ok]
            out.append("Outside C666: " + "; ".join(miss).lower() + "." if miss else "Meets the C666 limits on the cycle.")
        self.cycle_txt.setText("<br>".join(out))
        n = len(self.res["cubes"])
        self.say(f"Finished {n} cube{'s' * (n > 1)}, {self.res['chamber']['cycles']} cycles.")

    def say(self, t):
        self.status.setText(t)

    def show_stage(self, i):
        b = self.stages.button(i)
        b.setChecked(True)
        T.animate(self.marker, b"pos", self.marker.pos(), QtCore.QPoint(0, i * b.height()))
        self.marker.raise_()
        self.stack.setCurrentIndex(i)

    # ---- play ----------------------------------------------------------
    def toggle(self, row):
        """Start or stop playing: row 0 the whole test, row 1 the temperatures of one cycle."""
        s = (self.cyc, self.clock)[row]
        if self.player.isActive() and self.playing == row:
            self.player.stop()
        else:
            self.playing = row
            if s.value() == s.maximum():
                s.setValue(0)
            self.player.start()
        self.name_buttons()

    def name_buttons(self):
        now = self.playing if self.player.isActive() else None
        self.play.setText("Pause" if now == 0 else "Play the test")
        self.play1.setText("Pause" if now == 1 else "Play one cycle")

    def tick(self):
        s = (self.cyc, self.clock)[self.playing]
        if s.value() >= s.maximum():
            self.player.stop()
            self.name_buttons()
        else:
            s.setValue(s.value() + 1)

    # ---- drawing -------------------------------------------------------
    def home(self):
        self.plot.view_vector((.3, -1, .22), (0, 0, 1))
        self.plot.reset_camera()
        self.plot.camera.zoom(1.3 if self.scope.group.checkedId() == 0 else 1.2)
        self.plot.render()

    def skin(self, size, slot):
        """Untested cube for the preview."""
        if (size, slot) not in self.skins:
            self.skins = {k: v for k, v in self.skins.items() if k[0] == size}
            self.skins[size, slot] = M.Skin(size, slot)
        return self.skins[size, slot]

    def picked(self):
        return next((r for r in self.res["cubes"] if r["slot"] == self.cube), self.res["cubes"][0]) if self.res else None

    def draw(self):
        if self.p["chamber"]["size"] % 10:
            return                                    # an edge being typed; the message is already shown
        only = self.cube if self.scope.group.checkedId() == 1 else None
        cam = self.plot.camera_position
        scene.draw(self.plot, self.p, self.res, self.cyc.value(), self.clock.value(), list(scene.LAYERS)[self.layer.group.checkedId()],
                   self.cut.isChecked(), only, self.skin)
        self.plot.camera_position = cam
        self.plot.render()
        self.read()
        self.chart()

    def read(self):
        r, ch = self.picked(), self.p["chamber"]
        if r is None:
            n = sum(s is not None for s in self.p["slots"])
            self.band.set([("Cubes in the chamber", str(n), "", False), ("Cube edge", f"{ch['size']:.0f}", "mm", False), ("Procedure", ch["procedure"], "", False),
                           ("Cycles", str(ch["cycles"]), "", False), ("Core minimum", f"{ch['core_low']:.0f}", "°C", False), ("Core maximum", f"{ch['core_high']:.0f}", "°C", False)])
            self.cyc_txt.setText("Not tested yet")
            self.clock_txt.setText("")
            return
        j, f, c = self.cyc.value(), self.clock.value(), self.res["cycles"][r["k"]]
        n = int(r["at"][j])
        E = r["E"][n]
        self.band.set([("Cycle", str(n), f"of {ch['cycles']}", False), (f"Modulus, cube {r['slot'] + 1}", f"{100 * E:.0f}", "%", E < .6),
                       ("Mass loss", f"{r['mass'][j]:.1f}", "%", False), ("Strength left", f"{100 * r['strength'][n]:.0f}", "%", False),
                       ("Chamber", f"{c['plant'][f]:.1f}", "°C", False), ("Cube centre", f"{c['core'][f]:.1f}", "°C", False)])
        self.cyc_txt.setText(f"Cycle {n} of {ch['cycles']}")
        self.clock_txt.setText(f"{c['time'][f]:.0f} of {c['total']:.0f} min, " + ("freezing" if c["time"][f] < c["freeze"] else "thawing"))
        for i, q in enumerate(self.res["cubes"]):
            cells = (f"{q['slot'] + 1}  {q['mix']['name']}", f"{100 * q['E'][n]:.0f}", f"{q['mass'][j]:.1f}", f"{100 * q['strength'][n]:.0f}",
                     str(q["fail"]) if q["fail"] else "–", f"{q['DF']:.0f}" if q["DF"] is not None else "–")
            for k, t in enumerate(cells):
                it = W.QTableWidgetItem(t)
                it.setTextAlignment((Qt.AlignLeft if not k else Qt.AlignRight) | Qt.AlignVCenter)
                if k == 1 and q["E"][n] < .6:
                    it.setForeground(QtGui.QColor(T.ACCENT_PRESS))
                self.tab.setItem(i, k, it)
        self.tab.selectRow([q["slot"] for q in self.res["cubes"]].index(r["slot"]))

    def chart(self):
        self.fig.clear()
        r = self.picked()
        if r is None:
            self.fig.text(.5, .5, "Testing" if self.worker else "The curves appear here when you run the test", ha="center", va="center", color=T.MUTED, fontsize=11)
            self.canvas.draw_idle()
            return
        key, j, f = CURVES[self.curve.currentText()], self.cyc.value(), self.clock.value()
        ax = np.atleast_1d(self.fig.subplots(1, 2 if self.bp[3] else 1, width_ratios=(3, 2) if self.bp[3] else None))
        a, n = ax[0], int(r["at"][j])
        if key == "E":
            lo, mid, hi = self.res["bands"][r["k"]]
            x = np.arange(len(mid))
            a.fill_between(x, 100 * lo, 100 * hi, color=T.MIXES[r["k"]], alpha=.10, lw=0, label="Laboratory range")
            a.axhline(60, color=T.ACCENT, lw=1.2, label="End of test, 60 %")
        for q in self.res["cubes"]:
            on = q is r
            x, y = (q["at"], q["mass"]) if key == "mass" else (np.arange(len(q["E"])), 100 * q[key])
            a.plot(x, y, color=T.MIXES[q["k"]], lw=2.4 if on else 1, alpha=1 if on else .55, zorder=4 if on else 3)
            if on:
                a.plot(n, y[j if key == "mass" else n], "s", color=T.ACCENT, mec=T.INK, mew=1.2, ms=8, zorder=5, clip_on=False)
        for k in self.res["cycles"]:
            a.plot([], [], color=T.MIXES[k], lw=2.4, label=self.res["project"]["mixes"][k]["name"])
        if key != "mass":
            a.set_ylim(0, 105)
        else:
            a.set_ylim(0, 1.08 * max(1, *(q["mass"].max() for q in self.res["cubes"])))
        a.set_xlim(0, len(r["E"]) - 1)
        a.set_xlabel("Cycles")
        a.set_ylabel("%")
        a.set_title(" ", fontsize=16)                              # room for the list that picks the curve
        a.legend(frameon=False, fontsize=9, loc="lower right", bbox_to_anchor=(1, 1), borderaxespad=0, labelspacing=.25, columnspacing=1.2, handlelength=1.4,
                 ncols=(len(a.get_legend_handles_labels()[0]) + 1) // 2)
        if len(ax) > 1:
            b, c = ax[1], self.res["cycles"][r["k"]]
            b.axhline(0, color=T.RULE, lw=1)
            b.plot(c["time"], c["plant"], color=T.MUTED, lw=1.4, label="Chamber")
            b.plot(c["time"], c["core"], color=T.INK, lw=2.2, label="Cube centre")
            b.plot(c["time"][f], c["core"][f], "s", color=T.ACCENT, mec=T.INK, mew=1.2, ms=8, zorder=5, clip_on=False)
            b.set_xlim(0, c["total"])
            b.set_xlabel("Minutes")
            b.set_ylabel("°C")
            b.set_title("One cycle", loc="left", fontsize=10.5, color=T.INK)
            b.legend(frameon=False, fontsize=9, loc="lower right", bbox_to_anchor=(1, 1), borderaxespad=0, labelspacing=.25, handlelength=1.4)
        for q in ax:
            q.grid(axis="y", color=T.RULE, lw=.8)
            q.set_axisbelow(True)
            q.spines[["top", "right", "left"]].set_visible(False)
            q.spines["bottom"].set_color(T.INK)
            q.tick_params(length=0, colors=T.MUTED)
        self.canvas.draw_idle()

    def scrub(self, e):
        """Click or drag on a curve to go to that cycle or minute."""
        if self.res and e.inaxes and (e.name == "button_press_event" or e.button == 1):
            r = self.picked()
            first = self.fig.axes.index(e.inaxes) == 0
            x = r["at"] if first else self.res["cycles"][r["k"]]["time"]
            (self.cyc if first else self.clock).setValue(int(np.argmin(np.abs(x - e.xdata))))

    # ---- files ---------------------------------------------------------
    def guard(self, f):
        try:
            f()
        except Exception as e:
            W.QMessageBox.warning(self, APP, f"The file could not be written.\n{e}")

    def ask(self, title, name, flt):
        return W.QFileDialog.getSaveFileName(self, title, name, flt)[0]

    def stem(self):
        return Path(self.path).stem if self.path else "freeze_thaw"

    def open(self):
        f, _ = W.QFileDialog.getOpenFileName(self, "Open project", "", f"{APP} project (*.json)")
        if f and not self.worker:
            try:
                p = M.load(Path(f).read_text(encoding="utf-8"))
            except (OSError, ValueError) as e:
                W.QMessageBox.warning(self, APP, f"This project could not be opened.\n{e}")
                return
            self.p, self.path, self.mix = p, f, 0
            self.fill()
            self.edited()

    def save(self):
        if not self.path:
            return self.save_as()
        self.guard(lambda: Path(self.path).write_text(json.dumps(self.p, indent=1), encoding="utf-8"))

    def save_as(self):
        f = self.ask("Save project", self.stem() + ".json", f"{APP} project (*.json)")
        if f:
            self.path = f
            self.project_name.setText(Path(f).stem)
            self.save()

    def save_results(self):
        """Everything about the finished test in a new folder; an earlier one is never overwritten."""
        if not self.res:
            return
        f = W.QFileDialog.getExistingDirectory(self, "Choose where to put the results folder")
        if f:
            self.player.stop()
            self.name_buttons()
            self.guard(lambda: self.write_results(Path(f)))

    def save_chart(self, f):
        self.fig.axes[0].set_title(self.curve.currentText(), loc="left", fontsize=10.5)       # the list that names it is not in the file
        self.fig.savefig(f, dpi=600)

    def write_results(self, where):
        n, base = 1, self.stem() + "_results"
        while (out := where / (base if n == 1 else f"{base}_{n}")).exists():
            n += 1
        M.save(out, self.res)
        curve, layer, j = self.curve.currentIndex(), self.layer.group.checkedId(), self.cyc.value()
        self.cyc.setValue(self.cyc.maximum())
        for i, key in enumerate(CURVES.values()):
            self.curve.setCurrentIndex(i)
            for ext in ("png", "pdf"):
                self.save_chart(out / f"chart_{key}.{ext}")
        for i, name in enumerate(scene.LAYERS):
            self.layer.group.button(i).setChecked(True)
            self.draw()
            self.plot.screenshot(str(out / f"view_{name.lower()}.png"), scale=2)
        self.layer.group.button(layer).setChecked(True)
        self.curve.setCurrentIndex(curve)
        self.cyc.setValue(j)
        self.draw()
        self.say(f"Results saved in {out}")

    def ex_png(self):
        f = self.ask("Export picture", self.stem() + ".png", "PNG (*.png)")
        if f:
            self.guard(lambda: self.plot.screenshot(f, scale=3))

    def ex_chart(self):
        f = self.ask("Export chart", self.stem() + "_chart.png", "PNG (*.png);;PDF (*.pdf);;SVG (*.svg)")
        if f:
            self.guard(lambda: self.save_chart(f))

    def about(self):
        W.QMessageBox(W.QMessageBox.NoIcon, "Method",
            "Each cycle is solved as heat flow with ice forming in the pores. The freezing rate gives the pore pressure (Powers 1949). "
            "Concrete is damaged in a cycle only where that pressure exceeds its tensile strength.\n\n"
            "The damage law is fitted to one published test series with four air contents. Against control mixes from 11 other studies the "
            "typical error is about 14 points of modulus loss, and some mixes are missed completely. The shaded laboratory range on the chart is "
            "one standard deviation of the damage rate between those laboratories. Use the app to compare mixes and test "
            "conditions, not to predict the result of one laboratory.\n\n"
            "C666 is written for prisms; cubes are an adaptation. Mass loss is only indicative. Procedure B has been checked for direction, not for size. Salt, aggregate frost "
            "damage and supplementary cementitious materials are not modelled. See README and validation/.", W.QMessageBox.Ok, self).exec()

    def closeEvent(self, e):
        self.player.stop()
        if self.worker:
            self.worker.wait()
        self.plot.close()
        e.accept()


def main():
    QtCore.QLocale.setDefault(QtCore.QLocale.c())
    app = W.QApplication(sys.argv)
    T.install(app)
    w = Window()
    w.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
