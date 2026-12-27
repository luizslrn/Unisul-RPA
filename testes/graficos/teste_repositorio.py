"""Ensaio do gerenciador sem contato com páginas ou planilhas externas."""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from PySide6.QtWidgets import QFileDialog, QMessageBox
from unisul.studio.editor import criar_app, Editor
from unisul.studio.repositorio import Identidade, Repositorio, pasta
from unisul.studio.elementos import vinculos, definicoes
from unisul.studio.inspetor import vincular as recapturar
from unisul.motor.fluxo import novo, validar


def teste():
    app = criar_app()
    e = Editor()
    e.show()
    e.definir("Novo", [])
    r = Repositorio(e)
    r.show()
    app.processEvents()
    assert not r.el and r.vazio.isVisible()
    d = Identidade(r, e)
    d.nome.setText("codigo")
    d.grupos[0].setCurrentText("ERP")
    d.grupos[1].setCurrentText("Compras")
    d.salvar()
    assert d.resultado is e.passos[0] and pasta(e.passos[0]) == ("ERP", "Compras")
    r.reject()
    e.adicionar("fill")
    r = Repositorio(e)
    r.associar()
    assert e.passos[1]["ref"] == "codigo"
    e.escolher(0)
    with patch.object(e, "aviso") as aviso:
        e.excluir()
        aviso.assert_called_once()
    assert len(e.passos) == 2
    e.definir("Vazio", [])
    e.exemplo_web()
    r = Repositorio(e)
    r.show()
    app.processEvents()
    r.busca.setText("iniciar")
    assert r.el["nome"] == "iniciar" and len(r.links) == 3
    assert r.arvore.topLevelItem(0).text(0) == "RPA Challenge"
    r.busca.setText("xyz_inexistente")
    assert r.el is None and not r.vincular.isEnabled()
    r.busca.setText("labelFirstName")
    assert r.el["nome"] == "nome"
    d = Identidade(r, e, r.el)
    d.nome.setText("primeiro_nome")
    d.salvar()
    assert len([u for u in vinculos(e.passos) if u.nome == "primeiro_nome"]) == 3
    r.atualizar(alvo=d.resultado)
    r.visitar(r.lista.item(0))
    assert r.destino[0] is r.links[0].passo
    e.historico_edicao.navegar()
    assert any(u.nome == "nome" for u in vinculos(e.passos))
    e.historico_edicao.navegar(True)
    alvo = next(p for p in definicoes(e.passos) if p["nome"] == "primeiro_nome")
    recapturar(
        e,
        alvo,
        [
            dict(
                novo("element"),
                nome="primeiro_nome",
                origem="CSS",
                seletor="#novo",
                alternativas=[],
            )
        ],
    )
    assert pasta(alvo) == ("RPA Challenge", "Formulário")
    assert len([u for u in vinculos(e.passos) if u.nome == alvo["nome"]]) == 3
    validar(e.passos)
    with TemporaryDirectory() as tmp:
        nome = str(Path(tmp) / "teste.json")
        with patch.object(QFileDialog, "getSaveFileName", return_value=(nome, "")):
            e.salvar()
        with patch.object(QFileDialog, "getOpenFileName", return_value=(nome, "")):
            with patch.object(QMessageBox, "question", return_value=QMessageBox.Yes):
                e.abrir()
        novo_alvo = next(
            p for p in definicoes(e.passos) if p["nome"] == "primeiro_nome"
        )
        assert pasta(novo_alvo) == pasta(alvo) and novo_alvo["seletor"] == "#novo"
    e.hide()
    app.processEvents()
    print("OK • cadastro, busca, uso, renomeação, desfazer, recaptura e persistência")


if __name__ == "__main__":
    teste()
