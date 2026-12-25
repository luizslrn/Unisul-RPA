"""Interação no editor e execução opcional em sessão X11 isolada."""

import sys
import tempfile
from pathlib import Path
from unittest.mock import patch
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFileDialog, QPushButton
from PySide6.QtTest import QTest
from unisul.studio.blocos import Acao
from unisul.studio.editor import Editor, criar_app
from testes.graficos.teste_tela import esperar


def teste():
    app = criar_app()
    e = Editor()
    e.show()
    e.novo()
    QTest.qWait(200)

    def clicar(w):
        QTest.mouseClick(w, Qt.LeftButton)
        app.processEvents()

    def menu(nome):
        next(a for a in e.menu_passo.actions() if a.text() == nome).trigger()
        app.processEvents()

    clicar(next(b for b in e.esquerda.findChildren(Acao) if b.origem == "group"))
    g = e.passos[0]
    assert e.marcado.titulo == "Atividades"
    QTest.keyClick(e.marcado, Qt.Key_F2)
    assert e.nome_grupo.selectedText() == "Atividades"
    QTest.keyClicks(e.nome_grupo, "Importar XML")
    assert g["titulo"] == e.marcado.titulo == "Importar XML"
    clicar(
        next(
            b
            for b in e.direita.findChildren(QPushButton)
            if b.text() == "Adicionar ao grupo"
        )
    )
    e.adicionar("key")
    e.adicionar("group")
    segundo = g["acoes"][1]
    e.selecionar_ramo("acoes")
    e.adicionar("wait")
    clicar(e.cards[2].seta)
    clicar(e.cards[0].seta)
    e.adicionar("select")
    assert len(e.cards) == 2 and e.cards[1].numero == "05"
    assert e.posicoes[id(e.passos[1])] == 4
    with tempfile.TemporaryDirectory() as pasta:
        path = str(Path(pasta) / "grupos.json")
        with patch.object(QFileDialog, "getSaveFileName", return_value=(path, "")):
            e.salvar()
        e.novo()
        with patch.object(QFileDialog, "getOpenFileName", return_value=(path, "")):
            e.abrir()
    assert e.passos[0] == g and g["recolhido"] and segundo["recolhido"]
    assert e.cards[0].titulo == "Importar XML" and len(e.cards) == 2
    menu("Copiar")
    clicar(e.cards[0])
    menu("Colar dentro")
    assert e.bloco is e.passos[0]["acoes"] and len(e.cards) == 5
    assert e.bloco[-1]["tipo"] == "select" and e.bloco[1]["recolhido"]
    clicar(e.cards[0])
    menu("Renomear")
    assert e.nome_grupo.selectedText() == "Importar XML"
    menu("Recolher")
    menu("Duplicar")
    assert (
        e.passos[0] == e.passos[1] and e.passos[0]["acoes"] is not e.passos[1]["acoes"]
    )
    QTest.keyClick(e.marcado, Qt.Key_Right)
    assert e.passos[0]["recolhido"] and not e.passos[1]["recolhido"]
    QTest.keyClick(e.marcado, Qt.Key_Left)
    assert e.passos[1]["recolhido"]
    with patch.object(e, "confirmar", return_value=False):
        menu("Excluir passo")
        assert len(e.passos) == 3
    print("OK • grupos, nome, setas, atalhos, cópia, seleção e arquivo", flush=True)
    e.sujo = False
    e.exemplo_atividades()
    if sys.argv[1:] == ["--sessao-isolada"] and sys.platform == "linux":
        clicar(e.marcado.seta)
        assert all(p["recolhido"] for p in e.passos[1]["corpo"])
        with patch.object(e, "dialogo") as dlg, patch.object(e, "aviso") as aviso:
            e.executar()
            esperar(lambda: dlg.called or aviso.called, 30)
            assert not aviso.called, aviso.call_args
            tabela = dlg.call_args.args[1]
            atual = [
                [tabela.item(i, j).text() for j in range(2)]
                for i in range(tabela.rowCount())
            ]
            assert atual == [[r["Nome"], r["Cidade"]] for r in e.dados], atual
            print("OK • três contatos com todos os grupos recolhidos", flush=True)
    app.quit()


if __name__ == "__main__":
    teste()
