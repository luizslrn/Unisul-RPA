"""Valida arraste real pelo servidor X11 de teste e a persistência de blocos."""

import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

from PySide6.QtCore import Qt, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QFileDialog

from unisul.studio.blocos import Acao, Faixa
from testes.graficos.teste_tela import esperar
from unisul.studio.editor import Editor, criar_app


def teste():
    from Xlib import X, display
    from Xlib.ext.xtest import fake_input

    app = criar_app()
    d = display.Display()
    e = Editor()
    e.novo()
    e.show()
    e.adicionar("if")
    e.atualizar_campo("texto", "sim")
    QTest.qWait(300)

    def arrastar(src, dst):
        a = src.mapToGlobal(src.rect().center())
        b = dst.mapToGlobal(dst.rect().center())
        final = []

        def enviar(i):
            pt = a + (b - a) * (i / 15)
            fake_input(d, X.MotionNotify, x=pt.x(), y=pt.y())
            if i == 0:
                fake_input(d, X.ButtonPress, 1)
            if i == 15:
                fake_input(d, X.ButtonRelease, 1)
                final.append(True)
            d.sync()
            if i < 15:
                QTimer.singleShot(35, lambda: enviar(i + 1))

        enviar(0)
        esperar(lambda: final)
        QTest.qWait(260)

    def faixa(bloco):
        return next(
            w for w in e.lista.findChildren(Faixa) if w.isVisible() and w.bloco is bloco
        )

    p = e.passos[0]
    src = next(w for w in e.esquerda.findChildren(Acao) if w.origem == "fill")
    # A paleta pode ultrapassar a altura do painel quando há mais categorias.
    e.esquerda.ensureWidgetVisible(src)
    QTest.qWait(120)
    arrastar(src, faixa(p["entao"]))
    assert len(p["entao"]) == 1, p
    e.atualizar_campo("texto", "Olá")
    arrastar(e.cards[1], faixa(p["senao"]))
    assert not p["entao"] and p["senao"][0]["texto"] == "Olá", p
    QTest.mouseClick(faixa(p["entao"]), Qt.LeftButton)
    e.adicionar("each")
    e.selecionar_ramo("corpo")
    e.adicionar("key")
    QTest.qWait(150)
    arrastar(e.cards[1], faixa(e.passos))
    assert e.passos[1]["corpo"][0]["tipo"] == "key", e.passos
    assert not e.transferir((e.passos, 1), e.passos[1]["corpo"], 0)
    e.escolher(-1)
    e.adicionar("group")
    grupo = e.passos[-1]
    e.nome_grupo.setText("Etapa de teste")
    QTest.mouseClick(e.marcado.seta, Qt.LeftButton)
    QTest.qWait(150)
    assert grupo["recolhido"]
    antes = e.passos[1]
    arrastar(e.cards[2], e.cards[-1])
    assert not grupo["recolhido"] and grupo["acoes"] == [antes], e.passos
    assert not e.transferir((e.passos, 1), antes["corpo"], 0)
    QTest.mouseClick(e.cards[2].seta, Qt.LeftButton)
    assert grupo["recolhido"]
    with tempfile.TemporaryDirectory() as pasta:
        path = str(Path(pasta) / "teste.json")
        original = e.passos
        with patch.object(QFileDialog, "getSaveFileName", return_value=(path, "")):
            e.salvar()
        e.novo()
        with patch.object(QFileDialog, "getOpenFileName", return_value=(path, "")):
            e.abrir()
        assert e.passos == original
        for i in range(len(e.cards)):
            QTest.mouseClick(e.cards[i], Qt.LeftButton)
            app.processEvents()
            assert e.marcado is e.cards[i]
    print("OK • arraste da paleta, troca de ramo, bloco com filhos e JSON")
    d.close()


if __name__ == "__main__":
    if sys.platform == "linux" and sys.argv[1:] == ["--sessao-isolada"]:
        teste()
    else:
        print("Use --sessao-isolada em uma sessão X11 de teste com escala de 100%.")
