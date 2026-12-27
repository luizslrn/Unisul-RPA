"""Ponto de entrada dos dois processos gráficos do instalador Windows."""

import ctypes
import os
from pathlib import Path
import sys
import traceback


def iniciar(produto, python, base, modo):
    from unisul.sistema.preparacao import ambiente_local

    os.environ.pop("__PYVENV_LAUNCHER__", None)
    if not ambiente_local() or Path(sys.executable) != Path(python):
        raise RuntimeError(f"Ambiente incorreto: {sys.executable}, {sys.prefix}")
    # O executável real é o host. Multiprocessing e outros filhos precisam do Python.
    sys._base_executable = base
    sys.argv[:] = [f"Unisul.{produto}.exe"]
    if modo == "teste":
        from testes.graficos.teste_nativo import verificar

        return verificar(produto)
    if produto == "Robot":
        from unisul.robot.painel import iniciar as painel

        return painel(modo == "login")
    from unisul.studio.editor import main

    return main()


if __name__ == "__main__":
    produto, python, base, modo = sys.argv[1:]
    pasta = Path(os.environ["LOCALAPPDATA"]) / "Unisul RPA" / "Logs"
    log = pasta / f"{produto}-inicio.log"
    sys.stdout = open(os.devnull, "w", encoding="utf-8")
    sys.stderr = log.open("a", encoding="utf-8", errors="replace")
    try:
        sys.exit(iniciar(produto, python, base, modo))
    except Exception:
        traceback.print_exc()
        sys.stderr.flush()
        if modo == "abrir":
            ctypes.windll.user32.MessageBoxW(
                None,
                f"Falha ao abrir o programa. Consulte o diagnóstico em\n{log}",
                "Unisul " + produto,
                16,
            )
        sys.exit(1)
