"""Ensaio real de foco, teclas, XML, OCR e recuperação. Usar só em X11 isolado."""

import json
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch
from PySide6.QtCore import QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QFileDialog, QPushButton
from unisul.motor.fluxo import ler
from unisul.dados.notas import Lote
from unisul.studio.painel_notas import DialogoRevisao
from testes.graficos.teste_tela import esperar
from unisul.studio.editor import Editor, criar_app


def testar(base):
    app = criar_app()
    e = Editor()
    avisos = []
    e.aviso = lambda msg: avisos.append(str(msg))
    e.showMaximized()
    with (
        patch.object(QFileDialog, "getExistingDirectory", return_value=str(base)),
        patch.object(e, "confirmar", return_value=True),
    ):
        e.exemplo_laboratorio()
    assert not avisos, avisos
    sim = e.simulador
    try:
        plan = e.arquivo
        base = plan.parent
        diario = base / "confirmacoes.jsonl"
        lote = Lote(plan)
        assert not diario.exists() and len(lote.pendentes) == 5
        QTest.qWait(1700)
        assert sim.poll() is None
        e.raise_()
        e.activateWindow()
        QTest.qWait(500)
        nfe = e.passos[1]
        assert not e.demo.isChecked()

        def rodar():
            with patch.object(e, "confirmar", return_value=True):
                e.executar()
            esperar(lambda: not e.ocupado, 80)
            print(avisos, e.estado.text(), flush=True)

        def confirmados():
            return [
                json.loads(l)["ID"]
                for l in diario.read_text(encoding="utf8").splitlines()
            ]

        xml = base / "xml/101025.xml"
        dados = xml.read_bytes()
        xml.write_bytes(dados.replace(b"340.90", b"341.90"))
        rodar()
        assert (
            "ID 3" in avisos.pop()
            and plan.read_bytes() == lote.conteudo
            and not diario.exists()
            and not lote.aviso.exists()
        )
        xml.write_bytes(dados)
        with patch.object(e, "dialogo") as previa:
            e.prever_notas()
            assert previa.call_args.args[1].rowCount() == 5
        # Simula a perda da mensagem depois de a primeira nota ter sido confirmada.
        nfe.update(texto="Retorno ausente", segundos=1)
        rodar()
        assert "ID 1" in avisos.pop() and confirmados() == ["1"] and lote.aviso.exists()
        assert plan.read_bytes() == lote.conteudo
        nfe.update(texto="Nota confirmada", segundos=7)
        rodar()
        assert "pendente" in avisos.pop()

        def escolher():
            d = app.activeModalWidget()
            if not isinstance(d, DialogoRevisao):
                if d:
                    d.reject()
                return
            d.opcao.setCurrentIndex(1)
            if d.aplicar.isEnabled():
                d.reject()
                return
            d.conferido.click()
            d.aplicar.click()

        botao = next(
            b
            for b in e.findChildren(QPushButton)
            if b.text() == "Revisar interrupção" and b.isVisibleTo(e)
        )
        QTimer.singleShot(120, escolher)
        botao.click()
        assert "Revisão salva" in avisos.pop() and not lote.aviso.exists()
        assert [r["Registro"] for r in ler(plan)] == ["OK", "Sim", "", "", "", ""]
        assert confirmados() == ["1"]
        rodar()
        assert not avisos and confirmados() == ["1", "3", "4", "5", "6"]
        assert [r["Registro"] for r in ler(plan)] == [
            "OK",
            "Sim",
            "OK",
            "OK",
            "OK",
            "OK",
        ]
        rodar()
        assert "Nenhuma nota pendente" in avisos.pop()
        print("OK • conferência prévia, revisão, retomada sem duplicar e fila vazia")
    finally:
        sim.terminate()
        sim.wait()


if __name__ == "__main__":
    if sys.argv[1:] != ["--sessao-isolada"]:
        raise SystemExit(
            "Use --sessao-isolada em uma sessão gráfica exclusiva de testes."
        )
    with tempfile.TemporaryDirectory() as tmp:
        testar(Path(tmp))
