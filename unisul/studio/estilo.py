"""Identidade visual do Unisul RPA."""

from unisul.caminhos import ICONES

from PySide6.QtCore import QSize, Qt, QRectF
from PySide6.QtGui import QIcon, QPalette, QPainter, QPixmap, QColor
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QCheckBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QMenu,
)

LOGO = ICONES / "unisul.svg"
PATHS = {
    "compactar": "M4 4h16v5H4z M4 15h16v5H4z",
    "etapa": "M4 4h16v16H4z M8 9h8M8 14h5",
    "tempo": "M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0 M12 6v6l5 3",
    "decisao": "M12 2v5L4 15v6m-3-3 3 3 3-3M12 7l8 8v6m-3-3 3 3 3-3",
    "laco": "M3 12V6h17l-4-4m0 8 4-4M21 12v6H4l4 4m0-8-4 4",
    "valor": "M9 3C4 3 9 12 3 12c6 0 1 9 6 9 M15 3c5 0 0 9 6 9-6 0-1 9-6 9",
    "cursor": "M4 2l16 10-7 1 5 8-4 1-5-8-5 5z",
    "campo": "M2 5h20v14H2z M7 9v6m4-3h6",
    "teclado": "M2 5h20v14H2z M6 10h.1m4 0h.1m4 0h.1m4 0h.1 M8 15h8",
    "close": "M6 6l12 12M6 18L18 6",
    "run": "M6 4l13 8-13 8z",
    "search": "M17 10.5a6.5 6.5 0 1 1-13 0 6.5 6.5 0 1 1 13 0M15.5 15.5L21 21",
    "more": "M5 12h.05 M12 12h.05 M19 12h.05",
    "down": "M6 9l6 6 6-6",
}


def icone(nome, cor="#55565A", n=20):
    if nome == "robot":
        return QIcon(str(ICONES / "robot.svg"))
    if nome == "logo":
        return QIcon(str(LOGO))
    fill = cor if nome == "run" else "none"
    espessura = 3.5 if nome == "more" else 1.8
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path d="{PATHS[nome]}" fill="{fill}" stroke="{cor}" stroke-width="{espessura}" stroke-linecap="round" stroke-linejoin="round"/></svg>'
    pix = QPixmap(2 * n, 2 * n)
    pix.fill(Qt.transparent)
    painter = QPainter(pix)
    QSvgRenderer(svg.encode()).render(painter)
    painter.end()
    pix.setDevicePixelRatio(2)
    return QIcon(pix)


def box(h=False, pad=0, gap=8, estilo=""):
    w = QFrame()
    w.setObjectName(estilo)
    l = (QHBoxLayout if h else QVBoxLayout)(w)
    l.setContentsMargins(*(pad if isinstance(pad, tuple) else [pad] * 4))
    l.setSpacing(gap)
    return w, l


def linha(vertical=False):
    w = QFrame()
    w.setObjectName("rule")
    if vertical:
        w.setFixedSize(1, 22)
    else:
        w.setFixedHeight(1)
    return w


def label(s, estilo="", wrap=False):
    w = QLabel(s)
    w.setTextFormat(Qt.PlainText)
    w.setObjectName(estilo)
    w.setWordWrap(wrap)
    return w


def botao(s, nome, acao, estilo="", dica=""):
    b = QPushButton(s.strip())
    b.setObjectName(estilo)
    if nome in ("close", "run", "more", "down"):
        b.setIcon(icone(nome, "white" if estilo == "primary" else "#515157"))
        b.setIconSize(QSize(17, 17))
        if not s.strip():
            b.setFixedSize(30, 30)
    b.setCursor(Qt.PointingHandCursor)
    if acao:
        b.clicked.connect(lambda checked=False: acao())
    if dica:
        b.setToolTip(dica)
        b.setAccessibleName(dica)
    return b


def menu(titulo, itens, dica=""):
    b = botao(titulo, "more" if not titulo else "down", None, "flat", dica)
    if titulo:
        b.setLayoutDirection(Qt.RightToLeft)
    m = QMenu(b)
    for texto, fn in itens:
        if texto is None:
            m.addSeparator()
        else:
            a = m.addAction(texto)
            a.triggered.connect(lambda checked=False, fn=fn: fn())
    b.clicked.connect(lambda: m.popup(b.mapToGlobal(b.rect().bottomLeft())))
    return b


class Alternador(QCheckBox):
    def __init__(self, texto):
        super().__init__(texto)
        self.setObjectName("toggle")
        self.setCursor(Qt.PointingHandCursor)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        y = (self.height() - 18) / 2
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#D71928" if self.isChecked() else "#929297"))
        p.drawRoundedRect(QRectF(0, y, 32, 18), 9, 9)
        p.setBrush(QColor("white"))
        p.drawEllipse(QRectF(16 if self.isChecked() else 2, y + 2, 14, 14))
        p.setPen(QColor("#242428"))
        p.drawText(
            self.rect().adjusted(41, 0, 0, 0),
            Qt.AlignVCenter | Qt.AlignLeft,
            self.text(),
        )
        if self.hasFocus():
            p.setPen(QColor("#D71928"))
            p.drawLine(41, self.height() - 1, self.width(), self.height() - 1)
        p.end()


