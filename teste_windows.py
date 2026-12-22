"""Teste nativo do Windows. Localiza os controles de uma janela local sem clicar."""

import sys
from concurrent.futures import ThreadPoolExecutor
from time import monotonic


def ensaio():
    from PySide6.QtCore import QRect
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import (
        QApplication,
        QWidget,
        QGridLayout,
        QLabel,
        QPushButton,
    )
    from inteligente import estrutura, janela, novo_alvo, por_estrutura, indicar

    app = QApplication.instance() or QApplication([])
    w = QWidget()
    w.setWindowTitle("Unisul RPA • Teste de UI Automation")
    grade = QGridLayout(w)
    grade.setVerticalSpacing(32)
    for linha, nome in enumerate(("Alpha", "Beta")):
        grade.addWidget(QLabel(nome), linha, 0)
        b = QPushButton("Editar")
        b.setAccessibleName("Editar")
        b.setObjectName("editar" + nome)
        grade.addWidget(b, linha, 1)
    w.resize(420, 210)
    w.show()
    w.raise_()
    w.activateWindow()
    try:
        QTest.qWait(850)
        info = janela()
        if info[0] != int(w.winId()):
            raise RuntimeError("Ative a janela de teste e tente novamente.")
        with ThreadPoolExecutor(max_workers=1) as pool:
            futuro = pool.submit(estrutura, info)
            limite = monotonic() + 13
            while not futuro.done() and monotonic() < limite:
                QTest.qWait(35)
            dados = futuro.result(timeout=1)
        if info != janela():
            raise RuntimeError("A janela perdeu o foco durante o teste.")
        p = dict(novo_alvo(), texto="Editar", papel="button", ancora="Beta")
        caixa, metodo = por_estrutura(dados, p, info[2])
        ponto = b.mapToGlobal(b.rect().center())
        escala = w.devicePixelRatioF()
        if not caixa.contains(round(ponto.x() * escala), round(ponto.y() * escala)):
            raise RuntimeError("A posição do botão difere da fornecida pelo Windows.")
        atributos = indicar(dados, caixa.center().toTuple())
        p.update(atributos)
        p.update(texto="Editar.", aproximar=True)
        if por_estrutura(dados, p, QRect(info[2])) != (caixa, "Aproximado"):
            raise RuntimeError("Falha ao localizar o botão pelo nome aproximado.")
        print(
            f"OK • UI Automation • {metodo} e Aproximado • linha Beta • nenhum clique enviado"
        )
    finally:
        w.close()
        app.processEvents()


if __name__ == "__main__":
    if sys.platform != "win32":
        sys.exit("Este ensaio requer o Windows.")
    ensaio()
