"""Para agendamentos de tela, falha de verificação exige revisão humana."""

import os
import subprocess
import sys


def desbloqueada():
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes

        api = ctypes.WinDLL("user32", use_last_error=True)
        api.OpenInputDesktop.restype = wintypes.HANDLE
        api.GetUserObjectInformationW.argtypes = [
            wintypes.HANDLE,
            ctypes.c_int,
            ctypes.c_void_p,
            wintypes.DWORD,
            ctypes.POINTER(wintypes.DWORD),
        ]
        api.CloseDesktop.argtypes = [wintypes.HANDLE]
        h = api.OpenInputDesktop(0, False, 1)
        if not h:
            return False
        try:
            nome = ctypes.create_unicode_buffer(256)
            tamanho = wintypes.DWORD()
            return bool(
                api.GetUserObjectInformationW(
                    h, 2, nome, ctypes.sizeof(nome), ctypes.byref(tamanho)
                )
                and nome.value.lower() == "default"
                and api.GetForegroundWindow()
            )
        finally:
            api.CloseDesktop(h)
    if not os.getenv("DISPLAY") or os.getenv("XDG_SESSION_TYPE") == "wayland":
        return False
    try:
        saida = subprocess.check_output(
            [
                "loginctl",
                "show-session",
                os.getenv("XDG_SESSION_ID") or "self",
                "-p",
                "Active",
                "-p",
                "LockedHint",
                "-p",
                "Type",
            ],
            timeout=3,
            text=True,
            stderr=subprocess.DEVNULL,
        )
        return {"Active=yes", "LockedHint=no", "Type=x11"}.issubset(saida.splitlines())
    except (OSError, subprocess.SubprocessError):
        return False


def conferir(plano):
    if plano.tipos & {"input", "message"}:
        raise ValueError("O fluxo solicita interação. Execute manualmente no Robot.")
    if not desbloqueada():
        raise ValueError(
            "Não foi possível confirmar uma sessão de desktop ativa e desbloqueada."
        )
