"""Ensaio com o formulário de teste. Usar em sessão X11 isolada a 100%."""

import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from PySide6.QtCore import Qt
from PySide6.QtGui import QImage
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QCheckBox, QComboBox, QSpinBox, QDoubleSpinBox
from testes.graficos.teste_tela import esperar
from unisul.studio.editor import Editor, criar_app


def ensaio():
    app = criar_app()
    e = Editor()
    e.show()
    e.exemplo_erros()
    e.activateWindow()
    avisos = []
    e.aviso = lambda m: avisos.append(str(m))
    e.dialogo = lambda *args: None
    QTest.qWait(260)
    painel = e.direita.widget()
    regra = e.passos[0]
    numero = painel.findChild(QSpinBox)
    intervalo = painel.findChild(QDoubleSpinBox)
    numero.setValue(0)
    assert not intervalo.isEnabled()
    numero.setValue(1)
    intervalo.setValue(0.25)
    assert regra["intervalo_ms"] == 250 and regra["repeticoes"] == 1
    check = painel.findChild(QCheckBox)
    assert not check.isChecked()
    check.click()
    assert regra["capturar"]
    e.escolher(0, regra["erro"])
    combos = e.direita.widget().findChildren(QComboBox)
    assert any(c.findText("tentativa") >= 0 for c in combos)
    e.alternar_parada()
    with (
        TemporaryDirectory() as tmp,
        patch("unisul.motor.tratamento.pasta_capturas", return_value=Path(tmp)),
    ):
        with patch.object(e, "confirmar", return_value=False) as confirmar:
            e.executar(True)
            assert not e.ocupado and not list(Path(tmp).iterdir())
            confirmar.assert_called_once()
        with patch.object(e, "confirmar", return_value=True):
            e.executar(True)
        esperar(
            lambda: (
                avisos
                or (
                    getattr(e, "painel_debug", None) and e.painel_debug.isActiveWindow()
                )
            ),
            12,
        )
        assert not avisos, avisos
        painel = e.painel_debug
        assert painel.atual == 4, painel.atual
        t = painel.dados
        dados = {
            t.topLevelItem(k).text(0): t.topLevelItem(k).text(1)
            for k in range(t.topLevelItemCount())
        }
        assert dados["tentativa"] == "2" and dados["passo_erro"] == "2", dados
        assert "Exportar" in dados["erro"]
        img = Path(dados["captura_erro"])
        assert list(Path(tmp).iterdir()) == [img]
        assert not QImage(str(img)).isNull()
        form = e.form
        QTest.keyClick(painel, Qt.Key_F5)
        esperar(lambda: not e.ocupado, 12)
        assert not avisos and form.registros == [
            {"Nome": "Revisar passo 2", "Cidade": "Porto Alegre"}
        ], (avisos, form.registros)
        assert e.resultados["motivo"] == dados["erro"]
        assert e.job.tratados == 1 and any(str(img) in evento for evento in e.logs)
        print(
            "OK • consentimento, busca OCR, nova tentativa, captura PNG, F5 e cadastro de revisão"
        )
    app.quit()


if (
    __name__ == "__main__"
    and sys.platform == "linux"
    and sys.argv[1:] == ["--sessao-isolada"]
):
    ensaio()
