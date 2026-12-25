"""Abertura de um executável local escolhido pelo usuário."""

import os
import sys
from pathlib import Path

from PySide6.QtCore import QProcess


def executavel(caminho):
    if not caminho:
        raise ValueError("Escolha o programa que deseja abrir.")
    if (
        not caminho.isprintable()
        or caminho.startswith(("//", "\\\\"))
        or not Path(caminho).is_absolute()
        or "{{" in caminho
    ):
        raise ValueError(
            "Escolha o caminho completo de um programa local, sem comandos ou variáveis."
        )
    arquivo = Path(caminho)
    if sys.platform == "win32" and arquivo.suffix.lower() != ".exe":
        raise ValueError("No Windows, selecione o arquivo .exe do programa.")
    if not arquivo.is_file():
        raise ValueError(
            f"Arquivo não encontrado. Selecione o programa novamente.\n{arquivo}"
        )
    if sys.platform != "win32" and (
        arquivo.suffix.lower() == ".desktop" or not os.access(arquivo, os.X_OK)
    ):
        raise ValueError(
            "Selecione um programa com permissão de execução. Atalhos .desktop não são suportados."
        )
    return arquivo


def abrir_programa(caminho):
    arquivo = executavel(caminho)
    proc = QProcess()
    proc.setProgram(str(arquivo))
    proc.setWorkingDirectory(str(arquivo.parent))
    # Sem shell, sem argumentos da planilha. O app continua aberto ao fim do fluxo.
    if not proc.startDetached():
        raise RuntimeError(f"Falha ao iniciar {arquivo.name}. {proc.errorString()}")
    return arquivo.name
