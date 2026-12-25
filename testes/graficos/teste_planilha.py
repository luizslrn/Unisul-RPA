"""Teste gráfico local com CSV descartável, sem aplicativos externos."""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import sys
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QMessageBox,
    QPushButton,
)
from unisul.motor.fluxo import ler
from testes.graficos.teste_tela import esperar
from unisul.studio.editor import Editor, criar_app


def testar(pasta):
    app = criar_app()
    e = Editor()
    e.show()
    avisos = []
    telas = []
    e.aviso = lambda v: avisos.append(str(v))
    e.dialogo = lambda titulo, t: telas.append(
        [t.item(i, 3).text() for i in range(t.rowCount())]
    )
    e.exemplo_planilha()
    QTest.qWait(100)
    arquivo = pasta / "ficticios.csv"
    inicial = e.arquivo.read_bytes()
    arquivo.write_bytes(inicial)
    e.definir(e.nome.text(), e.passos, True, arquivo, False)
    e.escolher(1)

    def filtrar():
        e.direita.widget().findChild(QCheckBox).click()
        QTest.qWait(70)

    filtrar()
    assert "filtro" not in e.passos[1]
    filtrar()
    col = next(
        c
        for c in e.direita.widget().findChildren(QComboBox)
        if c.accessibleName() == "Coluna"
    )
    col.setCurrentText("Registro")
    assert e.passos[1]["filtro"]["coluna"] == "Registro"
    next(
        b
        for b in e.direita.widget().findChildren(QPushButton)
        if b.text() == "Ver registros filtrados"
    ).click()
    assert telas.pop() == [""] * 5
    e.escolher(2, e.passos[1]["corpo"])
    for esperado in (True, False):
        e.direita.widget().findChild(QCheckBox).click()
        assert e.bloco[e.i]["limpar"] is esperado
    fluxo = pasta / "exemplo.json"
    with patch.object(QFileDialog, "getSaveFileName", return_value=(str(fluxo), "")):
        e.salvar()
    e.novo()
    with (
        patch.object(QMessageBox, "question", return_value=QMessageBox.Yes),
        patch.object(QFileDialog, "getOpenFileName", return_value=(str(fluxo), "")),
    ):
        e.abrir()
    assert not avisos, avisos
    e.executar()
    esperar(lambda: not e.ocupado, 12)
    esperado = ["OK", "OK", "", "OK", "", ""]
    assert not avisos and telas == [esperado], (avisos, telas)
    assert arquivo.read_bytes() == inicial and not list(pasta.glob("*-antes-*"))
    assert e.resultados["ultimo_registro"] == "OK"
    e.demo.click()
    with patch.object(e, "confirmar", return_value=False) as confirmar:
        e.executar()
        assert str(arquivo) in confirmar.call_args.args[1]
    assert not e.ocupado and arquivo.read_bytes() == inicial
    with patch.object(e, "confirmar", return_value=True):
        e.executar()
    esperar(lambda: not e.ocupado, 14)
    assert not avisos and e.dados == ler(arquivo), avisos
    assert [r["Registro"] for r in e.dados] == esperado
    assert e.job.tabela.backup.read_bytes() == inicial
    assert e.job.tabela.gravacoes == 2
    print("OK • filtro, JSON, simulação, cancelamento, D3 e D6, cópia e releitura")
    app.quit()


if (
    __name__ == "__main__"
    and sys.argv[1:] == ["--sessao-isolada"]
    and sys.platform == "linux"
):
    with TemporaryDirectory() as pasta:
        testar(Path(pasta))
