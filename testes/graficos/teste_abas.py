"""Navegação entre fluxos e persistência de metadados. Não envia eventos ao desktop."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QFileDialog, QComboBox
from unisul.studio.editor import criar_app, Editor
from testes.graficos.teste_previa import exemplo
from unisul.motor.fluxo import validar


def teste():
    app = criar_app()
    e = Editor()
    e.resize(1366, 768)
    e.show()
    e.definir("Pedidos", validar(exemplo("web")))
    e.escolher(0)
    e.atualizar_campo("seletor", "input#total")
    e.nova_aba()
    assert e.passos == [] and not e.sujo
    e.definir("Somas", validar(exemplo("soma")))
    e.escolher(0)
    e.opcao_passo(False)
    assert len(e.selecao_execucao(None)) == len(e.passos) - 1
    e.abas.setCurrentIndex(0)
    assert e.sujo and e.passos[0]["seletor"] == "input#total"
    e.historico_edicao.navegar()
    assert e.passos[0]["seletor"] == "#total"
    e.abas_navegacao.button(2).click()
    assert e.projeto.topLevelItem(1).childCount() == 5
    e.abrir_item(e.projeto.topLevelItem(1).child(1))
    assert e.bloco[e.i]["nome"] == "filial"
    e.escolher(0, e.passos[-1]["passos"])
    QTest.qWait(150)
    assert any(
        x.currentText() == "total" for x in e.direita.widget().findChildren(QComboBox)
    )
    e.abas.setCurrentIndex(1)
    assert e.passos[0].desativado and e.sujo
    with TemporaryDirectory() as tmp:
        nome = str(Path(tmp) / "teste.json")
        with patch.object(QFileDialog, "getSaveFileName", return_value=(nome, "")):
            e.salvar()
        assert json.loads(Path(nome).read_text(encoding="utf8"))["versao"] == 3
        e.novo()
        with patch.object(QFileDialog, "getOpenFileName", return_value=(nome, "")):
            e.abrir()
        assert e.passos[0].desativado
        e.fechar_aba(1)
        assert len(e.docs) == 1 and e.nome.text() == "Pedidos"
    e.hide()
    app.processEvents()
    print("OK • abas, histórico independente, projeto, referência e passo desativado")


if __name__ == "__main__":
    teste()
