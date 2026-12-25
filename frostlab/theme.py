"""Look of the application: design tokens, style sheet, fonts and the few custom controls."""
import sys
from pathlib import Path
from PySide6 import QtCore, QtGui, QtWidgets as W
from PySide6.QtCore import Qt

ASSETS = Path(__file__).parent / "assets"

# Colour. One surface, one ink, one accent. Orange means damage, failure or the main action, and nothing else.
SURFACE, STAGE, INK, MUTED, OFF, RULE, HOVER, PRESS = ("#FFFFFF", "#F7F7F8", "#0A0A0A", "#5C5C61", "#8A8A90", "#D9D9DC",
                                                       "#F0F0F2", "#E2E2E5")
ACCENT, ACCENT_HOVER, ACCENT_PRESS = "#FF4F00", "#FF6A26", "#DB4400"
CONCRETE = "#C9CBCC"
MIXES = (INK, "#0067B1", "#2F7D4F", "#8A8A90")     # one colour per mix
# Type, px.
TEXT, DISPLAY = "Barlow", "Barlow Condensed"
SMALL, BODY, HEAD, FIGURE, TITLE = 13, 15, 18, 34, 44
# Spacing, px.
S1, S2, S3, S4 = 4, 8, 12, 20
RAIL, LABEL = 88, 132          # width of the stage rail; common width of form labels, so all fields share one edge
# Window width -> (settings width, readouts shown, second chart)
BREAKPOINTS = ((1740, 440, 6, True), (1320, 404, 6, True), (0, 380, 4, False))
FAST = 170        # ms

