"""Teste funcional opcional da prévia. Execute em uma sessão isolada."""

import json
from pathlib import Path
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from functools import partial
from threading import Thread
import subprocess
import sys
from decimal import Decimal
from PySide6.QtWidgets import QLineEdit
from PySide6.QtTest import QTest
from unisul.studio.editor import criar_app
from unisul.motor.executar import Execucao
from unisul.motor.fluxo import novo
from testes.graficos.teste_tela import esperar

PASTA = Path(__file__).resolve().parents[2] / "exemplos/previa016"


def exemplo(nome):
    return json.loads((PASTA / (nome + ".json")).read_text(encoding="utf-8"))["passos"]


def rodar(passos):
    resultados = []
    e = Execucao(passos, [{}], pasta=PASTA)
    e.fim.connect(lambda ok, msg: resultados.append((ok, msg)))
    e.progresso.connect(print)
    e.iniciar(0)
    esperar(lambda: resultados, 50)
    assert resultados[0][0], resultados
    return e.variaveis


def escritorio():
    processo = subprocess.Popen(
        [sys.executable, "-m", "testes.graficos.teste_previa", "--alvo"]
    )
    try:
        QTest.qWait(1500)
        passos = [
            dict(novo("element"), nome="campo", texto="Valor de teste"),
            dict(
                novo("scope"),
                texto="Teste isolado 016",
                passos=[
                    dict(novo("fill"), ref="campo", texto="125,40", conferir=True),
                    dict(novo("get_text"), ref="campo", leitura="Valor", nome="total"),
                    dict(
                        novo("fill"),
                        ref="campo",
                        texto="ABC123",
                        entrada="Digitar",
                        conferir=True,
                    ),
                    dict(novo("check_value"), ref="campo", texto="ABC123"),
                ],
            ),
        ]
        assert rodar(passos)["total"] == "125,40"
    finally:
        processo.terminate()
        processo.wait()


def web():
    with ThreadingHTTPServer(
        ("127.0.0.1", 0), partial(SimpleHTTPRequestHandler, directory=str(PASTA))
    ) as servidor:
        Thread(target=servidor.serve_forever, daemon=True).start()
        try:
            passos = exemplo("web")
            passos[-1]["url"] = (
                f"http://127.0.0.1:{servidor.server_port}/formulario.html"
            )
            r = rodar(passos)
            assert r["mensagem"] == "Registrado" and r["valor"] == Decimal("125.40")
            assert r["unidade"] == "Sul" and r["linhas"] == [
                {"Filial": "Sul", "Total": "125,40"}
            ]
        finally:
            servidor.shutdown()


if __name__ == "__main__":
    app = criar_app()
    if "--alvo" in sys.argv:
        from PySide6.QtWidgets import QWidget

        w = QWidget()
        w.setWindowTitle("Teste isolado 016")
        campo = QLineEdit("antes", w)
        campo.setAccessibleName("Valor de teste")
        campo.setGeometry(30, 30, 420, 50)
        w.resize(480, 120)
        w.show()
        w.activateWindow()
        app.exec()
    elif "--sessao-isolada" in sys.argv:
        assert rodar(exemplo("soma"))["resumo"] == "Conferido • R$ 68,70"
        assert rodar(exemplo("arquivos"))["total"] == "192,35"
        if "--web" in sys.argv:
            web()
        escritorio()
        print("OK • prévia 0.16")
    else:
        sys.exit("Use somente com --sessao-isolada em uma sessão de teste.")
