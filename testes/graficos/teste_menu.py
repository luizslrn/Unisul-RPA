"""Exercita cliques de contexto, seleção, teclado e cópias em uma sessão isolada."""

import sys
from copy import deepcopy
from unittest.mock import patch

from PySide6.QtCore import Qt
from PySide6.QtGui import QContextMenuEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from unisul.studio.blocos import Faixa
from unisul.motor.fluxo import novo
from unisul.studio.editor import Editor, criar_app


def testar(real=False):
    app = criar_app()
    if real:
        from Xlib import X, display
        from Xlib.ext.xtest import fake_input

        d = display.Display()

    def clique(widget, pt, direito=False):
        if real:
            alvo = widget.mapToGlobal(pt)
            fake_input(d, X.MotionNotify, x=alvo.x(), y=alvo.y())
            fake_input(d, X.ButtonPress, 3 if direito else 1)
            fake_input(d, X.ButtonRelease, 3 if direito else 1)
            d.sync()
        elif direito:
            app.sendEvent(
                widget,
                QContextMenuEvent(QContextMenuEvent.Mouse, pt, widget.mapToGlobal(pt)),
            )
        else:
            QTest.mouseClick(widget, Qt.LeftButton, pos=pt)
        QTest.qWait(95 if real else 18)

    def abrir(widget):
        e.lista.ensureWidgetVisible(widget)
        QTest.qWait(45)
        clique(widget, widget.rect().center(), True)
        popup = QApplication.activePopupWidget()
        assert popup is e.menu_passo and popup.isVisible(), (
            "Clique direito não abriu o menu"
        )
        return {a.text(): a for a in popup.actions() if a.text()}

    def selecionar(item):
        m = e.menu_passo
        assert item.isEnabled(), item.text()
        clique(m, m.actionGeometry(item).center())
        assert not QApplication.activePopupWidget()

    def faixa(bloco):
        return next(
            w for w in e.lista.findChildren(Faixa) if w.bloco is bloco and w.isVisible()
        )

    def atalhar(tecla, mod=Qt.ControlModifier):
        alvo = app.focusWidget()
        assert alvo is not None
        QTest.keyClick(alvo, tecla, mod)
        QTest.qWait(50)

    e = Editor()
    e.show()
    e.raise_()
    e.activateWindow()
    QTest.qWait(350)
    app.clipboard().setText("texto intacto")
    inicio = deepcopy(e.passos)
    op = abrir(e.cards[1])
    assert e.i == 1 and not op["Colar"].isEnabled()
    assert all(nome in op for nome in ["Duplicar", "Copiar", "Colar", "Excluir passo"])
    selecionar(op["Copiar"])
    assert not e.sujo and inicio == e.passos
    assert app.clipboard().text() == "texto intacto"
    selecionar(abrir(e.cards[0])["Duplicar"])
    assert e.i == 1 and e.sujo and len(e.passos) == 3
    e.atualizar_campo("texto", "Mudei a espera")
    assert e.passos[0] == inicio[0]
    selecionar(abrir(e.cards[1])["Colar"])
    assert e.i == 2 and e.passos[2] == e.passos[3] == inicio[1]
    e.passos[2]["entao"][0]["corpo"][0]["texto"] = "Mudou"
    assert e.passos[3] == inicio[1]
    with patch.object(e, "confirmar", return_value=False) as pergunta:
        selecionar(abrir(e.cards[2])["Excluir passo"])
        assert len(e.passos) == 4 and pergunta.called
    with patch.object(e, "confirmar", return_value=True):
        selecionar(abrir(e.cards[2])["Excluir passo"])
        assert len(e.passos) == 3
    selecionar(abrir(e.cards[1])["Excluir passo"])
    assert e.passos == inicio

    # A cópia sobrevive à troca de fluxo e pode ser reutilizada em ramos vazios.
    e.definir("Ramos", [novo("if")])
    QTest.qWait(80)
    destino = e.passos[0]["senao"]
    op = abrir(faixa(destino))
    assert list(op) == ["Colar"]
    selecionar(op["Colar"])
    assert destino == [inicio[1]]
    assert e.bloco is destino and e.i == 0
    atalhar(Qt.Key_D)
    assert len(destino) == 2
    destino[1]["entao"].clear()
    assert destino[0] == inicio[1]
    with patch.object(e, "confirmar", return_value=True):
        atalhar(Qt.Key_Delete, Qt.NoModifier)
    assert len(destino) == 1
    atalhar(Qt.Key_V)
    assert destino == [inicio[1], inicio[1]]
    e.definir("Atalhos", [dict(novo("fill"), texto="origem")])
    QTest.qWait(60)
    QTest.mouseClick(e.cards[0], Qt.LeftButton)
    QTest.qWait(60)
    atalhar(Qt.Key_C)
    e.valor.setText("nova versão")
    atalhar(Qt.Key_V)
    assert [p["texto"] for p in e.passos] == ["nova versão", "origem"]
    e.valor.setFocus()
    e.valor.selectAll()
    atalhar(Qt.Key_V)
    assert e.valor.text() == "texto intacto" and len(e.passos) == 2
    e.valor.selectAll()
    atalhar(Qt.Key_Delete, Qt.NoModifier)
    assert e.valor.text() == "" and len(e.passos) == 2
    e.definir("Vazio", [])
    QTest.qWait(50)
    selecionar(abrir(faixa(e.passos))["Colar"])
    assert e.passos[0]["texto"] == "origem"

    e.definir("Agrupamento", [novo("group"), novo("wait")])
    selecionar(abrir(e.cards[0])["Renomear"])
    assert (
        app.focusWidget() is e.nome_grupo
        and e.nome_grupo.selectedText() == "Atividades"
    )
    QTest.keyClicks(e.nome_grupo, "Documentos")
    selecionar(abrir(e.cards[0])["Recolher"])
    assert e.passos[0]["recolhido"] and e.cards[0].titulo == "Documentos"
    selecionar(abrir(e.cards[1])["Copiar"])
    selecionar(abrir(e.cards[0])["Colar dentro"])
    assert len(e.cards) == 3 and e.passos[0]["acoes"] == [novo("wait")]
    with patch.object(e, "aviso") as aviso:
        e.definir("Fiscal", [novo("nfe")])
        e.duplicar()
        assert len(e.passos) == 1 and aviso.called and not e.sujo
        e.copiar()
        e.definir("Novo", [])
        e.colar()
        assert e.passos == [novo("nfe")]
        e.definir("Limite", [novo("wait")])
        e.passos.extend(novo("wait") for _ in range(498))
        aviso.reset_mock()
        e.adicionar_copia(dict(novo("each"), corpo=[novo("key")]))
        assert len(e.passos) == 499 and aviso.called
        ramo = [novo("wait")]
        passos = ramo
        for _ in range(8):
            passos = [dict(novo("each"), corpo=passos)]
        e.definir("Níveis", passos)
        e.escolher(0, ramo)
        aviso.reset_mock()
        e.adicionar_copia(novo("if"))
        assert len(ramo) == 1 and aviso.called
    if real:
        d.close()
    print("OK • contexto, destino, cópia de blocos, exclusão, atalhos, limite e NF-e")
    app.quit()


if __name__ == "__main__":
    if sys.argv[1:] == ["--sessao-isolada"] and sys.platform.startswith("linux"):
        testar(True)
    elif sys.argv[1:] == ["--sem-tela"]:
        import os

        os.environ["QT_QPA_PLATFORM"] = "offscreen"
        testar()
    else:
        print("Use --sem-tela ou --sessao-isolada em um X11 de teste.")
