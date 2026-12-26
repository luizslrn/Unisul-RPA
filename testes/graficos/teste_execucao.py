"""Exercita o Studio com entrada simulada e configurações descartáveis."""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from PySide6.QtCore import Qt, QSettings
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QFileDialog
from unisul.motor.fluxo import novo
from unisul.studio.editor import Editor, criar_app
from unisul.sistema.versoes import identificar
from unisul.studio.versoes import Versoes
from testes.graficos.teste_tela import esperar


def executar(editor, entrada):
    avisos = []
    editor.aviso = lambda msg: avisos.append(str(msg))
    editor.confirmar = lambda *args: True
    editor.definir(
        "Parada",
        [
            dict(novo("wait"), segundos=60),
            dict(novo("set"), nome="depois", texto="indevido"),
        ],
    )
    c = editor.controles
    assert c.manter.isChecked() and not c.parar.isEnabled()

    def parar():
        assert editor.isVisible() and c.parar.isEnabled()
        assert not editor.run.isEnabled() and not editor.vertical.isEnabled()
        assert not editor.depurar.isEnabled() and not c.atualizar.isVisible()
        QTest.mouseClick(c.parar, Qt.LeftButton)
        esperar(lambda: not editor.ocupado)
        assert editor.run.isEnabled() and editor.vertical.isEnabled()
        assert not c.parar.isEnabled() and editor.job.cancelado
        assert "depois" not in editor.resultados and not avisos, avisos
        assert "interrompida" in editor.estado.text()

    editor.run.click()
    parar()
    editor.run.click()
    esperar(lambda: c.passo == 1)
    assert "Aguardar" in editor.estado.text()
    parar()
    editor.depurar.click()
    esperar(lambda: c.job is not None and c.job.pausado)
    parar()
    print("OK • parada imediata, em espera e em pausa, com edição bloqueada")

    c.manter.setChecked(False)
    outro = Editor()
    assert not outro.controles.manter.isChecked()
    outro.deleteLater()
    editor.run.click()
    assert not editor.isVisible()
    entrada.parar.return_value = True
    esperar(lambda: not editor.ocupado)
    assert editor.isVisible() and "Esc" in avisos.pop()
    entrada.parar.return_value = False
    c.manter.setChecked(True)
    editor.definir("Sucesso", [dict(novo("set"), nome="fim", texto="ok")])
    editor.run.click()
    esperar(lambda: not editor.ocupado)
    assert editor.resultados == {"fim": "ok"} and not avisos, avisos
    assert not c.parar.isEnabled() and editor.run.isEnabled()
    print("OK • preferência persistente, modo oculto, Esc e nova execução")

    editor.raise_()
    editor.activateWindow()
    QTest.qWait(120)
    tela = editor.screen()
    alvo = editor.mapToGlobal(editor.rect().center()) - tela.geometry().topLeft()
    ponto = list((alvo * tela.devicePixelRatio()).toTuple())
    editor.definir("Proteção", [dict(novo("click"), ponto=ponto)])
    editor.run.click()
    editor.raise_()
    editor.activateWindow()
    esperar(lambda: not editor.ocupado)
    assert avisos and "atingiria o Studio" in avisos.pop(), avisos
    entrada.clicar.assert_not_called()
    print("OK • clique sobre o próprio Studio bloqueado")

    with patch(
        "unisul.studio.editor.Execucao", side_effect=RuntimeError("Falha de teste")
    ):
        editor.run.click()
        esperar(lambda: not editor.ocupado)
        assert avisos.pop() == "Falha de teste" and editor.vertical.isEnabled()
        assert not c.parar.isEnabled() and c.atualizar.isEnabled()


def versoes(e, pasta):
    pacotes = [
        identificar(n) for n in ("Unisul-RPA-0.21-pre.1.zip", "Unisul-RPA-0.15.zip")
    ]
    with (
        patch("unisul.studio.versoes.ATUAL", identificar("Unisul-RPA-0.20-pre.1.zip")),
        patch("unisul.studio.versoes.consultar", side_effect=[TimeoutError(), pacotes]),
        patch.object(QFileDialog, "getExistingDirectory", return_value=pasta),
        patch("unisul.studio.versoes.baixar", return_value=Path(pasta)) as baixar,
    ):
        d = Versoes(e)
        d.show()
        esperar(lambda: d.tarefa is None)
        assert not d.zip.isEnabled() and d.recarregar.isEnabled()
        d.recarregar.click()
        esperar(lambda: d.tarefa is None)
        assert "0.21" in d.resumo.text() and "0.15" in d.resumo.text()
        assert d.atualizar.isEnabled()
        with patch.object(e, "sujo", True):
            d.atualizar.click()
            assert "Salve" in d.estado.text() and d.tarefa is None
        with (
            patch.object(e, "sujo", False),
            patch.object(e, "indice_doc", 0),
            patch.object(e, "docs", [None, ("outra", False, {"sujo": True})]),
        ):
            d.atualizar.click()
            assert "Salve" in d.estado.text() and d.tarefa is None
        with (
            patch.object(e, "sujo", False),
            patch.object(e, "confirmar", return_value=False),
            patch("unisul.studio.versoes.verificar_instalacao"),
        ):
            d.atualizar.click()
            assert d.tarefa is None
        d.lista.setCurrentItem(d.lista.topLevelItem(1))
        assert not d.atualizar.isEnabled()
        assert "antigas" in d.estado.text()
        for b, instalar in ((d.zip, False), (d.instalar, True)):
            b.click()
            esperar(lambda: d.tarefa is None)
            assert baixar.call_args.args[:3] == (pacotes[1], pasta, instalar)
            assert d.abrir.isVisible()
        d.reject()
        print(
            "OK • consulta indisponível, nova tentativa, versão anterior, ZIP e instalação"
        )


if __name__ == "__main__":
    app = criar_app()
    with (
        TemporaryDirectory() as tmp,
        patch("unisul.motor.executar.Entrada") as entrada,
        patch(
            "unisul.studio.execucao.preferencias",
            return_value=QSettings(tmp + "/teste.ini", QSettings.IniFormat),
        ),
        patch("unisul.studio.historico.automatico", return_value=False),
    ):
        entrada.return_value.parar.return_value = False
        e = Editor()
        e.show()
        executar(e, entrada.return_value)
        versoes(e, tmp)
        e.hide()
