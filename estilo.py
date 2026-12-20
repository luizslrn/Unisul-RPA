from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
)

CORES = {
    "nfe": "#007661",
    "until": "#0b7692",
    "exists": "#6d44bc",
    "set": "#047964",
    "if": "#a44b12",
    "each": "#7050c1",
    "window": "#285bbc",
    "app": "#126ca0",
    "click": "#3263db",
    "ocr": "#7643ce",
    "fill": "#017b6d",
    "select": "#255ebd",
    "key": "#b45b12",
    "wait": "#566580",
}
PATHS = {
    "nfe": "M4 3h11l5 5v5 M14 3v6h6 M4 3v18h7 M8 12h5 M8 16h2 M13 18l3 3 6-7",
    "until": "M3 8V4h5 M16 4h5v4 M21 16v4h-5 M8 20H3v-4 M7 12a5 5 0 1 0 10 0 5 5 0 1 0-10 0 M12 9v3l2 1",
    "exists": "M3 8V4h5 M16 4h5v4 M21 16v4h-5 M8 20H3v-4 M7 12l3 3 7-7",
    "set": "M8 3Q5 3 5 6v3q0 3-3 3 3 0 3 3v3q0 3 3 3 M16 3q3 0 3 3v3q0 3 3 3-3 0-3 3v3q0 3-3 3 M9 9l6 6 M15 9l-6 6",
    "if": "M12 2l5 5-5 5-5-5z M7 7H4v11 M17 7h3v11 M1 16l3 3 3-3 M17 16l3 3 3-3",
    "each": "M3 10V8a3 3 0 0 1 3-3h13 M16 2l3 3-3 3 M21 14v2a3 3 0 0 1-3 3H5 M8 16l-3 3 3 3",
    "window": "M3 4h18v16H3z M3 9h18 M6 6.5h.2 M9 6.5h.2 M14 16l4-4 M14 12h4v4",
    "move": "M3 6h8 M3 12h16 M3 18h8 M15 8l4 4-4 4",
    "app": "M3 4h18v16H3z M3 9h18 M6 6.5h.2 M9 6.5h.2 M10 12l5 2.5-5 2.5z",
    "logo": "M5 6H16a3 3 0 0 1 0 6H8a3 3 0 0 0 0 6H19 M16 15l3 3-3 3 M3 6a2 2 0 1 0 4 0 2 2 0 1 0-4 0",
    "click": "M4 3l16 8-7 2-2 7z M13 13l6 6",
    "ocr": "M3 8V4h5 M16 4h5v4 M21 16v4h-5 M8 20H3v-4 M8 9V8h8v1 M12 8v8 M10 16h4",
    "fill": "M3 5h18v14H3z M7 9v6 M11 12h6",
    "key": "M2 5h20v14H2z M6 9h.4 M10 9h.4 M14 9h.4 M18 9h.4 M6 12h.4 M10 12h.4 M14 12h.4 M18 12h.4 M8 15h8",
    "select": "M4 7V4h3 M11 4h2 M17 4h3v3 M4 11v2 M4 17v3h3 M11 20h2 M17 20h3v-3 M20 11v2 M8 12l3 3 5-6",
    "wait": "M3 12a9 9 0 1 0 18 0 9 9 0 1 0-18 0 M12 7v5l3 2",
    "table": "M3 4h18v16H3z M3 10h18 M3 15h18 M10 10v10",
    "save": "M4 3h13l4 4v14H3V3z M8 3v6h8V3 M8 20v-7h8v7",
    "open": "M3 18V5h6l2 2h9v3 M3 19l3-8h16l-3 8z",
    "plus": "M5 12h14 M12 5v14",
    "run": "M6 4l13 8-13 8z",
    "up": "M5 15l7-7 7 7",
    "down": "M5 9l7 7 7-7",
    "remove": "M4 6h16 M9 6V3h6v3 M6 6l1 15h10l1-15 M10 10v7 M14 10v7",
    "target": "M4 12a8 8 0 1 0 16 0 8 8 0 1 0-16 0 M12 2v5 M12 17v5 M2 12h5 M17 12h5",
    "demo": "M9 3h6 M10 3v6L4 19q-1 2 2 2h12q3 0 2-2L14 9V3 M8 14h8",
    "close": "M6 6l12 12M6 18L18 6",
    "log": "M4 5h16 M4 12h16 M4 19h10",
}