QSS = f"""
* {{ font-family: "{TEXT}"; font-size: {BODY}px; color: {INK}; }}
QMainWindow, QScrollArea, QStackedWidget, QWidget#page, QWidget#surface, QDialog, QMessageBox {{ background: {SURFACE}; border: none; }}
QWidget#panel {{ background: {SURFACE}; border-right: 1px solid {INK}; }}
QWidget#rail {{ background: {SURFACE}; border-right: 1px solid {RULE}; }}
QWidget#mast {{ background: {SURFACE}; border-bottom: 1px solid {INK}; }}
QWidget#foot {{ background: {SURFACE}; border-top: 1px solid {INK}; }}
QWidget#band, QWidget#tools {{ background: {SURFACE}; border-bottom: 1px solid {RULE}; }}
QWidget#band {{ border-bottom: 1px solid {INK}; }}
QToolTip {{ background: {INK}; color: {SURFACE}; border: none; padding: 6px 8px; font-size: {SMALL}px; }}

QLabel#brand {{ font-weight: 600; font-size: {HEAD}px; }}
QLabel#project {{ color: {MUTED}; }}
QLabel#title {{ font-family: "{DISPLAY}"; font-weight: 600; font-size: {TITLE}px; }}
QLabel#h2 {{ font-weight: 600; font-size: {HEAD}px; }}
QLabel#note {{ color: {MUTED}; font-size: {SMALL}px; }}
QLabel#value {{ font-family: "{DISPLAY}"; font-weight: 600; font-size: 22px; }}
QLabel#warn {{ background: {HOVER}; border-left: 4px solid {INK}; padding: 10px 12px; font-size: {SMALL}px; }}
QLabel#error {{ background: {INK}; color: {SURFACE}; border-left: 4px solid {ACCENT}; padding: 10px 12px; }}
QLabel#empty {{ color: {MUTED}; border: 1px solid {RULE}; padding: 20px; }}

QDoubleSpinBox, QSpinBox, QComboBox, QLineEdit {{ background: {SURFACE}; border: 1px solid {OFF}; border-radius: 0; min-height: 30px;
    padding: 0 8px; selection-background-color: {INK}; selection-color: {SURFACE}; }}
QDoubleSpinBox:hover, QSpinBox:hover, QComboBox:hover {{ border-color: {INK}; background: {STAGE}; }}
QDoubleSpinBox:focus, QSpinBox:focus, QComboBox:focus, QComboBox:on, QLineEdit:focus {{ border: 2px solid {INK}; padding: 0 7px; }}
QDoubleSpinBox:disabled, QSpinBox:disabled, QComboBox:disabled {{ color: {OFF}; border-color: {RULE}; background: {STAGE}; }}
QAbstractSpinBox::up-button, QAbstractSpinBox::down-button {{ width: 22px; border: none; background: transparent; }}
QAbstractSpinBox::up-button:hover, QAbstractSpinBox::down-button:hover {{ background: {HOVER}; }}
QAbstractSpinBox::up-button:pressed, QAbstractSpinBox::down-button:pressed {{ background: {PRESS}; }}
QAbstractSpinBox::up-arrow {{ image: url("@up.svg"); width: 10px; height: 10px; }}
QAbstractSpinBox::down-arrow {{ image: url("@down.svg"); width: 10px; height: 10px; }}
QAbstractSpinBox::up-arrow:disabled, QAbstractSpinBox::up-arrow:off {{ image: url("@up_off.svg"); }}
QAbstractSpinBox::down-arrow:disabled, QAbstractSpinBox::down-arrow:off {{ image: url("@down_off.svg"); }}
QComboBox::drop-down {{ border: none; width: 26px; }}
QComboBox::down-arrow {{ image: url("@down.svg"); width: 12px; height: 12px; }}
QComboBox QAbstractItemView {{ background: {SURFACE}; border: 1px solid {INK}; outline: none; padding: 0; }}
QComboBox QAbstractItemView::item {{ min-height: 32px; padding: 0 8px; }}
QComboBox QAbstractItemView::item:hover {{ background: {HOVER}; color: {INK}; }}
QComboBox QAbstractItemView::item:selected {{ background: {INK}; color: {SURFACE}; }}

QPushButton {{ background: {SURFACE}; border: 1px solid {INK}; border-radius: 0; min-height: 30px; padding: 0 14px; font-weight: 500; }}
QPushButton:hover {{ background: {HOVER}; }}
QPushButton:pressed {{ background: {PRESS}; }}
QPushButton:focus {{ border: 2px solid {INK}; padding: 0 13px; }}
QPushButton:disabled {{ color: {OFF}; border-color: {RULE}; }}
QPushButton#plain {{ border: 1px solid transparent; padding: 0 10px; }}
QPushButton#plain:focus {{ border: 2px solid {INK}; padding: 0 9px; }}
QPushButton#seg {{ border: 1px solid {OFF}; margin-left: -1px; padding: 0 12px; }}
QPushButton#seg:focus {{ border: 2px solid {INK}; padding: 0 11px; }}
QPushButton#seg:checked {{ background: {INK}; color: {SURFACE}; border-color: {INK}; }}
QPushButton#slot {{ min-height: 58px; padding: 0 2px; font-size: {SMALL}px; border: 1px solid {OFF}; }}
QPushButton#slot:hover {{ border-color: {INK}; background: {HOVER}; }}
QPushButton#slot:focus {{ border: 2px solid {INK}; }}
QPushButton#list {{ text-align: left; border: none; border-bottom: 1px solid {RULE}; min-height: 40px; padding: 0 4px; }}
QPushButton#list:hover {{ border-bottom: 1px solid {INK}; }}
QPushButton#list:focus {{ border: 2px solid {INK}; padding: 0 2px; }}
QPushButton#list:disabled {{ color: {OFF}; background: {SURFACE}; border-bottom: 1px solid {RULE}; }}
QPushButton#run {{ background: {ACCENT}; border: 2px solid {ACCENT}; min-height: 46px; font-size: {HEAD}px; font-weight: 600; }}
QPushButton#run:hover {{ background: {ACCENT_HOVER}; border-color: {ACCENT_HOVER}; }}
QPushButton#run:pressed {{ background: {ACCENT_PRESS}; border-color: {ACCENT_PRESS}; }}
QPushButton#run:focus {{ border: 2px solid {INK}; padding: 0 14px; }}
QPushButton#run:disabled {{ background: {PRESS}; border-color: {PRESS}; color: {MUTED}; }}
QPushButton#run[busy="true"] {{ background: {INK}; border-color: {INK}; color: {SURFACE}; }}
QPushButton#run[busy="true"]:hover {{ background: #2B2B2E; }}
QPushButton#run[busy="true"]:focus {{ border: 2px solid {ACCENT}; }}

QCheckBox {{ spacing: 8px; min-height: 28px; border: 2px solid transparent; }}
QCheckBox:focus {{ border: 2px solid {INK}; }}
QCheckBox::indicator {{ width: 16px; height: 16px; border: 1px solid {INK}; background: {SURFACE}; }}
QCheckBox::indicator:hover {{ background: {PRESS}; }}
QCheckBox::indicator:checked {{ background: {INK}; image: url("@check.svg"); }}

QProgressBar {{ border: none; background: {RULE}; max-height: 4px; min-height: 4px; }}
QProgressBar::chunk {{ background: {ACCENT}; }}
QSlider {{ min-height: 26px; }}
QSlider::groove:horizontal {{ height: 2px; background: {RULE}; }}
QSlider::sub-page:horizontal {{ background: {INK}; }}
QSlider::handle:horizontal {{ background: {ACCENT}; width: 10px; margin: -9px 0; border: 2px solid {ACCENT}; }}
QSlider::handle:horizontal:hover {{ background: {ACCENT_HOVER}; }}
QSlider::handle:horizontal:focus {{ border: 2px solid {INK}; }}
QSlider::handle:horizontal:disabled {{ background: {RULE}; border-color: {RULE}; }}

QTableWidget {{ background: {SURFACE}; border: 1px solid {INK}; gridline-color: {RULE}; font-size: {SMALL}px;
    selection-background-color: {HOVER}; selection-color: {INK}; }}
QTableWidget::item:focus {{ border: 2px solid {INK}; }}
QTableWidget QLineEdit {{ min-height: 0; padding: 0 2px; }}
QHeaderView::section {{ background: {SURFACE}; border: none; border-bottom: 1px solid {INK}; padding: 6px 4px; font-size: {SMALL}px; font-weight: 600; }}
QScrollBar:vertical {{ background: {SURFACE}; width: 7px; margin: 0; }}
QScrollBar:horizontal {{ background: {SURFACE}; height: 10px; margin: 0; }}
QScrollBar::handle {{ background: {RULE}; min-height: 40px; min-width: 40px; }}
QScrollBar::handle:hover {{ background: {OFF}; }}
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{ background: none; width: 0; height: 0; }}
QDialogButtonBox {{ dialogbuttonbox-buttons-have-icons: 0; }}
QSplitter::handle:vertical {{ background: {INK}; height: 1px; }}
""".replace("@", ASSETS.as_posix() + "/")


