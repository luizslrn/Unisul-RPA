"""Ensaio com entradas reais. Usar só em sessão X11 isolada, escala 100%."""

import json
from pathlib import Path
from subprocess import Popen
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QFileDialog, QMessageBox
from unisul.studio.edicao import paradas
from unisul.motor.fluxo import novo
from testes.graficos.teste_tela import esperar
from unisul.studio.editor import criar_app, Editor


def testar(pasta, previa=None):
    app = criar_app()
    e = Editor()
    e.show()
    e.activateWindow()
    avisos = []
    e.aviso = lambda msg: avisos.append(str(msg))
    e.dialogo = lambda *args: None
    QTest.qWait(250)
    e.escolher(2, e.passos[1]["entao"][0]["corpo"])
    QTest.qWait(90)
    QTest.mouseClick(e.marcado, Qt.LeftButton, pos=QPoint(10, 21))
    assert paradas(e.passos) == {6}
    QTest.keyClick(e, Qt.Key_F9)
    assert not paradas(e.passos)
    QTest.keyClick(e, Qt.Key_F9)
    arquivo = pasta / "fluxo.json"
    with patch.object(QFileDialog, "getSaveFileName", return_value=(str(arquivo), "")):
        e.salvar()
    e.novo()
    with (
        patch.object(QMessageBox, "question", return_value=QMessageBox.Yes),
        patch.object(QFileDialog, "getOpenFileName", return_value=(str(arquivo), "")),
    ):
        e.abrir()
    assert paradas(e.passos) == {6} and not avisos, avisos

    def pausa(n):
        esperar(
            lambda: (
                avisos
                or (
                    getattr(e, "painel_debug", None)
                    and e.painel_debug.isActiveWindow()
                    and e.painel_debug.isVisible()
                    and e.job.pausado
                )
            ),
            15,
        )
        assert not avisos, avisos
        d = e.painel_debug
        assert d.atual == n, (d.atual, n)
        QTest.qWait(100)
        return d

    QTest.keyClick(e, Qt.Key_F5)
    for i, row in enumerate(e.dados, 1):
        d = pausa(6)
        f = e.form
        assert f.registros == e.dados[: i - 1] and not f.campos[0].text()
        t = d.dados
        dados = {
            t.topLevelItem(k).text(0): t.topLevelItem(k).text(1)
            for k in range(t.topLevelItemCount())
        }
        assert dados == {
            **row,
            "indice": str(i),
            "cliente": row["Nome"],
            "encontrado": "sim",
        }, dados
        if i == 1 and previa:
            assert d.grab().save(str(previa))
        QTest.keyClick(d, Qt.Key_F10)
        d = pausa(7)
        assert f.campos[0].text() == row["Nome"]
        QTest.keyClick(d, Qt.Key_F5)
    esperar(lambda: not e.ocupado, 10)
    assert not avisos and f.registros == e.dados, (avisos, f.registros)
    print(
        "OK • F9, JSON, pausa por linha, valores, F10, F5, Tab, OCR e três cadastros",
        flush=True,
    )
    esperar(e.isActiveWindow)
    QTest.keyClick(e, Qt.Key_F10)
    d = pausa(1)
    QTest.keyClick(d, Qt.Key_Escape)
    esperar(lambda: not e.ocupado)
    assert (
        len(avisos) == 1 and "interrompid" in avisos[0].lower() and not e.job.historico
    ), avisos
    avisos.clear()
    print("OK • interrupção antes da primeira ação", flush=True)
    saida = pasta / "resultado.txt"
    proc = Popen(
        [
            sys.executable,
            "-m",
            "testes.graficos.teste_tela",
            "--alvo",
            str(saida),
        ]
    )
    try:
        esperar(saida.with_suffix(".json").exists)
        campo, botao, _ = json.loads(saida.with_suffix(".json").read_text())
        e.definir(
            "Foco externo",
            [
                dict(novo("click"), ponto=campo),
                dict(novo("fill"), texto="Teste de foco"),
                dict(novo("click"), ponto=botao),
            ],
        )
        e.escolher(1)
        e.alternar_parada()
        e.confirmar = lambda *args: True
        e.executar(True)
        d = pausa(2)
        assert d.destino and d.destino[1] == proc.pid, d.destino
        d.continuar.click()
        esperar(lambda: not e.ocupado)
        assert not avisos and saida.read_text() == "Teste de foco", avisos
        print("OK • retomada e preenchimento em outro processo", flush=True)
        e.executar(True)
        d = pausa(2)
        proc.terminate()
        proc.wait()
        d.continuar.click()
        esperar(lambda: not e.ocupado)
        assert len(avisos) == 1 and len(e.job.historico) == 1, (avisos, e.job.historico)
        print(
            "OK • destino fechado durante a pausa interrompe o fluxo antes de preencher",
            flush=True,
        )
    finally:
        if proc.poll() is None:
            proc.terminate()
        proc.wait()
    app.quit()


if (
    __name__ == "__main__"
    and sys.argv[1:] == ["--sessao-isolada"]
    and sys.platform == "linux"
):
    with TemporaryDirectory() as pasta:
        testar(Path(pasta))
