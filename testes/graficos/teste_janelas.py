"""Teste com uma janela externa descartável, apenas em X11 isolado."""

import subprocess
import sys

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QLabel, QVBoxLayout, QWidget

from unisul.motor.executar import Execucao
from unisul.motor.fluxo import novo
from testes.graficos.teste_tela import esperar

TITULO = "Unisul RPA - Ensaio de janela"


def alvo():
    app = QApplication([])
    w = QWidget()
    w.setWindowTitle(TITULO)
    w.resize(560, 240)
    w.setStyleSheet("background:white;color:#162537;font-size:28px")
    l = QVBoxLayout(w)
    tag = QLabel("Carregando")
    l.addWidget(tag)
    w.show()
    QTimer.singleShot(2800, lambda: tag.setText("Cadastro liberado"))
    QTimer.singleShot(50000, app.quit)
    app.exec()


def teste():
    app = QApplication([])
    proc = subprocess.Popen(
        [sys.executable, "-m", "testes.graficos.teste_janelas", "--alvo"]
    )
    try:

        def janela(acao):
            return dict(novo("window"), texto=TITULO, exato=True, acao=acao, segundos=6)

        passos = [
            janela("Aguardar"),
            janela("Ativar"),
            dict(novo("until"), texto="Cadastro liberado", segundos=10),
            dict(novo("exists"), texto="Cadastro liberado"),
            dict(novo("exists"), texto="LoremIpsum", nome="ausente"),
            dict(
                novo("until"),
                texto="AlgoAusente",
                parar=False,
                segundos=1.5,
                nome="limite",
            ),
            dict(
                novo("if"),
                texto="{{limite}}",
                senao=[dict(novo("set"), nome="ramo", texto="fallback")],
            ),
            janela("Maximizar"),
            janela("Minimizar"),
            janela("Restaurar"),
            janela("Fechar"),
        ]
        j = Execucao(passos, [{}])
        resultado = []
        j.fim.connect(lambda ok, msg: resultado.append((ok, msg)))
        j.progresso.connect(lambda msg: print(msg, flush=True))
        j.iniciar(0.1)
        esperar(lambda: resultado, 45)
        print(resultado, j.variaveis, flush=True)
        assert resultado[0][0], resultado
        assert j.variaveis == dict(
            encontrado="sim", existe="sim", ausente="não", limite="não", ramo="fallback"
        )
        assert proc.wait(4) == 0
        app.quit()
    finally:
        if proc.poll() is None:
            proc.terminate()
            proc.wait(5)


if __name__ == "__main__":
    if sys.argv[1:] == ["--alvo"]:
        alvo()
    elif sys.argv[1:] == ["--sessao-isolada"] and sys.platform == "linux":
        teste()
    else:
        print("Execute com --sessao-isolada em uma sessão X11 exclusiva para testes.")
