"""Preferência de abertura do painel na sessão do usuário, desligada por padrão."""

import subprocess
import sys
from pathlib import Path

from PySide6.QtCore import QSettings, QStandardPaths

from unisul.caminhos import RAIZ


def comando():
    if sys.platform.startswith("linux") and (RAIZ / ".instalacao-deb").exists():
        return ["/usr/bin/unisul-rpa", "--robot-login"]
    if sys.platform == "win32" and (RAIZ / "Unisul.Robot.exe").is_file():
        return [str(RAIZ / "Unisul.Robot.exe"), "--robot-login"]
    exe = Path(sys.executable).absolute()
    if sys.platform == "win32" and exe.with_name("pythonw.exe").is_file():
        exe = exe.with_name("pythonw.exe")
    return [str(exe), "-E", "-B", str(RAIZ / "unisul_rpa.py"), "--robot-login"]


def entrada(args):
    def citar(arg):
        if any(c in arg for c in "\r\n"):
            raise ValueError("Caminho inválido.")
        for c in ("\\", '"', "`", "$"):
            arg = arg.replace(c, "\\" + c)
        return '"' + arg.replace("%", "%%").replace("\\", "\\\\") + '"'

    return (
        "[Desktop Entry]\nType=Application\nName=Unisul Robot\nTerminal=false\nExec="
        + " ".join(map(citar, args))
        + "\n"
    )


def automatico(ativar=None):
    if sys.platform == "win32":
        config = QSettings(
            r"HKEY_CURRENT_USER\Software\Microsoft\Windows\CurrentVersion\Run",
            QSettings.NativeFormat,
        )
        nome = "Unisul Robot"
        valor = subprocess.list2cmdline(comando())
        atual = config.value(nome)
        if ativar is None:
            return atual == valor
        if ativar:
            config.setValue(nome, valor)
        elif atual == valor:
            config.remove(nome)
        config.sync()
        if config.status() != QSettings.NoError:
            raise OSError("Não foi possível alterar a inicialização no Windows.")
    else:
        pasta = (
            Path(QStandardPaths.writableLocation(QStandardPaths.ConfigLocation))
            / "autostart"
        )
        path = pasta / "Unisul-Robot.desktop"
        valor = entrada(comando())
        if ativar is None:
            return path.is_file() and path.read_text(encoding="utf-8") == valor
        if ativar:
            pasta.mkdir(exist_ok=True, parents=True)
            path.write_text(valor, encoding="utf-8")
        elif automatico():
            path.unlink()
