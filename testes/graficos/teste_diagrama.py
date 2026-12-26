"""Alterna o diagrama sem controlar o desktop ou executar o robô."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QFileDialog

from unisul.motor.contrato import serializar
from unisul.motor.fluxo import novo
from unisul.studio.diagrama import limites
from unisul.studio.edicao import fechado, preferencias
from unisul.studio.editor import Editor, criar_app


def ensaio():
    app = criar_app()
    e = Editor()
    e.resize(1400, 980)
    e.show()
    QTest.qWait(100)
    alertas = []
    e.aviso = alertas.append
    assert len(e.cards) == 10 and all(not c.compacto for c in e.cards)
    for largura in (1400, 920):
        e.resize(largura, 760)
        QTest.qWait(80)
        larguras = []
        for c in e.cards:
            x, fim = limites(c.width(), c.trilhos, c.altura)
            assert c.seta.x() == fim - 27 and x + fim == c.width()
            assert c.seta.geometry().right() < fim
            larguras.append(fim - x)
        assert larguras[1] > larguras[2] > larguras[3] >= 200
        assert larguras[0] <= 329
    assert not e.compactar.isVisible()
    e.menu_compactar.trigger()
    app.processEvents()
    assert len(e.cards) == 10 and sum(c.compacto for c in e.cards) == 8
    assert not e.cards[1].compacto and not e.cards[2].compacto
    e.resize(1400, 920)
    QTest.qWait(60)
    assert e.compactar.isVisible()
    QTest.mouseClick(e.cards[5].seta, Qt.LeftButton)
    app.processEvents()
    assert not e.cards[5].compacto and e.cards[4].compacto
    assert e.cards[5].height() > e.cards[4].height()
    QTest.keyClick(e.marcado, Qt.Key_Left)
    assert e.marcado.compacto
    QTest.keyClick(e.marcado, Qt.Key_Right)
    assert not e.marcado.compacto
    e.historico_edicao.navegar()
    assert e.marcado.compacto
    e.historico_edicao.navegar(True)
    assert not e.marcado.compacto
    e.dobrar.click()
    assert len(e.cards) == 2 and all(c.compacto for c in e.cards)
    e.dobrar.click()
    assert len(e.cards) == 10 and not any(c.compacto for c in e.cards)
    print("OK • larguras, ações compactas, setas, teclado, desfazer e ramos")

    e.definir("Fluxo anterior", [dict(novo("fill"), texto="Nome"), novo("key")])
    with TemporaryDirectory() as tmp:
        path = Path(tmp) / "arquivo.json"
        with (
            patch.object(QFileDialog, "getSaveFileName", return_value=(str(path), "")),
            patch.object(QFileDialog, "getOpenFileName", return_value=(str(path), "")),
        ):
            e.salvar()
            anterior = json.loads(path.read_text(encoding="utf-8"))
            assert "editor" not in anterior
            e.novo()
            e.abrir()
            assert not any(c.compacto for c in e.cards)
            QTest.mouseClick(e.cards[0].seta, Qt.LeftButton)
            assert fechado(e.passos[0]) and not fechado(e.passos[1])
            assert preferencias(e.passos)["1"]["fechado"]
            e.salvar()
            assert (
                json.loads(path.read_text(encoding="utf-8"))["passos"]
                == anterior["passos"]
            )
            e.novo()
            e.abrir()
            assert e.cards[0].compacto and not e.cards[1].compacto
            assert serializar(e.passos) == anterior["passos"]
            e.escolher(0)
            e.valor.setText("Novo valor")
            assert e.marcado.resumo_visual() == "Novo valor"
            QTest.mouseClick(e.cards[1], Qt.LeftButton, Qt.ControlModifier)
            assert len(e.selecao) == 2
            QTest.keyClick(e.marcado, Qt.Key_Delete)
            assert not e.passos
            e.historico_edicao.navegar()
            assert e.cards[0].compacto and len(e.cards) == 2
    assert not alertas, alertas
    print("OK • JSON anterior, persistência, edição, seleção e exclusão em lote")
    e.hide()


if __name__ == "__main__":
    ensaio()
