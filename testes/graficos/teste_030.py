from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QInputDialog
from unisul.studio.editor import criar_app, Editor
from unisul.motor.fluxo import novo


def testar():
    app = criar_app()
    with TemporaryDirectory() as d:
        e = Editor()
        e.pasta_copias = Path(d)
        e.show()
        e.definir("Projeto", [dict(novo("subflow"), passos=[novo("log")])])
        e.escolher(0, e.passos[0]["passos"])
        assert "Subfluxo" in e.trajeto.toolTip()
        e.escala.setCurrentText("130%")
        assert e.marcado.height() > 65
        e.escala.setCurrentText("100%")
        with patch.object(QInputDialog, "getText", return_value=("Conferência fiscal", True)):
            e.opcao_passo(True)
        e.buscar_passo()
        e.procurar.setText("conferencia")
        assert len(e.destinos_busca) == 1
        e.opcao_passo(False)
        QTest.qWait(2100)
        assert e.rascunho.exists()
        e.nova_aba()
        assert not e.rascunho
        e2 = Editor()
        e2.pasta_copias = Path(d)
        with patch.object(QInputDialog, "getItem", side_effect=lambda *a: (a[3][0], True)):
            e2.recuperar()
        passo = e2.passos[0]["passos"][0]
        assert passo.desativado and passo.anotacao == "Conferência fiscal"
        assert e2.sujo and not e2.caminho_fluxo
        e2.gravar_fluxo(Path(d) / "copia.json")
        e.abas.setCurrentIndex(0)
        e.descartar_copias()
        assert len(list(Path(d).glob("*.json"))) == 1
        print("OK • zoom, navegação, anotação, pesquisa e recuperação isolada")


if __name__ == "__main__":
    testar()
