"""Ensaio de cliques reais. Use uma sessão X11 isolada com GTK3 e AT-SPI."""

import sys
from subprocess import Popen


def janela_gtk():
    import gi

    gi.require_version("Gtk", "3.0")
    from gi.repository import Gtk

    w = Gtk.Window(title="Controles de teste")
    w.set_default_size(580, 340)
    v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
    for nome in ("Alpha", "Beta"):
        linha = Gtk.Box()
        linha.pack_start(Gtk.Label(label=nome), True, True, 20)
        b = Gtk.Button(label="Editar")
        b.connect("clicked", lambda b: b.set_label("Selecionado"))
        linha.pack_start(b, True, True, 20)
        v.pack_start(linha, True, True, 16)
    w.add(v)
    w.show_all()
    w.present()
    Gtk.main()


def ensaio():
    from PySide6.QtCore import QRect, Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QWidget, QPushButton, QComboBox
    from unisul.motor.executar import Execucao
    from unisul.sistema.inteligente import estrutura, janela, novo_alvo, PERFIS, recorte
    from unisul.sistema.tela import captura
    from testes.graficos.teste_tela import esperar
    from unisul.studio.editor import Editor, criar_app

    app = criar_app()
    app.setQuitOnLastWindowClosed(False)

    def rodar(p, resultado, ok=True):
        job = Execucao([p], [{}])
        fim = []
        job.fim.connect(lambda ok, m: fim.append((ok, m)))
        job.iniciar(0)
        esperar(lambda: fim, 15)
        assert fim[0][0] == ok and resultado in str((job.historico, fim)), (
            job.historico,
            fim,
        )
        QTest.qWait(300)
        print("OK", resultado, flush=True)

    def controles(texto):
        return sorted(
            [
                QRect(*i["caixa"])
                for i in estrutura(janela())["itens"]
                if i["texto"] == texto
            ],
            key=lambda r: r.y(),
        )

    with Popen(["/usr/bin/python3", "-I", __file__, "--alvo"]) as proc:
        try:
            QTest.qWait(1800)
            assert janela()[1] == proc.pid
            primeiro, segundo = controles("Editar")
            e = Editor()
            e.novo()
            e.adicionar("smart")
            e.show()
            e.activateWindow()
            avisos = []
            previas = []
            e.aviso = lambda m: avisos.append(str(m))
            e.dialogo = lambda titulo, w: previas.append(titulo)
            QTest.qWait(550)
            e.indicar_controle()
            esperar(
                lambda: avisos or (hasattr(e, "seletor") and e.seletor.isVisible()), 12
            )
            assert not avisos, avisos
            QTest.mouseClick(e.seletor, Qt.LeftButton, pos=segundo.center())
            QTest.qWait(400)
            p = e.passos[0]
            assert p["texto"] == "Editar" and p["papel"], (p, avisos)
            e.atualizar_campo("ancora", "Beta")
            e.testar_inteligente()
            esperar(lambda: avisos or previas, 12)
            assert previas and "Estrito" in previas[0], (avisos, previas)
            e.hide()
            QTest.qWait(500)
            assert janela()[1] == proc.pid and len(controles("Editar")) == 2
            rodar(dict(p, ancora=""), "Mais de um alvo", False)
            assert len(controles("Editar")) == 2
            rodar(p, "Estrito")
            assert controles("Selecionado")[0].center().y() == segundo.center().y()
            assert controles("Editar")[0].center().y() == primeiro.center().y()
            rodar(dict(p, texto="Selecionado.", aproximar=True), "Aproximado")
        finally:
            proc.terminate()

    w = QWidget()
    w.setFixedSize(580, 390)
    w.move(90, 90)
    b = QPushButton("Cadastrar", w)
    b.setStyleSheet(
        "font-size:23px; color:black; background:white; border:1px solid black"
    )
    b.setGeometry(30, 30, 226, 62)
    cliques = []
    b.clicked.connect(lambda: cliques.append(1))
    w.show()
    w.activateWindow()
    QTest.qWait(600)

    def caixa():
        return list(
            QRect(b.mapToGlobal(b.rect().topLeft()), b.size())
            .adjusted(10, 6, -10, -6)
            .getRect()
        )

    imagem = recorte(captura(caixa()))
    e.definir("Teste por recorte", [novo_alvo()])
    e.voltar()
    QTest.qWait(400)
    combo = next(
        c for c in e.direita.findChildren(QComboBox) if c.findText(PERFIS[2]) >= 0
    )
    combo.setCurrentText(PERFIS[2])
    QTest.qWait(250)
    e.selecionar("imagem")
    QTest.qWait(730)
    sel = e.seletor
    ret = QRect(*caixa())
    QTest.mousePress(sel, Qt.LeftButton, pos=ret.topLeft())
    QTest.mouseMove(sel, ret.bottomRight())
    QTest.mouseRelease(sel, Qt.LeftButton, pos=ret.bottomRight())
    QTest.qWait(300)
    p = e.passos[0]
    assert p["perfil"] == PERFIS[2] and p["imagem"] == imagem, avisos
    e.hide()
    QTest.qWait(350)
    b.move(290, 240)
    QTest.qWait(400)
    rodar(p, "Imagem")
    assert len(cliques) == 1
    rodar(dict(p, imagem=None, area=caixa(), texto="Cadastrar"), "OCR")
    assert len(cliques) == 2
    w.close()


if __name__ == "__main__":
    if sys.argv[1:] == ["--alvo"]:
        janela_gtk()
    elif sys.argv[1:] == ["--sessao-isolada"]:
        ensaio()
    else:
        sys.exit("Use --sessao-isolada somente em um desktop X11 dedicado ao teste.")