def install(app):
    """Load the bundled fonts for Qt and matplotlib and apply the theme."""
    from matplotlib import font_manager, rcParams
    for f in sorted(ASSETS.glob("*.ttf")):
        QtGui.QFontDatabase.addApplicationFont(str(f))
        font_manager.fontManager.addfont(str(f))
    rcParams.update({"font.family": [TEXT, "DejaVu Sans"], "figure.dpi": 100, "font.size": 10, "axes.labelsize": 10,
                     "xtick.labelsize": 9.5, "ytick.labelsize": 9.5, "pdf.fonttype": 42})
    app.setStyle("Fusion")
    pal = app.palette()
    R = QtGui.QPalette
    for role, c in ((R.Window, SURFACE), (R.Base, SURFACE), (R.Button, SURFACE), (R.Text, INK), (R.WindowText, INK),
                    (R.ButtonText, INK), (R.Highlight, INK), (R.HighlightedText, SURFACE), (R.PlaceholderText, MUTED)):
        pal.setColor(role, QtGui.QColor(c))
    app.setPalette(pal)
    app.setStyleSheet(QSS)


def duration():
    """Animation time in ms; 0 when Windows is set to show no animations."""
    if sys.platform == "win32":
        import ctypes
        on = ctypes.c_int(1)
        ctypes.windll.user32.SystemParametersInfoW(0x1042, 0, ctypes.byref(on), 0)   # SPI_GETCLIENTAREAANIMATION
        if not on.value:
            return 0
    return FAST


def animate(target, prop, start, end, done=None):
    """Ease a Qt property from start to end; the animation lives on its target."""
    old = getattr(target, "_anim", None)
    if old:
        old.stop()
    a = QtCore.QPropertyAnimation(target, prop, target, duration=duration(), startValue=start, endValue=end,
                                  easingCurve=QtCore.QEasingCurve.OutCubic)
    if done:
        a.finished.connect(done)
    target._anim = a
    a.start()


class StageButton(W.QAbstractButton):
    """Numbered stage in the rail. The numbers are the working order."""

    def __init__(self, n, text):
        super().__init__(checkable=True)
        self.n = n
        self.setText(text)
        self.setAccessibleName(f"Stage {n}: {text}")
        self.setFixedSize(RAIL - 1, 92)
        self.setCursor(Qt.PointingHandCursor)
        self.setAttribute(Qt.WA_Hover)

    def paintEvent(self, e):
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.TextAntialiasing)
        on, r = self.isChecked(), self.rect()
        if self.isDown() or (self.underMouse() and not on):
            p.fillRect(r, QtGui.QColor(PRESS if self.isDown() else HOVER))
        p.setPen(QtGui.QColor(INK if on else MUTED))
        f = QtGui.QFont(DISPLAY)
        f.setWeight(QtGui.QFont.DemiBold)
        f.setPixelSize(38)
        p.setFont(f)
        p.drawText(r.adjusted(14, 8, 0, -34), Qt.AlignLeft | Qt.AlignVCenter, str(self.n))
        f = QtGui.QFont(TEXT)
        f.setPixelSize(SMALL)
        f.setWeight(QtGui.QFont.DemiBold if on else QtGui.QFont.Normal)
        p.setFont(f)
        p.drawText(r.adjusted(15, 54, 0, -8), Qt.AlignLeft | Qt.AlignVCenter, self.text())
        if self.hasFocus():
            p.setPen(QtGui.QPen(QtGui.QColor(INK), 2))
            p.drawRect(r.adjusted(5, 2, -3, -2))


