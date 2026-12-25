"""Valida a interface sem abrir o ERP ou enviar eventos ao desktop."""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QLineEdit,
    QCheckBox,
    QPushButton,
    QMenu,
    QFileDialog,
    QComboBox,
    QDoubleSpinBox,
)
from unisul.studio.blocos import Acao
from unisul.motor.fluxo import NOMES, novo
from unisul.studio.editor import criar_app, Editor


def teste():
    app = criar_app()
    e = Editor()
    e.resize(1000, 620)
    e.show()
    QTest.qWait(100)
    assert e.windowTitle().startswith("Unisul RPA")
    assert not e.windowIcon().isNull()
    assert not e.windowIcon().pixmap(32, 32).isNull()
    for largura, altura in ((1920, 1020), (920, 600), (1366, 768)):
        # Alguns gerenciadores de janelas X11 limitam a janela ao monitor.
        if app.platformName() == "xcb":
            tela = e.screen().availableGeometry()
            largura = min(largura, max(e.minimumWidth(), tela.width() - 32))
            altura = min(altura, max(e.minimumHeight(), tela.height() - 60))
        e.resize(largura, altura)
        QTest.qWait(150)
        assert e.width() == largura, (e.width(), largura, e.isMaximized())
        assert e.nome.width() > 240
        assert (
            e.demo.width() >= e.demo.fontMetrics().horizontalAdvance(e.demo.text()) + 40
        )
        assert e.run.isVisible()
    QTest.keyClick(e, Qt.Key_F, Qt.ControlModifier)
    app.processEvents()
    assert e.busca.hasFocus()
    for termo, esperado in [
        ("LOGICA-NENHUMA", set()),
        ("NF-e", {"nfe"}),
        ("OCR", {"until", "exists", "smart"}),
        ("Clicar no ponto", {"smart"}),
        ("Clicar em texto", {"smart"}),
        ("Clique", {"smart"}),
        ("scroll", {"scroll"}),
        ("desaparecer", {"wait_element"}),
        ("ancora", {"smart"}),
        ("senao", {"if"}),
        ("", set(NOMES) - {"click", "ocr"}),
    ]:
        e.busca.setText(termo)
        app.processEvents()
        assert {
            b.origem for b in e.esquerda.findChildren(Acao) if b.isVisible()
        } == esperado, termo
    assert e.demo.isChecked()
    QTest.mouseClick(e.demo, Qt.LeftButton)
    assert not e.demo.isChecked()
    e.sujo = False
    e.exemplo_notas()
    assert e.passos[0]["tipo"] == "nfe"
    assert e.arquivo.name == "notas.xlsx"
    with TemporaryDirectory() as temp:
        path = Path(temp) / "base.xlsx"
        path.write_bytes(b"ID;Valor\n1;100")
        anterior = e.arquivo
        dados = e.dados
        with (
            patch.object(QFileDialog, "getOpenFileName", return_value=(str(path), "")),
            patch.object(e, "aviso") as aviso,
        ):
            e.importar()
            assert aviso.called
            msg = aviso.call_args.args[0]
            assert "CSV" in msg and "notas.xlsx" in msg and "base.xlsx" in msg
            assert e.arquivo == anterior and e.dados is dados
            path.write_bytes(anterior.read_bytes())
            aviso.reset_mock()
            e.importar()
            assert not aviso.called and e.arquivo == path and len(e.dados) == 8
        csv = Path(temp) / "excel.csv"
        csv.write_bytes(
            "NumNota;Situação;Total\r\n001025;LANÇADO;1287,50\r\n".encode("cp1252")
        )
        with (
            patch.object(QFileDialog, "getOpenFileName", return_value=(str(csv), "")),
            patch.object(e, "aviso") as aviso,
        ):
            e.importar()
            assert not aviso.called and e.arquivo == csv
            assert e.dados == [
                {"NumNota": "001025", "Situação": "LANÇADO", "Total": "1287,50"}
            ]
            csv.write_bytes(b"ID;Nome\n1;\x81")
            e.importar()
            assert "CSV UTF-8" in aviso.call_args.args[0]
            assert e.dados[0]["Situação"] == "LANÇADO"
        e.sujo = False
    e.novo()
    e.adicionar("wait")
    e.adicionar("key")

    def comando(nome):
        botao = next(
            b
            for b in e.direita.findChildren(QPushButton)
            if b.toolTip() == "Opções do passo"
        )
        menu = botao.findChild(QMenu)
        acao = next(a for a in menu.actions() if a.text() == nome)
        acao.trigger()
        app.processEvents()

    comando("Mover para cima")
    assert e.passos[0]["tipo"] == "key"
    comando("Excluir passo")
    assert len(e.passos) == 1

    def opcao(titulo):
        return next(
            w
            for w in e.direita.findChildren(QComboBox)
            if w.accessibleName() == titulo and w.isVisible()
        )

    e.definir("Um clique", [])
    app.processEvents()
    cliques = [b for b in e.esquerda.findChildren(Acao) if b.text() == "Clique"]
    assert len(cliques) == 1
    cliques[0].click()
    app.processEvents()
    assert opcao("Localizar por").currentText() == "Elemento"
    opcao("Tipo de clique").setCurrentText("Botão direito")
    e.valor.setText("Editar")
    for modo in ("Automático", "Visual (RDP)", "Texto (OCR)", "Ponto fixo", "Elemento"):
        opcao("Localizar por").setCurrentText(modo)
        app.processEvents()
        assert len(e.passos) == 1 and e.i == 0 and e.cards[0].titulo == "Clique"
        assert opcao("Localizar por").currentText() == modo
        assert opcao("Tipo de clique").currentText() == "Botão direito"
        assert modo in e.cards[0].detalhe
        if modo == "Ponto fixo":
            e.atualizar_campo("ponto", [55, 90])
        else:
            assert e.valor.text() == "Editar"
    opcao("Localizar por").setCurrentText("Ponto fixo")
    assert e.passos[0]["ponto"] == [55, 90]
    e.duplicar()
    app.processEvents()
    opcao("Localizar por").setCurrentText("Texto (OCR)")
    assert e.passos[1]["texto"] == "Editar" and e.passos[0]["tipo"] == "click"
    with TemporaryDirectory() as temp:
        caminho = str(Path(temp) / "clique.json")
        with patch.object(QFileDialog, "getSaveFileName", return_value=(caminho, "")):
            e.salvar()
        esperado = e.passos
        e.novo()
        with patch.object(QFileDialog, "getOpenFileName", return_value=(caminho, "")):
            e.abrir()
        assert esperado == e.passos
    e.definir("Rolagem", [dict(novo("smart"), texto="Recife")])
    app.processEvents()
    opcao("Se não encontrar").setCurrentText("Aguardar")
    app.processEvents()
    tempo = next(
        w
        for w in e.direita.findChildren(QDoubleSpinBox)
        if w.accessibleName() == "Tempo limite"
    )
    tempo.setValue(27)
    opcao("Se não encontrar").setCurrentText("Rolar até encontrar")
    app.processEvents()
    opcao("Onde rolar").setCurrentText("Ponto indicado")
    app.processEvents()
    from unisul.studio.painel_rolagem import registrar_ponto

    registrar_ponto(e, [331, 240])
    app.processEvents()
    opcao("Direção").setCurrentText("Para cima")
    app.processEvents()
    opcao("Localizar por").setCurrentText("Texto (OCR)")
    app.processEvents()
    busca = e.passos[0]["busca"]
    assert (
        busca["ponto"] == [331, 240]
        and busca["limite"] == 27
        and busca["direcao"] == "Para cima"
    )
    opcao("Se não encontrar").setCurrentText("Interromper")
    app.processEvents()
    assert "busca" not in e.passos[0]
    e.definir("Condição", [])
    e.adicionar("wait_element")
    app.processEvents()
    p = e.passos[0]
    assert p["options"]["poll_interval_ms"] == 200
    opcao("Condição").setCurrentText("Desaparecer")
    app.processEvents()
    assert p["options"]["condition"] == "vanish"
    assert not next(
        c
        for c in e.direita.findChildren(QCheckBox)
        if "estáveis" in c.text() and c.isVisible()
    ).isEnabled()
    entrada = next(
        w
        for w in e.direita.findChildren(QLineEdit)
        if "Nome do elemento" in w.accessibleName() and w.isVisible()
    )
    QTest.keyClicks(entrada, "Editar")
    assert any(v.get("name") == "Editar" for v in p["target"].values())
    for ramo in ("encontrado", "nao_encontrado"):
        e.bloco = e.passos
        e.i = 0
        e.selecionar_ramo(ramo)
        e.adicionar("set")
        assert len(p[ramo]) == 1
    with TemporaryDirectory() as pasta:
        arq = str(Path(pasta) / "fluxo.json")
        with (
            patch.object(QFileDialog, "getSaveFileName", return_value=(arq, "")),
            patch.object(e, "aviso") as aviso,
        ):
            e.salvar()
            assert not aviso.called
        with (
            patch.object(QFileDialog, "getOpenFileName", return_value=(arq, "")),
            patch.object(e, "aviso") as aviso,
        ):
            e.abrir()
            assert not aviso.called and e.passos == [p] and e.passos[0] is not p
    for tipo in NOMES:
        e.definir("Teste", [novo(tipo)])
        app.processEvents()
        assert e.cards[0].titulo == NOMES[tipo]
    print(
        "OK • interface, tamanhos de janela, busca, modo de teste, exemplo, edição e propriedades"
    )
    app.quit()


if __name__ == "__main__":
    teste()
