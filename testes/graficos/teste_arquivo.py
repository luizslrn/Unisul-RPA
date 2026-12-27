"""Operações locais do menu Arquivo e contraste do agendamento."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPalette
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QFileDialog, QMenu, QMessageBox

from unisul.robot.agenda import UNICA
from unisul.robot.fila import Fila
from unisul.robot.painel import ESTILO, Cadastro, Painel
from unisul.studio.editor import Editor, criar_app
from unisul.studio.estilo import tema_claro


def testar():
    app = criar_app()
    e = Editor()
    e.show()
    e.activateWindow()
    QTest.qWait(120)
    opcoes = e.arquivo_menu.findChild(QMenu).actions()
    assert e.arquivo_menu.findChild(QMenu).layoutDirection() == Qt.LeftToRight
    assert opcoes[4].menu().title() == "Exemplos"
    opcoes[4].menu().actions()[0].trigger()
    assert e.nome.text() == "Cadastro de contatos"
    QTest.keyClick(e, Qt.Key_F11)
    assert e.navegacao.isHidden() and e.direita.isHidden()
    assert e.reabrir_acoes.isVisible() and e.reabrir_propriedades.isVisible()
    e.reabrir_acoes.click()
    assert e.navegacao.isVisible() and e.direita.isHidden()
    e.reabrir_propriedades.click()
    e.recolher_acoes.click()
    assert e.navegacao.isHidden() and e.direita.isVisible()
    e.recolher_propriedades.click()
    assert e.direita.isHidden()
    QTest.keyClick(e, Qt.Key_F11)
    assert e.navegacao.isVisible() and e.direita.isVisible()
    with TemporaryDirectory() as d:
        a, b = Path(d) / "ação.json", Path(d) / "outro.json"
        e.definir("Um", [])
        with patch.object(
            QFileDialog, "getSaveFileName", return_value=(str(a), "")
        ) as pedir:
            opcoes[2].trigger()
            e.nome.setText("Um salvo")
            QTest.keyClick(e, Qt.Key_S, Qt.ControlModifier)
            assert pedir.call_count == 1
            assert json.loads(a.read_bytes())["nome"] == "Um salvo"
            e.nova_aba()
            assert not e.caminho_fluxo
            pedir.return_value = (str(b), "")
            e.salvar()
            e.abas.setCurrentIndex(0)
            e.nome.setText("Aba 1")
            e.salvar()
            assert e.caminho_fluxo == a and pedir.call_count == 2
            assert json.loads(b.read_bytes())["nome"] == "Meu fluxo"
            opcoes[-1].trigger()
            assert e.caminho_fluxo == b and len(e.docs) == 1
            with patch.object(
                QFileDialog, "getOpenFileName", return_value=(str(a), "")
            ):
                opcoes[1].trigger()
            assert e.caminho_fluxo == a
            e.salvar()
            assert pedir.call_count == 2
            a.write_bytes(b"alterado")
            with patch.object(e, "confirmar", return_value=False):
                e.salvar()
            assert a.read_bytes() == b"alterado"
            opcoes[3].trigger()
            assert e.caminho_fluxo == b and pedir.call_count == 3
            e.marcar_edicao()
            with patch.object(QMessageBox, "question", return_value=QMessageBox.Cancel):
                e.fechar_atual()
            assert e.caminho_fluxo == b
            e.salvar()
            QTest.keyClick(e, Qt.Key_W, Qt.ControlModifier)
            assert e.isVisible() and not e.caminho_fluxo and not e.passos
    e.hide()
    pal = app.palette()
    pal.setColor(QPalette.Base, QColor("#222222"))
    pal.setColor(QPalette.Button, QColor("#222222"))
    app.setPalette(pal)
    tema_claro(app, ESTILO)
    f = Fila(":memory:")
    w = Painel(f)
    w.relogio.stop()
    c = Cadastro(w)
    c.abas.setCurrentIndex(1)
    c.agenda.tipo.setCurrentText(UNICA)
    c.show()
    QTest.qWait(120)
    for campo in (c.agenda.hora, c.agenda.data):
        img = campo.grab().toImage()
        assert img.pixelColor(img.width() // 2, img.height() // 2).lightness() > 235
    assert c.agenda.ativar.isVisible()
    c.hide()
    w.hide()
    f.db.close()
    print(
        "OK • Arquivo, atalhos, salvamento por aba, conflito externo, fechamento e contraste"
    )


if __name__ == "__main__":
    testar()
