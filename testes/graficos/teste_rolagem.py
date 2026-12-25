"""Teste com roda real em duas áreas independentes. Use uma sessão X11 isolada."""

import sys

from PySide6.QtCore import QRect, Qt
from PySide6.QtWidgets import QScrollArea, QPushButton, QWidget, QHBoxLayout, QComboBox
from PySide6.QtTest import QTest

from unisul.motor.executar import Execucao
from unisul.motor.fluxo import novo
from unisul.sistema.inteligente import PERFIS, recorte
from unisul.sistema.rolagem import nova_busca, POSICOES
from unisul.sistema.tela import captura
from testes.graficos.teste_tela import esperar
from unisul.studio.editor import criar_app, Editor


def ensaio():
    app = criar_app()
    app.setQuitOnLastWindowClosed(False)
    tela = QWidget()
    layout = QHBoxLayout(tela)
    tela.setFixedSize(760, 444)
    tela.move(80, 100)
    cliques = []

    def painel():
        lista = QScrollArea()
        conteudo = QWidget()
        conteudo.resize(308, 1900)
        lista.setWidget(conteudo)
        layout.addWidget(lista)
        for i in range(21):
            b = QPushButton("Recife" if i == 14 else f"Cidade {i + 1}", conteudo)
            b.setStyleSheet(
                "font-size:22px;color:black;background:white;border:1px solid gray;"
            )
            b.setGeometry(25, i * 86, 246, 62)
            b.clicked.connect(lambda _, i=i: cliques.append((lista, i)))
            if i == 14:
                alvo = b
        return lista, alvo

    lista, b = painel()
    outra, _ = painel()
    tela.show()
    tela.activateWindow()
    QTest.qWait(550)
    barra = lista.verticalScrollBar()
    area = lista.viewport()
    caixa = QRect(area.mapToGlobal(area.rect().topLeft()), area.size())
    pos = caixa.center()

    def rodar(p, ok=True):
        job = Execucao([p], [{}])
        fim = []
        job.fim.connect(lambda sucesso, msg: fim.append((sucesso, msg)))
        job.iniciar(0)
        esperar(lambda: fim, 35)
        QTest.qWait(250)
        print(fim, job.historico, flush=True)
        assert fim[0][0] == ok and outra.verticalScrollBar().value() == 0
        return fim[0][1]

    e = Editor()
    e.definir("Ensaio", [novo("scroll")])
    e.show()
    e.activateWindow()
    QTest.qWait(450)
    onde = next(
        c
        for c in e.direita.findChildren(QComboBox)
        if c.accessibleName() == "Onde rolar"
    )
    onde.setCurrentText("Ponto indicado")
    e.selecionar("onde_rolar")
    esperar(lambda: hasattr(e, "seletor") and e.seletor.isVisible(), 6)
    QTest.mouseClick(e.seletor, Qt.LeftButton, pos=pos)
    QTest.qWait(300)
    p = e.passos[0]
    assert p["ponto"] == list(pos.toTuple())
    e.hide()
    QTest.qWait(400)
    rodar(p)
    assert barra.value() > 0 and not cliques
    rodar(dict(p, direcao="Para cima"))
    assert barra.value() == 0 and not cliques

    barra.setValue(1080)
    QTest.qWait(280)
    ret = QRect(b.mapToGlobal(b.rect().topLeft()), b.size()).adjusted(12, 6, -12, -6)
    foto = recorte(captura(ret.getRect()))
    barra.setValue(0)
    QTest.qWait(250)
    busca = dict(nova_busca(), onde=POSICOES[2], ponto=p["ponto"], intervalo=0.2)
    alvo = dict(
        novo("smart"),
        perfil=PERFIS[2],
        area=list(caixa.getRect()),
        imagem=foto,
        busca=busca,
    )
    rodar(alvo)
    assert cliques == [(lista, 14)]
    rodar(alvo)
    assert cliques == [(lista, 14)] * 2
    barra.setValue(600)
    QTest.qWait(300)
    rodar(
        dict(
            novo("ocr"), area=alvo["area"], texto="Recife", busca=dict(busca, limite=30)
        )
    )
    assert cliques == [(lista, 14)] * 3
    msg = rodar(
        dict(alvo, imagem=None, texto="Inexistente", busca=dict(busca, limite=1)), False
    )
    assert "Tempo limite" in msg and len(cliques) == 3
    tela.close()


if __name__ == "__main__":
    if sys.argv[1:] != ["--sessao-isolada"]:
        sys.exit("Use --sessao-isolada somente em um desktop X11 de teste.")
    ensaio()
