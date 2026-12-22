"""Inspeção UI Automation em processo separado, sem ler o valor dos campos."""

import ctypes
import json
import os
import sys
from ctypes import wintypes as win
from pathlib import Path

# Identificadores estáveis de UI Automation, independentes do idioma do Windows.
PAPEIS = {
    50000: "button",
    50001: "calendar",
    50002: "check box",
    50003: "combo box",
    50004: "entry",
    50005: "link",
    50006: "image",
    50007: "list item",
    50008: "list",
    50009: "menu",
    50010: "menu bar",
    50011: "menu item",
    50012: "progress bar",
    50013: "radio button",
    50014: "scroll bar",
    50015: "slider",
    50016: "spin button",
    50017: "status bar",
    50018: "page tab list",
    50019: "page tab",
    50020: "text",
    50021: "tool bar",
    50022: "tool tip",
    50023: "tree",
    50024: "tree item",
    50025: "custom",
    50026: "group",
    50027: "thumb",
    50028: "data grid",
    50029: "data item",
    50030: "document",
    50031: "split button",
    50032: "window",
    50033: "pane",
    50034: "header",
    50035: "header item",
    50036: "table",
    50037: "title bar",
    50038: "separator",
    50039: "semantic zoom",
    50040: "app bar",
}


def coletar(uia, hwnd, pid):
    raiz = uia.ElementFromHandle(hwnd)
    if not raiz or raiz.CurrentProcessId != pid:
        raise ValueError("Janela diferente da esperada.")
    # Busca em lote para evitar uma chamada entre processos por atributo.
    cache = uia.CreateCacheRequest()
    # BoundingRectangle, ControlType, Name, IsEnabled, AutomationId, IsPassword, IsOffscreen.
    for prop in (30001, 30003, 30005, 30010, 30011, 30019, 30022):
        cache.AddProperty(prop)
    elementos = raiz.FindAllBuildCache(
        4, uia.ControlViewCondition, cache
    )  # Descendants
    total = elementos.Length
    if total > 2500:
        return {"erro": "Árvore muito grande. Use a opção Visual (RDP)."}
    itens = []
    for i in range(total):
        el = elementos.GetElement(i)
        if el.CachedIsPassword or el.CachedIsOffscreen:
            continue
        nome, ident = el.CachedName or "", el.CachedAutomationId or ""
        if not (nome or ident):
            continue
        r = el.CachedBoundingRectangle
        if r.right <= r.left or r.bottom <= r.top:
            continue
        tipo = el.CachedControlType
        itens.append(
            dict(
                texto=nome,
                identificador=ident,
                papel=PAPEIS.get(tipo, f"uia-{tipo}"),
                caixa=[r.left, r.top, r.right - r.left, r.bottom - r.top],
                ativo=bool(el.CachedIsEnabled),
            )
        )
    return itens


def aplicativo(pid):
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.OpenProcess.argtypes = (win.DWORD, win.BOOL, win.DWORD)
    k.OpenProcess.restype = win.HANDLE
    k.QueryFullProcessImageNameW.argtypes = (
        win.HANDLE,
        win.DWORD,
        win.LPWSTR,
        ctypes.POINTER(win.DWORD),
    )
    k.CloseHandle.argtypes = (win.HANDLE,)
    proc = k.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not proc:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        n = win.DWORD(32768)
        buf = ctypes.create_unicode_buffer(n.value)
        if not k.QueryFullProcessImageNameW(proc, 0, buf, ctypes.byref(n)):
            raise ctypes.WinError(ctypes.get_last_error())
        return Path(buf.value).name
    finally:
        k.CloseHandle(proc)


def ler(hwnd, pid):
    # UIA fornece coordenadas físicas. O processo auxiliar não compartilha a GUI do Qt.
    ctypes.windll.user32.SetProcessDPIAware()
    sys.coinit_flags = 0  # COINIT_MULTITHREADED, antes de importar comtypes
    from comtypes import client

    biblioteca = Path(os.environ["SystemRoot"]) / "System32" / "UIAutomationCore.dll"
    modulo = client.GetModule(str(biblioteca))
    uia = client.CreateObject(modulo.CUIAutomation, interface=modulo.IUIAutomation)
    app = aplicativo(pid)
    itens = coletar(uia, hwnd, pid)
    if isinstance(itens, dict):
        return itens
    return dict(aplicativo=app, itens=itens)


if __name__ == "__main__":
    try:
        resposta = ler(int(sys.argv[1]), int(sys.argv[2]))
    except ImportError:
        resposta = {
            "erro": "Falta o suporte à UI Automation. Execute iniciar.bat na pasta desta versão."
        }
    except Exception:
        resposta = {
            "erro": "Falha na consulta UI Automation. Confira o foco e as permissões da janela ou selecione Visual (RDP)."
        }
    print(json.dumps(resposta, ensure_ascii=True))