class Section(W.QWidget):
    """Ruled section of a page. `folded` ones open from their heading."""

    def __init__(self, title=None, note=None, folded=False):
        super().__init__()
        v = W.QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, S4)
        v.setSpacing(S1)
        self.fold = None
        if title:
            line = W.QFrame()
            line.setFixedHeight(1)
            line.setStyleSheet(f"background: {INK};")
            v.addWidget(line)
            row = W.QHBoxLayout()
            row.setContentsMargins(0, S2, 0, 0)
            if folded:
                self.fold = W.QPushButton(title, objectName="list", checkable=True)
                self.fold.setStyleSheet(f"QPushButton {{ font-size: {HEAD}px; font-weight: 600; border-bottom: none; min-height: 30px; padding: 0; }}")
                self.fold.setIcon(QtGui.QIcon(str(ASSETS / "right.svg")))
                self.fold.toggled.connect(self.open)
                row.addWidget(self.fold)
            else:
                h = W.QLabel(title, objectName="h2")
                row.addWidget(h, 1)
            v.addLayout(row)
        if note:
            n = W.QLabel(note, objectName="note", wordWrap=True)
            v.addWidget(n)
        self.body = W.QWidget()
        v.addWidget(self.body)
        self.form = W.QFormLayout(self.body)
        self.form.setContentsMargins(0, S2, 0, 0)
        self.form.setVerticalSpacing(S2)
        self.form.setHorizontalSpacing(S3)
        self.form.setFieldGrowthPolicy(W.QFormLayout.AllNonFixedFieldsGrow)
        self.form.setLabelAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        if folded:
            self.body.setVisible(False)

    def open(self, on):
        if self.fold:
            self.fold.setIcon(QtGui.QIcon(str(ASSETS / ("down.svg" if on else "right.svg"))))
        b = self.body
        full = b.sizeHint().height()
        if not self.isVisible() or not duration():
            b.setMaximumHeight(16777215)
            b.setVisible(on)
            return
        b.setVisible(True)
        if on:
            animate(b, b"maximumHeight", 0, full, lambda: b.setMaximumHeight(16777215))
        else:
            animate(b, b"maximumHeight", b.height(), 0, lambda: (b.setVisible(False), b.setMaximumHeight(16777215)))


class Readouts(W.QWidget):
    """Row of large figures above the specimen: the design before a run, the live state during and after it."""

    def __init__(self, n=6):
        super().__init__(objectName="band")
        self.setAttribute(Qt.WA_StyledBackground)
        self.setFixedHeight(86)
        self.items, self.shown = [("", "", "", False)] * n, n
        self.setAccessibleName("Readouts")

    def set(self, items):
        self.items = items
        self.setAccessibleDescription("; ".join(f"{a} {b} {c}" for a, b, c, _ in items))
        self.update()

    def paintEvent(self, e):
        super().paintEvent(e)
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.TextAntialiasing)
        n = min(self.shown, len(self.items))
        w = self.width() / max(n, 1)
        big, unit, small = QtGui.QFont(DISPLAY), QtGui.QFont(TEXT), QtGui.QFont(TEXT)
        big.setPixelSize(FIGURE)
        big.setWeight(QtGui.QFont.DemiBold)
        big.setFeature(QtGui.QFont.Tag("tnum"), 1)
        unit.setPixelSize(BODY)
        small.setPixelSize(SMALL)
        for i, (name, val, un, hot) in enumerate(self.items[:n]):
            x = int(i * w)
            if i:
                p.fillRect(x, 0, 1, self.height() - 1, QtGui.QColor(RULE))
            p.setFont(small)
            p.setPen(QtGui.QColor(MUTED))
            p.drawText(x + 16, 26, name)
            p.setFont(big)
            p.setPen(QtGui.QColor(ACCENT if hot else INK))
            p.drawText(x + 15, 66, val)
            adv = QtGui.QFontMetrics(big).horizontalAdvance(val)
            p.setFont(unit)
            p.setPen(QtGui.QColor(INK))
            p.drawText(x + 21 + adv, 66, un)
