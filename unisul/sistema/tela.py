"""Automação no monitor principal. Coordenadas em pixels físicos."""

import csv
import io
import os
import shutil
import subprocess
import sys
import unicodedata
from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import QBuffer, QIODevice, QRect, Qt
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication


def captura(area=None):
    img = QApplication.primaryScreen().grabWindow(0).toImage()
    if img.isNull():
        raise RuntimeError("A captura da tela falhou. Verifique a sessão X11.")
    img.setDevicePixelRatio(1)
    if area:
        if not img.rect().contains(QRect(*area)):
            raise ValueError("A área está fora da tela. Selecione novamente.")
        img = img.copy(*area)
    return img


@lru_cache
def motor():
    exe = shutil.which("tesseract")
    if not exe and sys.platform == "win32":
        for base in ("ProgramFiles", "LOCALAPPDATA"):
            path = Path(os.getenv(base, "")) / "Tesseract-OCR" / "tesseract.exe"
            if path.is_file() and path.is_absolute():
                exe = str(path)
                break
    if not exe:
        raise RuntimeError("Instale o Tesseract OCR e reinicie o Unisul RPA.")
    langs = subprocess.check_output(
        [exe, "--list-langs"],
        timeout=6,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    langs = langs.decode(errors="replace").splitlines()
    for lang in ["por", "eng"]:
        if lang in langs:
            return exe, lang
    raise RuntimeError("Instale o idioma por ou eng do Tesseract.")


def normal(s):
    t = unicodedata.normalize("NFD", s.casefold())
    return "".join(c for c in t if not unicodedata.combining(c))


def reconhecer(img, linha=False, adaptativo=False):
    exe, lang = motor()
    escala = 3 if img.width() < 700 and img.height() < 250 else 1
    mono = img.convertToFormat(QImage.Format_Grayscale8)
    if escala > 1:
        mono = mono.scaledToWidth(img.width() * escala, Qt.SmoothTransformation)
    if mono.pixelColor(1, 1).lightness() < 105 and linha:
        mono.invertPixels()
    buf = QBuffer()
    buf.open(QIODevice.WriteOnly)
    mono.save(buf, "PNG")
    r = subprocess.run(
        [
            exe,
            "stdin",
            "stdout",
            "-l",
            lang,
            "--psm",
            "7" if linha else "11",
            "-c",
            "thresholding_method=2" if adaptativo else "thresholding_method=0",
            "tsv",
        ],
        input=bytes(buf.data()),
        capture_output=True,
        timeout=15,
        env={**os.environ, "OMP_THREAD_LIMIT": "1"},
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    if r.returncode:
        raise RuntimeError(r.stderr.decode(errors="replace")[-400:])
    grupos = {}
    for row in csv.DictReader(
        io.StringIO(r.stdout.decode("utf-8")), delimiter="\t", quoting=csv.QUOTE_NONE
    ):
        if row["level"] != "5" or not row["text"].strip():
            continue
        key = tuple(row[k] for k in ("block_num", "par_num", "line_num"))
        rect = QRect(
            *(round(int(row[k]) / escala) for k in ("left", "top", "width", "height"))
        )
        grupos.setdefault(key, []).append((row["text"], rect, float(row["conf"])))
    return list(grupos.values())


class DestinoAlterado(ValueError):
    """A tela mudou durante uma ação. Não retomar em outro destino."""


class Ausente(ValueError):
    pass


def localizar(grupos, alvo):
    tokens = normal(alvo).split()
    if not tokens:
        raise ValueError("Informe o texto que deseja encontrar.")
    encontrados = []
    for grupo in grupos:
        for i in range(len(grupo) - len(tokens) + 1):
            trecho = grupo[i : i + len(tokens)]
            if [normal(word) for word, _, _ in trecho] == tokens:
                caixa = QRect()
                for _, ret, _ in trecho:
                    caixa = caixa.united(ret)
                encontrados.append((caixa, min(c for _, _, c in trecho)))
    if not encontrados:
        raise Ausente("Texto não encontrado. Confira o alvo ou ajuste a área de busca.")
    if len(encontrados) > 1:
        raise ValueError("Texto repetido. Restrinja a área de busca a uma ocorrência.")
    rect, conf = encontrados[0]
    if conf < 50:
        raise ValueError("Baixa confiança do OCR. Selecione uma área mais nítida.")
    return rect, round(conf)


def confirmar_nota(img, alvo):
    """Só aceita uma mensagem completa na região exclusiva de retorno do ERP."""
    for adaptativo in (False, True):
        grupos = reconhecer(img, True, adaptativo)
        palavras = [normal(p) for grupo in grupos for p, _, _ in grupo]
        if palavras == normal(alvo).split():
            ret, conf = localizar(grupos, alvo)
            if conf < 80:
                raise ValueError(
                    "Baixa confiança na confirmação da nota. Confira o ID no ERP."
                )
            return ret, conf
    raise Ausente("A mensagem completa de confirmação não foi localizada.")


def detectar(img, alvo):
    linha = img.height() < 90 and img.width() < 900
    try:
        return localizar(reconhecer(img, linha, adaptativo=not linha), alvo)
    except Ausente:
        # Tenta o outro método de binarização somente se nenhuma ocorrência foi detectada.
        return localizar(reconhecer(img, linha, adaptativo=linha), alvo)


class Entrada:
    def __init__(self):
        if sys.platform == "win32":
            import ctypes

            self.api = ctypes.windll.user32
            self.codigos = dict(
                zip(
                    "Tab Enter Espaço Baixo Cima Esquerda Direita Home End Backspace Delete Ctrl Shift A V C".split(),
                    [9, 13, 32, 40, 38, 37, 39, 36, 35, 8, 46, 17, 16, 65, 86, 67],
                )
            )
        elif sys.platform.startswith("linux"):
            if (
                os.getenv("XDG_SESSION_TYPE") == "wayland"
                or QApplication.platformName() != "xcb"
            ):
                raise RuntimeError(
                    "Entre em uma sessão X11/Xorg para automatizar a tela."
                )
            from Xlib import XK, X, display
            from Xlib.ext import xtest

            self.d = display.Display()
            if not self.d.has_extension("XTEST"):
                raise RuntimeError("A sessão X11 precisa da extensão XTEST.")
            self.send = xtest.fake_input
            self.x = X
            self.codigos = {
                k: self.d.keysym_to_keycode(XK.string_to_keysym(v))
                for k, v in zip(
                    "Tab Enter Espaço Baixo Cima Esquerda Direita Home End Backspace Delete Ctrl Shift A V C Esc".split(),
                    "Tab Return space Down Up Left Right Home End BackSpace Delete Control_L Shift_L a v c Escape".split(),
                )
            }
        else:
            raise RuntimeError("Use Windows ou Linux com X11.")

    def parar(self):
        if sys.platform == "win32":
            return bool(self.api.GetAsyncKeyState(27) & 0x8000)
        k = self.codigos["Esc"]
        return bool(self.d.query_keymap()[k // 8] & (1 << (k % 8)))

    def tecla(self, nome):
        seq = [self.codigos[k] for k in nome.split("+")]
        if not all(seq):
            raise RuntimeError("Tecla indisponível neste teclado.")
        if sys.platform == "win32":
            for k in seq:
                self.api.keybd_event(k, 0, 0, 0)
            for k in reversed(seq):
                self.api.keybd_event(k, 0, 2, 0)
        else:
            for k in seq:
                self.send(self.d, self.x.KeyPress, k)
            for k in reversed(seq):
                self.send(self.d, self.x.KeyRelease, k)
            self.d.sync()

    def mover(self, x, y):
        s = QApplication.primaryScreen()
        if not (
            0 <= x < round(s.size().width() * s.devicePixelRatio())
            and 0 <= y < round(s.size().height() * s.devicePixelRatio())
        ):
            raise ValueError("Ponto fora do monitor principal.")
        if sys.platform == "win32":
            if not self.api.SetCursorPos(x, y):
                raise RuntimeError("Falha ao posicionar o mouse.")
        else:
            geo = s.geometry()
            self.send(self.d, self.x.MotionNotify, x=x + geo.x(), y=y + geo.y())
            self.d.sync()

    def rolar(self, cima):
        if sys.platform == "win32":
            self.api.mouse_event(0x0800, 0, 0, 120 if cima else -120, 0)
        else:
            btn = 4 if cima else 5
            self.send(self.d, self.x.ButtonPress, btn)
            self.send(self.d, self.x.ButtonRelease, btn)
            self.d.sync()

    def segurar(self, ativo):
        if sys.platform == "win32":
            self.api.mouse_event(2 if ativo else 4, 0, 0, 0, 0)
        else:
            self.send(self.d, self.x.ButtonPress if ativo else self.x.ButtonRelease, 1)
            self.d.sync()

    def digitar(self, char):
        if (
            char
            not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 "
        ):
            raise ValueError("Para símbolos ou acentos, selecione Colar.")
        if sys.platform == "win32":
            codigo = ord(char.upper())
        else:
            codigo = self.d.keysym_to_keycode(ord(char.lower()))
        self.codigos["Caractere"] = codigo
        self.tecla(("Shift+" if char.isupper() else "") + "Caractere")

    def clicar(self, x, y, modo=0):
        self.mover(x, y)
        if sys.platform == "win32":
            for _ in range(2 if modo == 1 else 1):
                for flag in [8, 16] if modo == 2 else [2, 4]:
                    self.api.mouse_event(flag, 0, 0, 0, 0)
        else:
            btn = 3 if modo == 2 else 1
            for _ in range(2 if modo == 1 else 1):
                self.send(self.d, self.x.ButtonPress, btn)
                self.send(self.d, self.x.ButtonRelease, btn)
            self.d.sync()

    def fechar(self):
        if hasattr(self, "d"):
            self.d.close()
