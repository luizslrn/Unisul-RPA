"""Verificação do host Windows com a janela real e sem executar automações."""

import ctypes
from pathlib import Path
import sys

from PySide6.QtCore import QStandardPaths

from atualizar import sessao
from unisul.caminhos import RAIZ


def verificar(produto):
    shell = ctypes.windll.shell32
    kernel = ctypes.windll.kernel32
    atual = ctypes.create_unicode_buffer(32768)
    assert kernel.GetModuleFileNameW(None, atual, len(atual))
    assert Path(atual.value) == RAIZ / f"Unisul.{produto}.exe"
    assert not kernel.GetConsoleWindow()
    QStandardPaths.setTestModeEnabled(True)
    if produto == "Studio":
        from unisul.studio.editor import Editor, criar_app

        app = criar_app()
        janela = Editor()
    else:
        from unisul.robot.painel import Painel, Fila, criar_app

        app = criar_app()
        janela = Painel(Fila(":memory:"))
        janela.relogio.stop()
    trava = sessao(RAIZ)
    janela.show()
    app.processEvents()
    assert janela.isVisible()
    assert not janela.windowIcon().pixmap(32, 32).isNull()
    assert app.applicationName() == "Unisul RPA"
    assert app.desktopFileName() == "unisul-" + produto.lower()
    nome = ctypes.c_wchar_p()
    assert shell.GetCurrentProcessExplicitAppUserModelID(ctypes.byref(nome)) == 0
    assert nome.value == "Unisul.RPA." + produto
    ctypes.windll.ole32.CoTaskMemFree(nome)
    janela.hide()
    trava.unlock()
    print("OK", atual.value, sys.executable, file=sys.stderr)
    return 0
