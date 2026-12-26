"""Seleção visual, edição atômica e navegação sem controlar o desktop."""

from copy import deepcopy
from unittest.mock import patch
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QPushButton, QComboBox
from unisul.motor.fluxo import novo, validar
from unisul.studio.blocos import Acao
from unisul.studio.editor import criar_app, Editor


def ensaio(e):
    def clicar(n, mod=Qt.NoModifier):
        QTest.mouseClick(e.cards[n], Qt.LeftButton, mod)
        QTest.qWait(20)

    def tecla(k, mod=Qt.ControlModifier):
        QTest.keyClick(e.marcado, k, mod)
        QTest.qWait(20)

    def tempos():
        return [p["segundos"] for p in e.passos]

    e.definir("Seleção", [dict(novo("wait"), segundos=i) for i in range(1, 6)])
    clicar(1)
    clicar(3, Qt.ControlModifier)
    assert len(e.selecao) == 2 and not e.sujo
    assert e.cards[1].selecionar_destino() is e and len(e.selecao) == 2
    assert any(a.text() == "Excluir seleção" for a in e.menu_passo.actions())
    tecla(Qt.Key_Delete, Qt.NoModifier)
    assert tempos() == [1, 3, 5]
    tecla(Qt.Key_Z)
    assert tempos() == [1, 2, 3, 4, 5]
    tecla(Qt.Key_Y)
    assert tempos() == [1, 3, 5]
    tecla(Qt.Key_Z)
    clicar(3)
    clicar(1, Qt.ShiftModifier)
    assert len(e.selecao) == 3
    clicar(2, Qt.ControlModifier)
    assert len(e.selecao) == 2
    tecla(Qt.Key_C)
    tecla(Qt.Key_D)
    assert tempos() == [1, 2, 2, 3, 4, 4, 5]
    tecla(Qt.Key_Escape, Qt.NoModifier)
    assert len(e.selecao) == 1
    clicar(6)
    tecla(Qt.Key_V)
    assert tempos() == [1, 2, 2, 3, 4, 4, 5, 2, 4]
    tecla(Qt.Key_A)
    assert len(e.selecao) == 9
    tecla(Qt.Key_Delete, Qt.NoModifier)
    assert not e.passos
    tecla(Qt.Key_Z)
    assert len(e.passos) == 9
    print(
        "OK • Ctrl, Shift, Ctrl+A, Esc, copiar, duplicar, colar, Delete, desfazer e refazer"
    )

    p = dict(novo("if"), entao=[novo("wait"), novo("key")], senao=[novo("wait")])
    e.definir("Ramos", [p, novo("wait")])
    antes = deepcopy(e.passos)
    clicar(1)
    clicar(3, Qt.ControlModifier)
    e.excluir()
    assert len(p["entao"]) == 1 and not p["senao"]
    e.historico_edicao.navegar()
    assert antes == e.passos
    clicar(0)
    clicar(1, Qt.ControlModifier)
    assert len(e.raizes_selecao()) == 1
    with patch.object(e, "confirmar", return_value=False):
        e.excluir()
    assert e.passos == antes
    with patch.object(e, "confirmar", return_value=True):
        e.excluir()
    assert e.passos == [novo("wait")]
    e.historico_edicao.navegar()
    assert e.passos == antes
    print("OK • ações de ramos distintos e confirmação do bloco com seus filhos")

    def categoria():
        return next(
            b
            for b in e.esquerda.widget().findChildren(QPushButton)
            if b.text() == "Lógica"
        )

    def visivel():
        return next(
            b for b in e.esquerda.widget().findChildren(Acao) if b.origem == "each"
        ).isVisible()

    categoria().click()
    e.nova_aba()
    assert not e.selecao and categoria().isChecked() and not visivel()
    e.busca.setText("Para cada")
    assert visivel()
    e.busca.clear()
    assert not visivel()
    e.novo()
    assert not visivel()
    e.abas.setCurrentIndex(0)
    assert not visivel()
    categoria().click()
    assert visivel()
    print("OK • categorias recolhidas continuam assim em buscas, abas e novo fluxo")

    acoes = [
        dict(novo("element"), nome="nome", origem="CSS", seletor="#nome"),
        dict(novo("smart"), ref="nome"),
    ]
    e.definir(
        "Teste web",
        [dict(novo("browser"), url="https://example.invalid", passos=acoes)],
    )
    e.escolher(1, acoes)
    e.adicionar("fill")
    e.valor.setText("João")
    assert acoes[-1]["ref"] == "nome" and not acoes[-1]["clicar"]
    validar(e.passos)
    w = next(
        w
        for w in e.direita.widget().findChildren(QComboBox)
        if w.accessibleName() == "Elemento"
    )
    assert w.isVisible() and w.currentText() == "nome"
    e.atualizar_campo("entrada", "Colar")
    w.setCurrentText("")
    e.verificar_fluxo()
    assert e.problema is acoes[-1]
    print("OK • preenchimento web com referência e indicação do passo inválido")


if __name__ == "__main__":
    app = criar_app()
    e = Editor()
    e.show()
    QTest.qWait(100)
    ensaio(e)
    e.hide()
