"""Teste funcional em sessão Linux X11 isolada. Nunca acessa o ERP."""

import json
import shutil
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

from PySide6.QtTest import QTest
from PySide6.QtWidgets import QFileDialog, QLabel, QLineEdit, QMessageBox, QWidget

from unisul.motor.executar import Execucao
from unisul.motor.fluxo import ler, novo
from unisul.dados.notas import Lote
from testes.graficos.teste_tela import esperar
from unisul.studio.editor import Editor, criar_app


def ensaio(pasta):
    app = criar_app()
    base = Path(__file__).resolve().parents[2] / "exemplos"
    plan = Path(shutil.copy(base / "notas.xlsx", pasta))
    editor = Editor()
    editor.show()
    fluxo = shutil.copy(base / "notas.json", pasta)
    with (
        patch.object(QFileDialog, "getOpenFileName", return_value=(fluxo, "")),
        patch.object(QMessageBox, "question", return_value=QMessageBox.Yes),
    ):
        editor.abrir()
    QTest.qWait(220)
    assert (
        editor.passos == json.loads(Path(fluxo).read_text(encoding="utf-8"))["passos"]
    )
    with patch.object(editor, "dialogo") as dlg:
        editor.prever_notas()
        assert dlg.call_args.args[1].rowCount() == 2
    with (
        patch.object(editor, "confirmar", return_value=True),
        patch.object(QMessageBox, "information") as info,
    ):
        editor.simular_notas("LANÇADO")
        assert info.called
        assert not Lote(next(pasta.glob("SIMULACAO-*.xlsx"))).pendentes
    editor.hide()
    janela = QWidget()
    janela.resize(520, 220)
    entrada = QLineEdit(janela)
    entrada.setGeometry(24, 24, 460, 50)
    msg = QLabel("Aguardando", janela)
    msg.setGeometry(24, 96, 450, 70)
    msg.setStyleSheet("background:white;color:black;font-size:26px")
    enviados = []

    def confirmar():
        enviados.append(entrada.text())
        msg.setText("Nota confirmada")

    entrada.textChanged.connect(lambda _: msg.setText("Aguardando"))
    entrada.returnPressed.connect(confirmar)
    janela.show()
    janela.raise_()
    janela.activateWindow()
    entrada.setFocus()
    QTest.qWait(400)
    assert janela.isActiveWindow()
    origem = msg.mapToGlobal(msg.rect().topLeft())
    p = dict(
        novo("nfe"),
        texto="Nota confirmada",
        area=[origem.x(), origem.y(), 450, 70],
        marca="LANÇADO",
        segundos=6,
        corpo=[
            dict(novo("fill"), texto="{{ID}} {{NumNota}} {{DataValidade}} {{Total}}"),
            dict(novo("key"), tecla="Enter"),
        ],
    )
    lote = Lote(plan)
    p["corpo"] = [
        dict(
            novo("group"),
            titulo="Confirmar documento",
            recolhido=True,
            acoes=p["corpo"],
        )
    ]
    grupo = dict(novo("group"), titulo="Lançamentos", recolhido=True, acoes=[p])
    job = Execucao([grupo], lote.dados, lote=lote)
    fim = []
    job.fim.connect(lambda ok, m: fim.append((ok, m)))
    job.iniciar(0.1)
    esperar(lambda: bool(fim), 25)
    print(fim, enviados, flush=True)
    assert fim[0][0] and enviados == [
        "1 101023 18/10/2026 689133,08",
        "4 001025 02/11/2026 1287,50",
    ]
    assert [row["Registro"] for row in ler(plan)] == [
        "LANÇADO",
        "Sim",
        "",
        "LANÇADO",
        "OK",
        "",
        "",
        "",
    ]
    assert not Lote(plan).pendentes
    app.quit()


if __name__ == "__main__" and sys.argv[1:] == ["--sessao-isolada"]:
    with tempfile.TemporaryDirectory() as temp:
        ensaio(Path(temp))