CSS = """
* {font-family:"Inter","Segoe UI","Noto Sans",sans-serif;font-size:13px;color:#19191C;}
QMainWindow,QDialog,QWidget#white,QFrame#white {background:#FFFFFF}
QFrame#top {background:white;border-bottom:1px solid #DEDEE1}
QFrame#foot {background:white;border-top:1px solid #E4E4E6}
QFrame#side {background:white;border-right:1px solid #E1E1E4}
QFrame#right {background:white;border-left:1px solid #E1E1E4}
QFrame#diagrama {background:#FCFCFD}
QFrame#sheet {background:white;border:1px solid #DFDFE2;border-radius:9px}
QFrame#rule {background:#E6E6E8;border:0}
QLabel {background:transparent}
QLabel#brand,QLabel#rpa {font-size:22px;font-weight:850;letter-spacing:0.2px;color:#0F0F11}
QLabel#rpa {color:#D41624;font-weight:650}
QLabel#heading {font-size:18px;font-weight:700;letter-spacing:-0.35px}
QLabel#title {font-size:13px;font-weight:600}
QLabel#sub {color:#6A6A70;font-size:12px}
QLabel#hint {color:#626269;font-size:13px}
QLabel#section {color:#737379;letter-spacing:1.1px;font-size:11px;font-weight:650}
QLabel#count {color:#5E5E66;font-size:13px}
QLabel#step {color:#BF1420;font-weight:600;font-size:12px}
QLabel#green {color:#46464A;font-size:12px;font-weight:500}
QFrame#info {background:#F6F6F7;border:none;border-radius:3px}
QPushButton {background:white;border:1px solid #D8D8DC;padding:8px 11px;border-radius:3px;font-weight:550}
QPushButton:hover {background:#F6F6F7;border-color:#BCBCC1}
QPushButton:disabled,QCheckBox:disabled {color:#85858B}
QPushButton#primary {background:#D71928;color:white;border:0;padding:9px 15px;font-weight:650}
QPushButton#primary:disabled {background:#909096;color:white}
QPushButton#parar:enabled {background:#D71928;color:white;border-color:#D71928;font-weight:650}
QPushButton#parar:enabled:hover {background:#B91020}
QPushButton#primary:hover {background:#B91020}
QPushButton#primary:pressed {background:#9C0D18}
QPushButton#flat,QPushButton#item {border:none;background:transparent;padding:7px 11px}
QPushButton#item {text-align:left;padding:6px 9px;font-weight:450}
QPushButton#flat:hover,QPushButton#item:hover {background:#F3F3F4}
QPushButton#item:hover {color:#C31421;background:#FEF1F2}
QPushButton#file {text-align:left;padding:5px 0;background:transparent;border:0;font-weight:650}
QPushButton#file:hover {color:#BF1420}
QPushButton#accent {color:#BB1220;background:white;border:1px solid #ECC2C6}
QPushButton#accent:hover {background:#FFF4F5}
QPushButton:focus {outline:none}
QPushButton#flat:focus,QPushButton#item:focus {text-decoration:underline}
QPushButton:pressed {background:#EEEEF0}
QLineEdit,QComboBox,QSpinBox,QDoubleSpinBox,QPlainTextEdit {background:white;border:1px solid #D5D5D9;border-radius:3px;padding:8px 10px;selection-background-color:#CF1524;selection-color:white}
QSpinBox::up-button, QDoubleSpinBox::up-button {subcontrol-origin:border;subcontrol-position:top right;width:30px;border:none;margin:2px 2px 0 0}
QSpinBox::down-button, QDoubleSpinBox::down-button {subcontrol-origin:border;subcontrol-position:bottom right;width:30px;border:none;margin:0 2px 2px 0}
QSpinBox::up-arrow,QDoubleSpinBox::up-arrow {image:url(UPICON);width:14px;height:14px}
QSpinBox::down-arrow,QDoubleSpinBox::down-arrow {image:url(ARROW);width:14px;height:14px}
QSpinBox::up-button:hover,QSpinBox::down-button:hover,QDoubleSpinBox::up-button:hover,QDoubleSpinBox::down-button:hover {background:#F3F3F5}
QComboBox::drop-down {border:none;width:26px}
QComboBox::down-arrow {image:url(ARROW);width:14px;height:14px}
QComboBox QAbstractItemView {border:1px solid #DDDDE0;background:white;selection-background-color:#FCE9EB;selection-color:#BA1420;outline:none}
QLineEdit#name {font-size:22px;font-weight:700;letter-spacing:-0.5px;border:1px solid transparent;background:transparent;padding:4px 3px}
QLineEdit#search {font-size:13px;background:#FAFAFA;padding:8px 5px}
QLineEdit#name:hover,QLineEdit#search:focus,QLineEdit:focus,QComboBox:focus,QSpinBox:focus,QDoubleSpinBox:focus,QLineEdit#name:focus {border-color:#D71928;background:white}
QCheckBox {spacing:8px}
QCheckBox#toggle {spacing:9px;min-height:26px}
QCheckBox#toggle::indicator {width:32px;height:18px}
QScrollArea {border:0;background:transparent}
QScrollBar:vertical {width:6px;background:transparent}
QScrollBar::handle:vertical {background:#CECED1;border-radius:3px;min-height:25px}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {height:0}
QTableWidget {background:white;gridline-color:#EBEBED;border:1px solid #DEDEE1}
QHeaderView::section {background:#F4F4F5;border:0;text-align:left;padding:7px;font-weight:600}
QToolTip {color:white;background:#212124;padding:6px;border:none}
QMenu {background:white;border:1px solid #DFDFE3;padding:5px}
QMenu::item {padding:7px 24px 7px 12px;border-radius:4px}
QMenu::item:selected {background:#FFF1F2;color:#BF1420}
QMenu::item:disabled {color:#95959B;background:white}
QMenu::separator {height:1px;background:#E6E6EA;margin:5px}
""".replace("ARROW", '"' + str(LOGO.with_name("seta.svg").as_posix()) + '"')

