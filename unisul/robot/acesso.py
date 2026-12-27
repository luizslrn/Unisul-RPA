"""Reparo opcional da pasta do próprio perfil no Windows, sem elevação automática."""

import re
import stat
import subprocess
import sys
from pathlib import Path

from PySide6.QtCore import QStandardPaths

from .local import pasta_robot


def pasta_validada():
    if sys.platform != "win32":
        raise OSError("Recurso disponível somente no Windows.")
    base = Path(QStandardPaths.writableLocation(QStandardPaths.GenericDataLocation))
    raiz = pasta_robot()
    if not base.is_absolute() or raiz != base / "Unisul RPA" / "Robot":
        raise OSError("O caminho do Robot não corresponde ao perfil atual.")
    for local in (raiz.parent, raiz):
        info = local.lstat()
        if (
            not stat.S_ISDIR(info.st_mode)
            or getattr(info, "st_file_attributes", 0)
            & stat.FILE_ATTRIBUTE_REPARSE_POINT
        ):
            raise OSError("Não é possível reparar atalhos ou pastas redirecionadas.")
    return raiz


def utilitario(nome, *args):
    from ctypes import create_unicode_buffer, windll

    pasta = create_unicode_buffer(32768)
    tamanho = windll.kernel32.GetSystemDirectoryW(pasta, len(pasta))
    if not 0 < tamanho < len(pasta):
        raise OSError("Pasta de sistema não encontrada.")
    try:
        return subprocess.run(
            [str(Path(pasta.value) / nome), *args],
            timeout=15,
            creationflags=subprocess.CREATE_NO_WINDOW,
            capture_output=True,
            check=True,
        ).stdout
    except subprocess.SubprocessError as erro:
        raise OSError(
            "O Windows não concluiu o reparo. Verifique as permissões da pasta com o responsável pelo computador."
        ) from erro


def reparar():
    """Apenas após consentimento. Não redefine permissões nem toca em outras contas."""
    raiz = pasta_validada()
    conta = utilitario("whoami.exe", "/user", "/fo", "csv", "/nh")
    sid = re.search(rb'"(S-1-[0-9-]+)"\s*$', conta)
    if not sid:
        raise OSError("Não foi possível identificar a conta atual do Windows.")
    usuario = "*" + sid[1].decode("ascii")
    # A pasta antiga pode ter sido criada por um processo elevado com ACL protegida.
    # Concede Modificar para esta conta na pasta e nos arquivos herdáveis, sem /T.
    utilitario("icacls.exe", str(raiz), "/grant", usuario + ":(OI)M", "/L")
