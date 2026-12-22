"""Controle de janelas por título, via EWMH no X11 e User32 no Windows."""

import os
import sys


def localizar_janela(janelas, titulo, exato=False):
    termo = titulo.strip().casefold()
    if not termo:
        raise ValueError("Informe o título da janela.")
    opcoes = [
        handle
        for handle, nome in janelas
        if (nome.strip().casefold() == termo if exato else termo in nome.casefold())
    ]
    if len(opcoes) > 1:
        raise ValueError(
            "Mais de uma janela corresponde ao título. Use um título exclusivo."
        )
    return opcoes[0] if opcoes else None


class X11:
    def __init__(self, d):
        self.d = d
        self.root = d.screen().root
        self.atom = d.intern_atom

    def prop(self, janela, nome):
        valor = janela.get_full_property(self.atom(nome), 0)
        return valor.value if valor else []

    def listar(self):
        from Xlib.error import BadWindow

        for handle in self.prop(self.root, "_NET_CLIENT_LIST"):
            w = self.d.create_resource_object("window", handle)
            try:
                if os.getpid() in self.prop(w, "_NET_WM_PID"):
                    continue
                t = self.prop(w, "_NET_WM_NAME")
                nome = (
                    bytes(t).decode("utf-8", "replace") if len(t) else w.get_wm_name()
                )
                if nome:
                    yield handle, nome
            except BadWindow:
                continue

    def ativa(self, h):
        return h in self.prop(self.root, "_NET_ACTIVE_WINDOW")

    def enviar(self, h, acao):
        from Xlib import X, protocol

        w = self.d.create_resource_object("window", h)

        def evento(nome, *valores):
            ev = protocol.event.ClientMessage(
                window=w,
                client_type=self.atom(nome),
                data=(32, list(valores) + [0] * (5 - len(valores))),
            )
            self.root.send_event(
                ev, event_mask=X.SubstructureRedirectMask | X.SubstructureNotifyMask
            )

        if acao == "Fechar":
            evento("_NET_CLOSE_WINDOW", X.CurrentTime, 2)
        elif acao == "Minimizar":
            evento("WM_CHANGE_STATE", 3)
        else:
            evento("_NET_ACTIVE_WINDOW", 2, X.CurrentTime)
            if acao in ("Maximizar", "Restaurar"):
                evento(
                    "_NET_WM_STATE",
                    int(acao == "Maximizar"),
                    self.atom("_NET_WM_STATE_MAXIMIZED_HORZ"),
                    self.atom("_NET_WM_STATE_MAXIMIZED_VERT"),
                    2,
                )
        self.d.flush()

    def pronto(self, h, acao):
        w = self.d.create_resource_object("window", h)
        if acao == "Minimizar":
            return w.get_attributes().map_state == 0
        if not self.ativa(h):
            return False
        if acao == "Ativar":
            return True
        flags = set(self.prop(w, "_NET_WM_STATE"))
        maximizado = {
            self.atom("_NET_WM_STATE_MAXIMIZED_HORZ"),
            self.atom("_NET_WM_STATE_MAXIMIZED_VERT"),
        }
        return (
            maximizado <= flags
            if acao == "Maximizar"
            else not flags.intersection(maximizado)
        )


class Windows:
    def __init__(self):
        import ctypes as c
        from ctypes import wintypes as w

        self.c = c
        self.u = c.WinDLL("user32", use_last_error=True)
        self.callback = c.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
        for nome, saida, args in [
            ("EnumWindows", w.BOOL, [self.callback, w.LPARAM]),
            ("IsWindowVisible", w.BOOL, [w.HWND]),
            ("GetWindowTextLengthW", c.c_int, [w.HWND]),
            ("GetWindowTextW", c.c_int, [w.HWND, w.LPWSTR, c.c_int]),
            ("GetWindowThreadProcessId", w.DWORD, [w.HWND, c.POINTER(w.DWORD)]),
            ("GetForegroundWindow", w.HWND, []),
            ("GetWindowRect", w.BOOL, [w.HWND, c.POINTER(w.RECT)]),
            ("SetForegroundWindow", w.BOOL, [w.HWND]),
            ("IsIconic", w.BOOL, [w.HWND]),
            ("IsZoomed", w.BOOL, [w.HWND]),
            ("ShowWindowAsync", w.BOOL, [w.HWND, c.c_int]),
            ("PostMessageW", w.BOOL, [w.HWND, w.UINT, w.WPARAM, w.LPARAM]),
        ]:
            f = getattr(self.u, nome)
            f.argtypes = args
            f.restype = saida

    def primeiro_plano(self):
        from ctypes import wintypes as w

        h = self.u.GetForegroundWindow()
        pid, r = w.DWORD(), w.RECT()
        if (
            not h
            or self.u.IsIconic(h)
            or not self.u.GetWindowThreadProcessId(h, self.c.byref(pid))
            or not pid.value
            or not self.u.GetWindowRect(h, self.c.byref(r))
            or r.right <= r.left
            or r.bottom <= r.top
            or not self.ativa(h)
        ):
            raise ValueError("Ative a janela de destino no Windows.")
        return h, pid.value, (r.left, r.top, r.right - r.left, r.bottom - r.top)

    def listar(self):
        u, c = self.u, self.c
        itens = []

        @self.callback
        def coletar(h, _):
            if u.IsWindowVisible(h):
                pid = c.wintypes.DWORD()
                u.GetWindowThreadProcessId(h, c.byref(pid))
                n = u.GetWindowTextLengthW(h)
                if n and pid.value != os.getpid():
                    s = c.create_unicode_buffer(n + 1)
                    if u.GetWindowTextW(h, s, n + 1):
                        itens.append((h, s.value))
            return True

        if not u.EnumWindows(coletar, 0):
            raise RuntimeError("Não foi possível listar as janelas.")
        return itens

    def ativa(self, h):
        return self.u.GetForegroundWindow() == h

    def enviar(self, h, acao):
        u = self.u
        if acao == "Fechar":
            if not u.PostMessageW(h, 0x0010, 0, 0):
                raise RuntimeError("A janela recusou a solicitação de fechamento.")
            return
        modo = {"Restaurar": 9, "Minimizar": 6, "Maximizar": 3}.get(acao)
        if modo or u.IsIconic(h):
            u.ShowWindowAsync(h, modo or 9)
        if acao != "Minimizar":
            u.SetForegroundWindow(h)

    def pronto(self, h, acao):
        if acao == "Minimizar":
            return bool(self.u.IsIconic(h))
        if not self.ativa(h) or self.u.IsIconic(h):
            return False
        return acao == "Ativar" or bool(self.u.IsZoomed(h)) == (acao == "Maximizar")


def controle(entrada):
    return Windows() if sys.platform == "win32" else X11(entrada.d)
