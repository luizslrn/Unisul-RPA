"""Gera os ICOs do instalador e dos executáveis a partir da marca em SVG."""

from pathlib import Path
from struct import pack

from PySide6.QtCore import QBuffer, QIODevice, Qt
from PySide6.QtGui import QImage, QPainter
from PySide6.QtSvg import QSvgRenderer

PASTA = Path(__file__).resolve().parents[2] / "recursos/icones"
TAMANHOS = (16, 20, 24, 32, 40, 48, 64, 96, 128, 256)


def gerar(nome):
    svg = QSvgRenderer(str(PASTA / (nome + ".svg")))
    if not svg.isValid():
        raise ValueError(nome)
    imagens = bytearray()
    indice = bytearray(pack("<HHH", 0, 1, len(TAMANHOS)))
    inicio = 6 + 16 * len(TAMANHOS)
    for n in TAMANHOS:
        pix = QImage(n, n, QImage.Format_ARGB32)
        pix.fill(Qt.transparent)
        painter = QPainter(pix)
        svg.render(painter)
        painter.end()
        fluxo = QBuffer()
        fluxo.open(QIODevice.WriteOnly)
        if not pix.save(fluxo, "PNG"):
            raise RuntimeError(nome)
        dados = bytes(fluxo.data())
        indice += pack(
            "<BBBBHHII",
            n % 256,
            n % 256,
            0,
            0,
            1,
            32,
            len(dados),
            inicio + len(imagens),
        )
        imagens += dados
    return indice + imagens


if __name__ == "__main__":
    for nome in ("unisul", "robot", "instalador"):
        (PASTA / (nome + ".ico")).write_bytes(gerar(nome))