CSS = CSS.replace("UPICON", chr(34) + LOGO.with_name("subir.svg").as_posix() + chr(34))

PATHS.update(
    {
        "right": "M9 6l6 6-6 6",
        "left": "M15 6l-6 6 6 6",
        "undo": "M8 5l-5 5 5 5M3 10h10c5 0 8 3 8 9",
        "redo": "M16 5l5 5-5 5M21 10H11c-5 0-8 3-8 9",
        "panels": "M3 4h18v16H3z M8 4v16M16 4v16",
        "collapse": "M7 3l5 5 5-5 M7 21l5-5 5 5",
        "expand": "M7 8l5-5 5 5 M7 16l5 5 5-5",
        "plus": "M12 5v14M5 12h14",
    }
)
CSS += """
QLabel#brand,QLabel#rpa {font-size:18px}
QFrame#side,QFrame#right {border:0;background:white}
QFrame#trilha,QStackedWidget{background:transparent;border:none}
QFrame#central {background:white}
QSplitter::handle {background:#DADCE1}
QSplitter::handle:hover {background:#E45C64}
QPushButton#tool {border:0;padding:0;background:transparent;border-radius:2px}
QPushButton#tool:hover {background:#EDEEF2}
QPushButton#cat, QPushButton#fold {border:none;padding:6px 2px;text-align:left;background:transparent;color:#35363B;font-weight:650}
QPushButton#cat:hover,QPushButton#fold:hover {color:#C11321;background:#F7F7F8}
QPushButton#item {padding:4px 4px 4px 23px;color:#414249}
QPushButton#nav,QPushButton#tab {background:transparent;border:0;border-bottom:2px solid transparent;border-radius:0;padding:8px 8px;color:#585961;font-size:13px;font-weight:550}
QPushButton#nav {padding:8px 4px;font-size:13px;border-bottom:2px solid #EBECEF}
QPushButton#nav:checked,QPushButton#tab:checked {color:#C21523;border-bottom:2px solid #D71928;font-weight:700}
QPushButton#nav:hover,QPushButton#tab:hover {background:#F8F8F9}
QPushButton#tab {padding:11px 10px}
QLabel#count {color:#5F606A;font-size:12px;font-weight:550}
QLabel#step {color:#BA1324;background:transparent;padding:3px 0;font-size:12px}
QLabel#section {font-size:11px;color:#686970;font-weight:600;letter-spacing:1px}
QLineEdit#name {font-size:18px}
QPushButton#flat {padding:6px 7px}
QListWidget,QTreeWidget {outline:0;border:0;background:white}
QTreeWidget::item,QListWidget::item {height:30px;border-radius:0;padding-left:3px}
QTreeWidget::item:selected,QListWidget::item:selected {background:#FFEDEF;color:#B21020}
QTreeWidget::item:hover,QListWidget::item:hover {background:#F4F5F7}
QDialog#popup {border:1px solid #D8D9DC;background:white}
QTabWidget::pane{border:1px solid #E2E3E6;background:white}
QTabBar::tab {background:#F4F5F6;padding:6px 13px;color:#424349;border:1px solid #E2E3E6}
QTabBar::tab:selected {background:#FFF1F2;color:#B81020}
"""


def tema_claro(app, adicional=""):
    app.setStyle("Fusion")
    app.styleHints().setColorScheme(Qt.ColorScheme.Light)
    pal = app.palette()
    pal.setColor(QPalette.Window, QColor("white"))
    pal.setColor(QPalette.Base, QColor("white"))
    pal.setColor(QPalette.Text, QColor("#19191C"))
    pal.setColor(QPalette.PlaceholderText, QColor("#78787D"))
    pal.setColor(QPalette.HighlightedText, QColor("white"))
    pal.setColor(QPalette.Highlight, QColor("#D71928"))
    for papel in (QPalette.Button, QPalette.AlternateBase):
        pal.setColor(papel, QColor("white"))
    for papel in (QPalette.ButtonText, QPalette.WindowText):
        pal.setColor(papel, QColor("#19191C"))
    app.setPalette(pal)
    app.setStyleSheet(CSS + adicional)
