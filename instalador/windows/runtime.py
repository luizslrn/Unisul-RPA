"""Consulta o CPython que o iniciador portátil validou, sem adivinhar sua versão."""

import ctypes
import os
from pathlib import Path
import sys

buffer = ctypes.create_unicode_buffer(32768)
n = ctypes.windll.kernel32.GetModuleFileNameW(
    ctypes.c_void_p(sys.dllhandle), buffer, len(buffer)
)
if not 0 < n < len(buffer) or sys.base_prefix == sys.prefix:
    raise RuntimeError("Não foi possível localizar o Python da instalação.")
dados = "\n".join((sys.executable, buffer.value, sys._base_executable))
Path(os.environ["UNISUL_RUNTIME_INFO"]).write_bytes(dados.encode("utf-16-le"))
