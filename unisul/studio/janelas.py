from PySide6.QtCore import QPoint, QRect, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QHeaderView,
    QLineEdit,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from unisul.studio.estilo import botao, label


class Seletor(QWidget):
    pronto = Signal(object)

    def __init__(self, imagem, ponto):
        super().__init__(
            None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
        )
        self.img, self.ponto = imagem, ponto
        self.setGeometry(QApplication.primaryScreen().geometry())
        self.setCursor(Qt.CrossCursor)
        self.setMouseTracking(True)
        self.inicio = None
        self.pos = QPoint(0, 0)
        self.info = (
            "Clique no ponto desejado" if ponto else "Arraste para delimitar a área"
        )
        self.info += "    •    Esc para cancelar"

    def paintEvent(self, event):
        p = QPainter(self)
        p.drawImage(self.rect(), self.img)
        p.fillRect(self.rect(), QColor(15, 15, 16, 83))
        p.setPen(QPen(QColor("#DF1223"), 2))
        if self.inicio is not None and not self.ponto:
            ret = QRect(self.inicio, self.pos).normalized()
            p.save()
            p.setClipRect(ret)
            p.drawImage(self.rect(), self.img)
            p.restore()
            p.drawRect(ret)
        else:
            p.drawEllipse(self.pos, 13, 13)
        y = self.height() - 64 if self.pos.y() < 80 else 20
        faixa = QRect(self.width() // 2 - 190, y, 380, 40)
        p.fillRect(faixa, QColor("#171719"))
        p.setPen(Qt.white)
        p.drawText(faixa, Qt.AlignCenter, self.info)
        p.end()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.inicio = self.pos = e.position().toPoint()
        else:
            self.close()

    def mouseMoveEvent(self, e):
        self.pos = e.position().toPoint()
        self.update()

    def mouseReleaseEvent(self, e):
        if self.inicio is None or e.button() != Qt.LeftButton:
            return
        x, y = self.img.width() / self.width(), self.img.height() / self.height()
        a = e.position().toPoint()
        if self.ponto:
            valor = [int(a.x() * x), int(a.y() * y)]
        else:
            ret = QRect(self.inicio, a).normalized().intersected(self.rect())
            if min(ret.width(), ret.height()) < 4:
                self.inicio = None
                self.update()
                return
            valor = [
                round(ret.x() * x),
                round(ret.y() * y),
                int(ret.width() * x),
                int(ret.height() * y),
            ]
        self.hide()
        self.pronto.emit(valor)

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self.close()

    def closeEvent(self, e):
        self.pronto.emit(None)
        e.accept()


def tabela(dados):
    t = QTableWidget(len(dados), len(dados[0]))
    t.setHorizontalHeaderLabels(list(dados[0]))
    t.setEditTriggers(QAbstractItemView.NoEditTriggers)
    t.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
    for i, row in enumerate(dados):
        for j, v in enumerate(row.values()):
            t.setItem(i, j, QTableWidgetItem(v))
    return t


class Formulario(QWidget):
    """Destino de demonstração. Os registros ficam apenas em memória."""

    def __init__(self):
        super().__init__()
        self.setObjectName("white")
        self.setAttribute(Qt.WA_StyledBackground)
        self.setWindowTitle("Unisul RPA • Formulário local")
        self.setFixedSize(500, 485)
        l = QVBoxLayout(self)
        l.setContentsMargins(36, 30, 36, 30)
        l.setSpacing(10)
        l.addWidget(label("DEMONSTRAÇÃO LOCAL", "section"))
        l.addWidget(label("Cadastro de contatos", "heading"))
        l.addSpacing(8)
        self.campos = []
        for nome in ["Nome", "Cidade"]:
            l.addWidget(label(nome, "title"))
            campo = QLineEdit()
            campo.setFixedHeight(42)
            self.campos.append(campo)
            l.addWidget(campo)
        l.addSpacing(8)
        self.btn = botao("Cadastrar", None, self.cadastrar)
        self.btn.setFixedHeight(62)
        self.btn.setStyleSheet(
            "QPushButton{background:white;color:#18181B;font-size:22px;font-weight:600;border:2px solid #D3D3D6;border-radius:9px}"
        )
        l.addWidget(self.btn)
        self.mensagem = label("Aguardando o primeiro registro…", "green")
        l.addWidget(self.mensagem)
        l.addWidget(
            label(
                "Mantenha a janela nesta posição. Para parar, segure Esc.", "sub", True
            )
        )
        self.registros = []

    def cadastrar(self):
        self.registros.append(
            dict(zip(["Nome", "Cidade"], [c.text() for c in self.campos]))
        )
        self.mensagem.setText(f"{len(self.registros)} cadastro(s) em memória")
        for c in self.campos:
            c.clear()

    def local(self, widget):
        s = QApplication.primaryScreen()
        q = widget.mapToGlobal(QPoint(0, 0)) - s.geometry().topLeft()
        d = s.devicePixelRatio()
        return [round(v * d) for v in (q.x(), q.y(), widget.width(), widget.height())]

    def proteger(self, ponto):
        if not self.isVisible() or not self.isActiveWindow():
            raise RuntimeError("O formulário de teste perdeu o foco.")
        if ponto:
            s = QApplication.primaryScreen()
            pos = (
                QPoint(*(round(n / s.devicePixelRatio()) for n in ponto))
                + s.geometry().topLeft()
            )
            if QApplication.widgetAt(pos) not in self.campos + [self.btn]:
                raise RuntimeError("Clique fora do formulário de teste.")
        elif QApplication.focusWidget() not in self.campos:
            raise RuntimeError("Nenhum campo de teste em foco.")