def icone(nome, cor=None, n=20):
    cor = cor or CORES.get(nome, "#47566f")
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path d="{PATHS[nome]}" fill="none" stroke="{cor}" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"/></svg>'
    pix = QPixmap(n, n)
    pix.fill(Qt.transparent)
    painter = QPainter(pix)
    QSvgRenderer(svg.encode()).render(painter)
    painter.end()
    return QIcon(pix)


def box(h=False, pad=0, gap=8, estilo=""):
    w = QFrame()
    w.setObjectName(estilo)
    l = (QHBoxLayout if h else QVBoxLayout)(w)
    l.setContentsMargins(*(pad if isinstance(pad, tuple) else [pad] * 4))
    l.setSpacing(gap)
    return w, l


def label(s, estilo="", wrap=False):
    w = QLabel(s)
    w.setTextFormat(Qt.PlainText)
    w.setObjectName(estilo)
    w.setWordWrap(wrap)
    return w


def botao(s, nome, acao, estilo="", dica=""):
    b = QPushButton(s)
    b.setObjectName(estilo)
    if nome:
        b.setIcon(icone(nome, "white" if estilo == "primary" else None))
        b.setIconSize(QSize(18, 18))
    b.setCursor(Qt.PointingHandCursor)
    b.clicked.connect(lambda checked=False: acao())
    if dica:
        b.setToolTip(dica)
        b.setAccessibleName(dica)
    return b


CSS = """
* { font-family: 'Inter', 'Segoe UI', 'Noto Sans', sans-serif; font-size: 13px; color:#1c293e; }
QMainWindow, QDialog, QWidget#white, QFrame#white {background:#ffffff}
QFrame#top {background:white; border-bottom:1px solid #dfe4ec}
QFrame#foot {background:white; border-top:1px solid #dfe4ec}
QFrame#side {background:white; border-right:1px solid #dfe4ec}
QFrame#right {background:white; border-left:1px solid #dfe4ec}
QFrame#central {background:#f5f7fb}
QLabel {background:transparent}
QLabel#brand {font-size:23px;font-weight:800;letter-spacing:-1px}
QLabel#heading {font-size:19px;font-weight:700}
QLabel#title {font-size:14px;font-weight:650}
QLabel#sub {color:#64718a;font-size:12px}
QLabel#hint {color:#55647e;font-size:13px}
QLabel#section {color:#667590;letter-spacing:1.3px;font-size:11px;font-weight:700}
QLabel#pill {color:#2456bf;background:#eaf1ff;border-radius:6px;font-weight:600;font-size:11px;padding:4px 8px}
QLabel#green {color:#007565;font-weight:600}
QFrame#info {background:#f2f6ff;border:1px solid #dae5ff;border-radius:10px}
QPushButton {background:white;border:1px solid #d5ddea;padding:8px 11px;border-radius:7px;font-weight:600}
QPushButton:hover {background:#f1f5ff;border-color:#acc3f7}
QPushButton:disabled {color:#98a2b5}
QPushButton#primary {background:#295cda;color:white;border:1px solid #295cda;padding:9px 17px}
QPushButton#primary:hover {background:#194dc8}
QPushButton#flat, QPushButton#item {border:none;background:transparent;padding:8px}
QPushButton#item {text-align:left;padding:5px 5px;font-weight:500;font-size:13px}
QPushButton#flat:hover, QPushButton#item:hover {background:#eef3fc}
QPushButton#accent {color:#2759d4;background:#f0f5ff;border:1px solid #c7d9ff}
QPushButton#accent:hover {background:#e4eeff}
QLineEdit,QComboBox,QSpinBox,QDoubleSpinBox,QPlainTextEdit {background:white;border:1px solid #ccd6e6;border-radius:6px;padding:8px;selection-background-color:#295cda}
QLineEdit#name {font-size:20px;font-weight:700;border:1px solid transparent;background:transparent;padding:3px}
QLineEdit#name:hover, QLineEdit:focus,QLineEdit#name:focus {border-color:#95b3f7;background:white}
QCheckBox {spacing:8px}
QScrollArea {border:0;background:transparent}
QScrollBar:vertical {width:8px;background:transparent}
QScrollBar::handle:vertical {background:#ced7e7;border-radius:4px;min-height:25px}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {height:0}
QTableWidget {background:white;gridline-color:#e4eaf5;border:1px solid #dce3ef}
QHeaderView::section {background:#edf3ff;border:0;text-align:left;padding:6px;font-weight:bold}
QToolTip {color:#fff;background:#172641;padding:5px}
"""
