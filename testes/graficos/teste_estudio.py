"""Ensaio do editor com dados fictícios e sem entrada em aplicativos externos."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from PySide6.QtCore import Qt, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFileDialog, QInputDialog, QPushButton
from unisul.motor.contrato import serializar
from unisul.studio.edicao import fechado, titulo
from unisul.studio.estudio import Inserir
from unisul.motor.fluxo import novo, validar
from unisul.studio.editor import Editor, criar_app


def ensaio():
    app = criar_app()
    e = Editor()
    e.resize(1240, 800)
    e.show()
    QTest.qWait(100)
    e.aviso = lambda texto: avisos.append(str(texto))
    avisos = []

    def tecla(tecla, mod=Qt.ControlModifier):
        QTest.keyClick(app.focusWidget() or e, tecla, mod)
        QTest.qWait(40)

    e.novo()
    e.adicionar("wait_element")
    e.atualizar_campo("target", {"linux": {"name": "Salvar"}, "win": {"name": "Save"}})
    e.selecionar_ramo("encontrado")
    e.adicionar("set")
    e.atualizar_campo("texto", "Concluído")
    with patch.object(
        QInputDialog, "getText", return_value=("Registrar resultado", True)
    ):
        tecla(Qt.Key_F2, Qt.NoModifier)
    assert e.marcado.titulo == "Registrar resultado", e.marcado.titulo
    e.duplicar()
    assert e.marcado.titulo == "Registrar resultado"
    tecla(Qt.Key_Z)
    assert len(e.bloco) == 1
    tecla(Qt.Key_Y)
    assert len(e.bloco) == 2
    tecla(Qt.Key_Z)
    e.escolher(0)
    e.todos_blocos()
    assert fechado(e.passos[0]) and len(e.cards) == 1
    assert len(validar(serializar(e.passos))[0]["encontrado"]) == 1
    with TemporaryDirectory() as pasta:
        path = Path(pasta) / "estudio.json"
        with patch.object(QFileDialog, "getSaveFileName", return_value=(str(path), "")):
            e.salvar()
        d = json.loads(path.read_text(encoding="utf-8"))
        assert "editor" in d and "Registrar resultado" not in str(d["passos"])
        e.novo()
        with patch.object(QFileDialog, "getOpenFileName", return_value=(str(path), "")):
            e.abrir()
        assert not avisos, avisos
        assert len(e.cards) == 1 and fechado(e.passos[0])
        assert titulo(e.passos[0]["encontrado"][0]) == "Registrar resultado"
    tecla(Qt.Key_J)
    assert app.focusWidget() is e.procurar
    QTest.keyClicks(e.procurar, "resultado")
    tecla(Qt.Key_Return, Qt.NoModifier)
    assert e.marcado.titulo == "Registrar resultado" and len(e.cards) == 2
    assert e.bloco is e.passos[0]["encontrado"]

    def buscar():
        janela = QApplication.activeModalWidget() or QApplication.activePopupWidget()
        if not isinstance(janela, Inserir):
            avisos.append("Busca não aberta")
            return
        QTest.keyClicks(janela.campo, "preencher")
        QTest.keyClick(janela.campo, Qt.Key_Return)
        if janela.isVisible():
            janela.reject()

    QTimer.singleShot(100, buscar)
    tecla(Qt.Key_T, Qt.ControlModifier | Qt.ShiftModifier)
    assert not avisos and e.bloco[-1]["tipo"] == "fill", (avisos, e.bloco)
    e.escolher(0)
    e.todos_blocos()
    e.abrir_saida(2)
    QTest.qWait(80)
    erro = next(
        b
        for b in e.saida.findChildren(QPushButton)
        if b.text() == "Ir ao passo" and b.isVisible()
    )
    erro.click()
    assert e.marcado.numero == "03" and e.bloco[e.i]["tipo"] == "fill"
    e.valor.setFocus()
    QTest.keyClicks(e.valor, "teste")
    QTest.qWait(250)
    assert not any(b.isVisible() for b in e.saida.findChildren(QPushButton))
    e.marcado.setFocus()
    tecla(Qt.Key_Z)
    assert e.valor.text() == ""
    tecla(Qt.Key_Y)
    assert e.valor.text() == "teste"
    e.abrir_saida(2)
    e.logs = ["Leitura OK"]
    e.resultados = {"resultado": "OK"}
    for n in (0, 1):
        e.botoes_saida[n].click()
        assert e.saida.isVisible() and e.aba_saida == n
        e.botoes_saida[n].click()
        assert not e.saida.isVisible()
    e.navegacao.hide()
    e.direita.hide()
    tecla(Qt.Key_F)
    assert e.navegacao.isVisible() and e.busca.hasFocus()
    e.restaurar_paineis()
    assert e.direita.isVisible()
    e.definir("Novos passos", [novo("if"), novo("each"), novo("nfe"), novo("group")])
    e.todos_blocos()
    assert all(fechado(p) for p in e.passos)
    e.todos_blocos()
    assert not any(fechado(p) for p in e.passos)
    e.definir("Teste", [])
    assert not e.voltar_edicao.isEnabled() and not e.refazer.isEnabled()
    assert not avisos, avisos
    print(
        "OK • inserir, desfazer/refazer, renomear, JSON, estrutura, validação e painéis"
    )
    app.quit()


if __name__ == "__main__":
    ensaio()
