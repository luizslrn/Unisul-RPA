"""Ensaio de diálogos e histórico com entradas fictícias, sem controlar outras janelas."""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from PySide6.QtCore import Qt, QSettings
from PySide6.QtWidgets import QApplication, QComboBox, QLineEdit, QFileDialog
from PySide6.QtTest import QTest
from unisul.motor.interacao import Pergunta, dialogo, MASCARA
from unisul.motor.fluxo import novo
from unisul.motor.executar import Execucao
from unisul.motor.tratamento import Interrupcao
from unisul.studio.editor import criar_app, Editor
from unisul.studio.historico import PainelHistorico
from unisul.dados.registros import ArquivoLogs
from testes.graficos.teste_tela import esperar


def aberta():
    return next(
        (
            w
            for w in QApplication.topLevelWidgets()
            if isinstance(w, Pergunta) and w.isVisible()
        ),
        None,
    )


def concluir(g):
    try:
        next(g)
    except StopIteration as exc:
        return exc.value
    raise AssertionError("Diálogo ainda aberto")


def dialogos():
    p = dict(
        novo("message"),
        texto="Confirmar {{filial}}?",
        titulo="Pedido",
        botoes="Sim / Não / Cancelar",
        cancelar="Continuar",
        frente=True,
    )
    for nome in ("Sim", "Não", "Cancelar", "Fechar"):
        g = dialogo(p, dict(filial="Matriz"))
        next(g)
        d = aberta()
        assert d.windowTitle() == "Pedido" and d.pergunta.text() == "Confirmar Matriz?"
        assert d.windowFlags() & Qt.WindowStaysOnTopHint
        if nome == "Fechar":
            d.close()
        else:
            QTest.mouseClick(d.botoes[nome], Qt.LeftButton)
        assert concluir(g)[0] == ("Cancelar" if nome == "Fechar" else nome)
    with patch("unisul.motor.interacao.monotonic", side_effect=[0, 0, 2]):
        g = dialogo(dict(p, fechar_s=1), dict(filial="A"))
        next(g)
        assert concluir(g)[0] == "Tempo esgotado"
    g = dialogo(
        dict(novo("input"), texto="Unidade?", entrada="Escolha", opcoes="A|B|C|D"), {}
    )
    next(g)
    d = aberta()
    assert isinstance(d.campo, QComboBox) and not d.botoes["OK"].isEnabled()
    d.campo.setCurrentIndex(3)
    d.botoes["OK"].click()
    assert concluir(g) == ("D", "OK")
    for t in ("input", "message"):
        g = dialogo(dict(novo(t), texto="Olá"), {})
        next(g)
        aberta().close()
        try:
            concluir(g)
        except Interrupcao:
            pass
        else:
            raise AssertionError("Fechar deveria interromper")
    g = dialogo(dict(novo("input"), texto="Nome", cancelar="Continuar"), {})
    next(g)
    aberta().campo.setText("não guardar")
    aberta().botoes["Cancelar"].click()
    assert concluir(g) == ("", "Cancelar")


def senha(base):
    p = [
        dict(novo("input"), texto="Entrada protegida", entrada="Senha", nome="s"),
        dict(novo("log"), texto="Resultado {{s}}"),
    ]
    job = Execucao(p, [{}])
    job.depurar({2})
    pausas = []
    job.pausa.connect(lambda n, f, valores: pausas.append(valores))
    next(job.fluxo)
    d = aberta()
    assert d.campo.echoMode() == QLineEdit.Password
    dado = "FICTICIO_417335"
    d.campo.setText(dado)
    d.botoes["OK"].click()
    while not pausas:
        next(job.fluxo)
    assert pausas[0][1]["s"] == MASCARA
    job.retomar()
    list(job.fluxo)
    job.finalizar(True, "Concluído")
    assert job.variaveis == {"s": MASCARA}
    assert dado not in repr(job.historico)
    assert job.historico.eventos[1].mensagem == "Resultado " + MASCARA
    arq = base / "senha.sqlite3"
    ArquivoLogs(arq).salvar("Teste", job.historico, True)
    assert dado.encode() not in arq.read_bytes()


def fluxo(base):
    e = Editor()
    e.confirmar = lambda *_: True
    avisos = []
    e.aviso = avisos.append
    e.show()
    e.exemplo_dialogos()
    painel = e.conteudo.itemAt(0).widget()
    assert isinstance(painel, PainelHistorico)
    assert not painel.guardar.isChecked()
    painel.guardar.click()
    for decisao in ("Sim", "Não"):
        e.executar()
        esperar(aberta, 9)
        d = aberta()
        assert len(d.radios) == 3 and not d.botoes["OK"].isEnabled()
        d.radios[2].click()
        d.botoes["OK"].click()
        esperar(lambda: aberta() and "Sim" in aberta().botoes)
        assert "Filial Sul" in aberta().pergunta.text()
        aberta().botoes[decisao].click()
        esperar(lambda: not e.ocupado)
        assert not avisos, avisos
        assert (
            e.resultados["filial"] == "Filial Sul"
            and e.resultados["decisao"] == decisao
        )
        assert any(
            x.nivel == ("Trace" if decisao == "Sim" else "Warn") for x in e.eventos
        )
    painel = e.conteudo.itemAt(0).widget()
    assert painel.execucoes.count() == 3
    painel.nivel.setCurrentText("Warn")
    painel.busca.setText("1042")
    assert len(painel.modelo.itens) == 1
    with patch.object(
        QFileDialog, "getSaveFileName", return_value=(str(base / "filtro.csv"), "")
    ):
        painel.csv.click()
    assert len((base / "filtro.csv").read_text(encoding="utf-8-sig").splitlines()) == 2
    painel.execucoes.setCurrentIndex(2)
    assert not painel.modelo.itens
    painel.apagar.click()
    assert painel.execucoes.count() == 2
    e.hide()


if __name__ == "__main__":
    app = criar_app()
    with (
        TemporaryDirectory() as tmp,
        patch("unisul.motor.executar.Entrada") as entrada,
        patch(
            "unisul.studio.historico.preferencias",
            return_value=QSettings(tmp + "/preferencias.ini", QSettings.IniFormat),
        ),
        patch(
            "unisul.dados.registros.caminho",
            return_value=Path(tmp) / "historico.sqlite",
        ),
    ):
        entrada.return_value.parar.return_value = False
        dialogos()
        senha(Path(tmp))
        fluxo(Path(tmp))
        print(
            "OK • diálogos, exemplo, duas decisões, senha, depuração, filtros, CSV e histórico local"
        )
