"""Ensaio funcional. Rode apenas numa sessão X11 isolada conforme o guia."""

import json
import sys
import tempfile
from pathlib import Path
from subprocess import Popen
from time import monotonic

from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QLineEdit, QPushButton, QWidget

from unisul.motor.executar import Execucao
from unisul.motor.fluxo import ler, novo
from unisul.sistema.tela import captura, detectar
from unisul.studio.editor import EXEMPLO, Editor, criar_app


def alvo(arquivo):
    app = criar_app()
    w = QWidget()
    w.setWindowTitle("Formulário externo")
    w.setFixedSize(560, 410)
    entrada = QLineEdit(w)
    entrada.setGeometry(30, 30, 470, 55)
    entrada.setText("apagar")
    botao = QPushButton("Cadastrar", w)
    botao.setStyleSheet(
        "font-size:23px; color:#151d30; background:white; border:1px solid #a3adc0"
    )
    botao.setGeometry(25, 136, 226, 62)
    w.move(125, 110)
    w.show()
    w.raise_()
    w.activateWindow()

    def enviar():
        arquivo.write_text(entrada.text())

    botao.clicked.connect(enviar)

    def mover():
        botao.move(267, 298)

    outro = QPushButton("Mover", w)
    outro.setGeometry(325, 220, 135, 52)
    outro.clicked.connect(mover)
    outro.show()

    def anunciar():
        geo = [
            tuple(t.mapToGlobal(t.rect().center()).toTuple())
            for t in [entrada, botao, outro]
        ]
        arquivo.with_suffix(".json").write_text(json.dumps(geo))

    from PySide6.QtCore import QTimer

    QTimer.singleShot(400, anunciar)
    app.exec()


def esperar(cond, limite=8):
    inicio = monotonic()
    while not cond():
        QTest.qWait(35)
        import time

        time.sleep(0.01)
        if monotonic() - inicio > limite:
            raise TimeoutError("Tempo excedido no ensaio")


def testar(arquivo):
    _app = criar_app()
    editor = Editor()
    editor.aviso = lambda msg: print("AVISO", msg, flush=True)
    esperar(arquivo.with_suffix(".json").exists)
    campo, botao, outro = json.loads(arquivo.with_suffix(".json").read_text())
    editor.novo()
    editor.show()
    QTest.qWait(300)
    editor.adicionar("click")
    editor.adicionar("ocr")
    QTest.mouseClick(editor.cards[0], Qt.LeftButton)
    assert editor.i == 0
    editor.selecionar("ponto")
    esperar(lambda: hasattr(editor, "seletor") and editor.seletor.isVisible())
    QTest.mouseClick(editor.seletor, Qt.LeftButton, pos=QPoint(*campo))
    assert editor.passos[0]["ponto"] == campo
    QTest.qWait(400)
    editor.escolher(1)
    editor.selecionar("texto")
    QTest.qWait(620)
    sel = editor.seletor
    assert sel.isVisible()
    ini = QPoint(*botao) - QPoint(85, 23)
    fim = QPoint(*botao) + QPoint(85, 23)
    QTest.mousePress(sel, Qt.LeftButton, pos=ini)
    QTest.mouseMove(sel, fim)
    QTest.mouseRelease(sel, Qt.LeftButton, pos=fim)
    esperar(lambda: not editor.ocupado)
    assert editor.passos[1]["texto"] == "Cadastrar", editor.passos
    print("OK • seleção de ponto e leitura de texto por arraste", flush=True)
    editor.hide()
    QTest.qWait(450)
    pos, conf = detectar(captura(), "Cadastrar")
    print("Antes de mover", pos, conf, flush=True)
    assert (pos.center() - QPoint(*botao)).manhattanLength() < 15
    passos = [
        editor.passos[0],
        novo("select"),
        dict(novo("fill"), texto="{{Cidade}}", substituir=False),
        dict(novo("click"), ponto=outro),
        dict(novo("wait"), segundos=0.2),
        editor.passos[1],
    ]
    job = Execucao(passos, ler(EXEMPLO)[:1])
    retorno = []
    job.fim.connect(lambda ok, msg: retorno.append((ok, msg)))
    job.iniciar(0.1)
    esperar(lambda: retorno, 20)
    assert retorno[0][0], retorno
    assert arquivo.read_text() == "São Paulo"
    pos2, conf = detectar(captura(), "Cadastrar")
    print("Depois de mover", pos2, conf, flush=True)
    assert (pos2.center() - pos.center()).manhattanLength() > 300
    print("OK • clique por OCR após deslocamento e texto em outro processo", flush=True)
    from Xlib import XK, X, display
    from Xlib.ext.xtest import fake_input

    d = display.Display()
    esc = d.keysym_to_keycode(XK.string_to_keysym("Escape"))
    job = Execucao([dict(novo("wait"), segundos=5)], [{}])
    retorno.clear()
    job.fim.connect(lambda ok, msg: retorno.append((ok, msg)))
    job.iniciar(0.1)
    QTest.qWait(300)
    fake_input(d, X.KeyPress, esc)
    d.sync()
    try:
        esperar(lambda: retorno, 1)
        assert not retorno[0][0] and "Esc" in retorno[0][1]
    finally:
        fake_input(d, X.KeyRelease, esc)
        d.sync()
        d.close()
    print("OK • parada com Esc", flush=True)


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--alvo":
        alvo(Path(sys.argv[2]))
    elif sys.argv[1:] == ["--sessao-isolada"] and sys.platform == "linux":
        with tempfile.TemporaryDirectory() as pasta:
            arquivo = Path(pasta) / "saida.txt"
            proc = Popen(
                [
                    sys.executable,
                    "-m",
                    "testes.graficos.teste_tela",
                    "--alvo",
                    str(arquivo),
                ]
            )
            try:
                testar(arquivo)
            finally:
                proc.terminate()
                proc.wait()
    else:
        print("Use --sessao-isolada somente em uma sessão gráfica X11 de teste a 100%.")
