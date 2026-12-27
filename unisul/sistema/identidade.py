"""Identidade das janelas e atalhos, independente da pasta de dados compartilhada."""

import sys
from unisul.caminhos import RAIZ


def identificar_janela(produto):
    if sys.platform == "win32":
        import ctypes

        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
            f"Unisul.RPA.{produto}"
        )


def configurar_janela(app, produto):
    from unisul.studio.estilo import icone

    app.setApplicationName("Unisul RPA")
    app.setApplicationDisplayName("Unisul " + produto)
    app.setDesktopFileName("unisul-" + produto.lower())
    app.setWindowIcon(icone("robot" if produto == "Robot" else "logo"))


def comando_robot():
    exe = RAIZ / "Unisul.Robot.exe"
    if sys.platform == "win32" and exe.is_file():
        return [str(exe)]
    return [sys.executable, "-E", "-B", "-m", "unisul.robot"]
