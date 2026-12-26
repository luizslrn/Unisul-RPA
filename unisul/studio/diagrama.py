"""Geometria comum dos cabeçalhos, ramos e conectores do fluxo."""

from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QFrame

FUNDO = QColor("#F5F6F8")
BORDA = QColor("#C8CDD4")
ACENTO = QColor("#C61223")


def limites(largura, nivel):
    recuo = min(17, max(6, (largura - 190) // 16))
    return 52 + nivel * recuo, largura - 14 - nivel * recuo


def base(p, widget, nivel):
    w, h = widget.width(), widget.height()
    p.fillRect(widget.rect(), FUNDO)
    if nivel:
        x, fim = limites(w, 0)
        p.fillRect(x, 0, fim - x, h, Qt.white)
        p.setPen(BORDA)
        for i in range(nivel):
            x, fim = limites(w, i)
            p.drawLine(x, 0, x, h)
            p.drawLine(fim, 0, fim, h)
    return limites(w, nivel)


def mais(p, centro, ativo=False):
    p.setPen(QPen(ACENTO if ativo else QColor("#949AA4"), 1))
    p.setBrush(ACENTO if ativo else QColor("white"))
    p.setRenderHint(QPainter.Antialiasing)
    p.drawEllipse(centro, 8, 8)
    p.setPen(QPen(QColor("white") if ativo else QColor("#545963"), 1.4))
    for a in (QPoint(4, 0), QPoint(0, 4)):
        p.drawLine(centro - a, centro + a)
    p.setRenderHint(QPainter.Antialiasing, False)


class Ligacao(QFrame):
    def __init__(self, editor, bloco, posicao, nivel, fechar=False):
        super().__init__()
        self.editor, self.bloco, self.posicao = editor, bloco, posicao
        self.nivel, self.fechar = nivel, fechar
        self.setFixedHeight(11 if fechar else 24)
        if not fechar:
            self.setAttribute(Qt.WA_Hover)
            self.setCursor(Qt.PointingHandCursor)
            self.setToolTip("Inserir uma ação entre estes passos")
            self.setAccessibleName("Inserir ação")

    def paintEvent(self, event):
        p = QPainter(self)
        x, fim = base(p, self, self.nivel)
        if self.fechar:
            p.fillRect(x, 0, fim - x, 9, Qt.white)
            p.setPen(BORDA)
            p.drawPolyline([QPoint(x, 0), QPoint(x, 9), QPoint(fim, 9), QPoint(fim, 0)])
        else:
            centro = (x + fim) // 2
            p.setPen(QColor("#9FA4AD"))
            p.drawLine(centro, 0, centro, 23)
            p.drawLine(centro - 4, 19, centro, 23)
            p.drawLine(centro + 4, 19, centro, 23)
            if self.underMouse() and self.isEnabled():
                mais(p, QPoint(centro, 11), True)
        p.end()

    def mouseReleaseEvent(self, evento):
        if (
            not self.fechar
            and evento.button() == Qt.LeftButton
            and self.rect().contains(evento.position().toPoint())
        ):
            self.editor.inserir_rapido(self.bloco, self.posicao, self)
