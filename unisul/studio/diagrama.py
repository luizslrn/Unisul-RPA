"""Geometria comum dos cabeçalhos, ramos e conectores do fluxo."""

from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QFrame

FUNDO = QColor("#FCFCFD")
BORDA = QColor("#BDC6CF")
ACENTO = QColor("#C61223")


LARGURA_ACAO = 328
RECUO = 34


def limites(largura, trilhos, altura=0, zoom=1.0):
    """O espaço extra de cada contêiner depende do seu ramo mais profundo."""
    profundidade = trilhos[0] if trilhos else altura
    alvo = round(LARGURA_ACAO * zoom)
    margem = min(40, max(22, (largura - alvo) // 2))
    disponivel = largura - 2 * margem
    recuo = min(round(RECUO*zoom), max(3, (disponivel - 210) // (2 * max(1, profundidade))))
    simples = min(alvo, disponivel - 2 * recuo * profundidade)
    x = (largura - max(1, simples + 2 * recuo * altura)) // 2
    return x, largura - x


def base(p, widget, trilhos, altura=0):
    w, h = widget.width(), widget.height()
    p.fillRect(widget.rect(), FUNDO)
    for nivel in trilhos:
        x, fim = limites(w, trilhos, nivel, widget.editor.zoom)
        p.fillRect(x, 0, fim - x, h, Qt.white)
        p.setPen(BORDA)
        p.drawLine(x, 0, x, h)
        p.drawLine(fim, 0, fim, h)
    return limites(w, trilhos, altura, widget.editor.zoom)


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
    def __init__(self, editor, bloco, posicao, trilhos, altura=0):
        super().__init__()
        self.editor, self.bloco, self.posicao = editor, bloco, posicao
        self.trilhos, self.altura = trilhos, altura
        self.setFixedHeight(13 if altura else 20)
        if not altura:
            self.setAttribute(Qt.WA_Hover)
            self.setCursor(Qt.PointingHandCursor)
            self.setToolTip("Inserir uma ação entre estes passos")
            self.setAccessibleName("Inserir ação")

    def paintEvent(self, event):
        p = QPainter(self)
        x, fim = base(p, self, self.trilhos, self.altura)
        if self.altura:
            p.fillRect(x, 0, fim - x, 12, Qt.white)
            p.setPen(BORDA)
            p.drawPolyline(
                [QPoint(x, 0), QPoint(x, 12), QPoint(fim, 12), QPoint(fim, 0)]
            )
        else:
            centro = (x + fim) // 2
            p.setPen(QColor("#9FA4AD"))
            p.drawLine(centro, 0, centro, 19)
            p.drawLine(centro - 4, 15, centro, 19)
            p.drawLine(centro + 4, 15, centro, 19)
            if self.underMouse() and self.isEnabled():
                mais(p, QPoint(centro, 10), True)
        p.end()

    def mouseReleaseEvent(self, evento):
        if (
            not self.altura
            and evento.button() == Qt.LeftButton
            and self.rect().contains(evento.position().toPoint())
        ):
            self.editor.inserir_rapido(self.bloco, self.posicao, self)
