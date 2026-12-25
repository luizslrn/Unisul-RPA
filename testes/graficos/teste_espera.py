"""Ensaio real X11 em uma janela GTK descartável, sem clicar em outros programas."""

import json
import sys
from pathlib import Path
from subprocess import Popen


def ensaio():
    from PySide6.QtTest import QTest
    from unisul.sistema.drivers import LinuxDriver
    from unisul.motor.executar import Execucao
    from PySide6.QtCore import Qt, QRect
    from unisul.sistema.inteligente import janela
    from testes.graficos.teste_tela import esperar
    from unisul.studio.editor import criar_app, Editor

    app = criar_app()
    app.setQuitOnLastWindowClosed(False)
    passos = json.loads(
        (Path(__file__).resolve().parents[2] / "exemplos" / "espera.json").read_text(
            encoding="utf8"
        )
    )["passos"]

    def rodar(esperado):
        job = Execucao(passos, [{}])
        fim = []
        job.fim.connect(lambda ok, m: fim.append((ok, m)))
        job.iniciar(0)
        esperar(lambda: fim, 13)
        assert fim[0][0] and job.variaveis["resultado"] == esperado, (
            fim,
            job.historico,
        )
        print("OK", esperado, job.historico[0], flush=True)

    with Popen(
        [
            "/usr/bin/python3",
            "-I",
            str(Path(__file__).with_name("teste_inteligente.py")),
            "--alvo",
        ]
    ) as proc:
        try:
            QTest.qWait(1300)
            assert janela()[1] == proc.pid
            no = passos[0]
            st = LinuxDriver().inspect_element(no["target"]["linux"])
            assert st.found and st.visible and st.enabled, st
            e = Editor()
            e.novo()
            e.adicionar("wait_element")
            avisos = []
            e.aviso = lambda m: avisos.append(str(m))
            e.show()
            e.activateWindow()
            QTest.qWait(500)
            e.indicar_controle()
            esperar(
                lambda: avisos or (hasattr(e, "seletor") and e.seletor.isVisible()), 12
            )
            assert not avisos, avisos
            QTest.mouseClick(e.seletor, Qt.LeftButton, pos=QRect(*st.rect).center())
            QTest.qWait(350)
            alvo = e.passos[0]["target"]
            assert alvo["linux"]["name"] == "Editar" and alvo["fallback_image"], avisos
            e.hide()
            QTest.qWait(500)
            assert janela()[1] == proc.pid
            rodar("Pronto")
            no["target"] = alvo
            alvo["linux"]["name"] = "Ausente"
            no["options"]["timeout_ms"] = 4000
            rodar("Pronto")  # OpenCV
            no["options"].update(condition="vanish", timeout_ms=1400)
            rodar("Tempo esgotado")  # Ainda está na tela
            del alvo["fallback_image"]
            rodar("Pronto")
        finally:
            proc.terminate()


if __name__ == "__main__" and sys.argv[1:] == ["--sessao-isolada"]:
    ensaio()
