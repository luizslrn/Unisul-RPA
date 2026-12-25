"""Espera cooperativa. A captura ocorre na GUI e o reconhecimento pode rodar fora dela."""

import base64
import time
from pathlib import Path

from PySide6.QtCore import QBuffer, QIODevice, QRect
from PySide6.QtGui import QImage

from unisul.sistema.drivers import ElementState, OutraJanela
from unisul.sistema.inteligente import item_indicado, janela
from unisul.sistema.tela import captura

MAX_IMAGE = 8 * 1024 * 1024


def indicar_espera(dados, ponto, img, sistema, anterior):
    item = item_indicado(dados, ponto)
    ret = QRect(*item["caixa"])
    if not img.rect().contains(ret) or ret.isEmpty():
        raise ValueError("Deixe o controle inteiro no monitor principal.")
    buf = QBuffer()
    buf.open(QIODevice.WriteOnly)
    if not img.copy(ret).save(buf, "PNG"):
        raise ValueError("Não foi possível recortar o controle.")
    png = bytes(buf.data().toBase64()).decode("ascii")
    if len(png) > MAX_IMAGE:
        raise ValueError("Recorte grande demais. Indique um controle menor.")
    tipo = "control_type" if sistema == "win" else "role"
    seletor = {
        "name": item["texto"],
        tipo: item["papel"],
        "automation_id": item["identificador"],
        "app": dados["aplicativo"],
    }
    if any(len(v) > 512 for v in seletor.values()):
        raise ValueError("Nome ou ID muito longo. Indique outro controle.")
    return {**anterior, sistema: seletor, "fallback_image": png}


def caminho_imagem(valor):
    return valor.lower().endswith((".png", ".jpeg", ".jpg", ".bmp", ".webp"))


def modelo(valor):
    import cv2
    import numpy as np

    if caminho_imagem(valor):
        with Path(valor).open("rb") as f:
            raw = f.read(MAX_IMAGE + 1)
    else:
        raw = base64.b64decode(valor.split(",", 1)[-1], validate=True)
    if not raw or len(raw) > MAX_IMAGE:
        raise ValueError("Imagem de reserva vazia ou grande demais.")
    img = cv2.imdecode(np.frombuffer(raw, dtype=np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError("Imagem de reserva inválida.")
    return img


def tela_ativa():
    info = janela()
    img = captura()
    area = info[2].intersected(img.rect())
    if area.isEmpty() or janela()[:2] != info[:2]:
        raise ValueError("Confira a janela ativa no monitor principal.")
    return img.copy(area), area.x(), area.y()


def localizar_imagem(tela, molde):
    import cv2
    import numpy as np

    img, x, y = tela
    h, w = molde.shape[:2]
    if w > img.width() or h > img.height():
        return ElementState()
    img = img.convertToFormat(QImage.Format_BGR888)
    pixels = np.frombuffer(img.constBits(), dtype=np.uint8).reshape(
        img.height(), img.bytesPerLine()
    )
    pixels = pixels[:, : img.width() * 3].reshape(img.height(), img.width(), 3)
    # Diferença quadrática também funciona com recortes de cor uniforme.
    mapa = cv2.matchTemplate(pixels, molde, cv2.TM_SQDIFF)
    minimo, _, (a, b), _ = cv2.minMaxLoc(mapa)
    # Verifique também o contraste. Um botão quase branco pode ter erro
    # médio pequeno sobre um painel vazio, mesmo sem o texto do botão.
    trecho = pixels[b : b + h, a : a + w]
    if minimo > (10**2) * w * h * 3 or (
        molde.std(axis=(0, 1)).max() > 2
        and cv2.matchTemplate(trecho, molde, cv2.TM_CCOEFF_NORMED)[0, 0] < 0.9
    ):
        return ElementState()
    return ElementState(True, True, False, (x + a, y + b, w, h))


class WaitEngine:
    def __init__(
        self,
        driver,
        *,
        clock=time.monotonic,
        sleep=time.sleep,
        executor=None,
        screenshot=tela_ativa,
        guard=lambda: None,
    ):
        self.driver = driver
        self.clock = clock
        self.sleep = sleep
        self.executor = executor
        self.screenshot = screenshot
        self.guard = guard

    def _ler(self, fim, func, *args):
        if self.executor is None:
            return func(*args)
        tarefa = self.executor.submit(func, *args)
        try:
            while not tarefa.done():
                if self.clock() >= fim:
                    return None
                yield 0.01
                self.guard()
            return tarefa.result()
        finally:
            tarefa.cancel()

    def poll(self, target, options):
        inicio = self.clock()
        duracao = options.get("timeout_ms", 10000) / 1000
        fim = inicio + duracao
        metade = inicio + duracao / 2
        intervalo = options.get("poll_interval_ms", 200) / 1000
        if duracao <= 0 or intervalo <= 0:
            raise ValueError("O prazo e o intervalo devem ser positivos.")
        if options.get("condition", "appear") not in ("appear", "vanish"):
            raise ValueError("Condição de espera desconhecida.")
        aparecer = options.get("condition", "appear") == "appear"
        estavel = aparecer and options.get("require_stable", True)
        visivel = options.get("require_visible", True)
        seletor = target.get(self.driver.platform, {})
        imagem = target.get("fallback_image")
        if not (seletor.get("name") or seletor.get("automation_id") or imagem):
            raise ValueError("Indique o elemento neste sistema ou informe uma imagem.")
        anterior = molde = falha = None
        while self.clock() < fim:
            self.guard()
            rodada = self.clock()
            try:
                estado = (
                    (yield from self._ler(fim, self.driver.inspect_element, seletor))
                    if seletor
                    else ElementState()
                )
                falha = None
            except (ValueError, OSError) as exc:
                falha = exc
                estado = ElementState()
            if estado is None or self.clock() > fim:
                break
            presente = estado.found and (
                not visivel or (estado.visible and min(estado.rect[2:]) > 0)
            )
            conclusivo = falha is None
            if not presente and imagem and not isinstance(falha, OutraJanela):
                # Para desaparecer, uma árvore vazia sozinha não descarta a imagem.
                conclusivo = False
                if self.clock() >= metade:
                    if molde is None:
                        molde = yield from self._ler(fim, modelo, imagem)
                    if molde is None or self.clock() >= fim:
                        break
                    self.guard()
                    estado = yield from self._ler(
                        fim, localizar_imagem, self.screenshot(), molde
                    )
                    if estado is None or self.clock() > fim:
                        break
                    presente = estado.found
                    conclusivo = True
                    falha = None
            if conclusivo and presente == aparecer:
                if not estavel or anterior == estado.rect:
                    self.guard()
                    return True
                anterior = estado.rect
            else:
                anterior = None
            proxima = min(fim, rodada + intervalo)
            if imagem and not presente and self.clock() < metade:
                proxima = min(proxima, metade)
            yield max(0, proxima - self.clock())
        if options.get("on_timeout") == "fail":
            raise TimeoutError("Tempo esgotado ao aguardar o elemento.") from falha
        return False

    def wait(self, target, options):
        loop = self.poll(target, options)
        while True:
            try:
                pausa = next(loop)
            except StopIteration as resultado:
                return resultado.value
            self.sleep(pausa)
