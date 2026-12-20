"""Agendador cooperativo. Mantém a interface livre para servir a área de transferência."""

from concurrent.futures import ThreadPoolExecutor
from time import monotonic

from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtWidgets import QApplication

from aplicativo import abrir_programa
from fluxo import NOMES, expandir, validar
from tela import Ausente, Entrada, captura, detectar

OCR = ThreadPoolExecutor(max_workers=1)


class Execucao(QObject):
    fim = Signal(bool, str)
    progresso = Signal(str)

    def __init__(self, passos, dados, protecao=None):
        super().__init__()
        if protecao and any(p["tipo"] == "app" for p in passos):
            raise ValueError(
                "O formulário de teste não permite abrir outros programas."
            )
        validar(passos)
        for row in dados:
            for p in passos:
                expandir(p, row)
        self.passos, self.dados, self.protecao = passos, dados, protecao
        self.entrada = Entrada()
        self.timer = QTimer(self)
        self.timer.setInterval(30)
        self.timer.timeout.connect(self.avancar)
        self.fluxo = self.rodar()
        self.anterior = None
        self.colado = None
        self.pos = "Preparação"
        self.quando = 0
        self.historico = []

    def iniciar(self, espera=3):
        self.quando = monotonic() + espera
        self.timer.start()

    def avancar(self):
        try:
            if self.entrada.parar():
                self.finalizar(False, "Interrompido com Esc.")
            elif monotonic() >= self.quando:
                intervalo = next(self.fluxo)
                self.quando = monotonic() + intervalo
        except StopIteration:
            self.finalizar(
                True, f"Concluído • {len(self.dados)} registro(s) processado(s)."
            )
        except Exception as erro:
            self.finalizar(False, f"{self.pos} • {erro}")

    def finalizar(self, sucesso, msg):
        self.timer.stop()
        self.fluxo.close()
        self.entrada.fechar()
        clip = QApplication.clipboard()
        if self.colado is not None and clip.text() == self.colado:
            clip.setText(self.anterior)
        self.fim.emit(sucesso, msg)

    def verificar(self, ponto=None):
        if self.protecao:
            self.protecao(ponto)

    def esperar_texto(self, alvo):
        # Consulta a tela sem clicar. A espera é cancelável inclusive durante o OCR.
        limite = monotonic() + 20
        while monotonic() < limite:
            futuro = OCR.submit(detectar, captura(), alvo)
            while not futuro.done() and monotonic() < limite:
                yield 0.05
            if monotonic() >= limite:
                futuro.cancel()
                break
            try:
                _, conf = futuro.result()
            except Ausente:
                yield 0.45
            else:
                self.pos += f" • Texto encontrado (OCR {conf}%)"
                return
        raise TimeoutError(
            f"O texto “{alvo}” não apareceu em 20 s. Verifique a janela e o rótulo."
        )

    def rodar(self):
        for i, row in enumerate(self.dados, 1):
            for j, p in enumerate(self.passos, 1):
                t = p["tipo"]
                self.pos = f"Registro {i} • Passo {j} • {NOMES[t]}"
                self.progresso.emit(self.pos)
                valor = expandir(p, row)
                if t == "app":
                    if i > 1 and p["uma_vez"]:
                        self.historico.append(
                            self.pos + " • Abertura apenas no primeiro registro"
                        )
                        continue
                    self.pos += " • " + abrir_programa(valor)
                    yield p["segundos"]
                    if p["pronto"].strip():
                        yield from self.esperar_texto(p["pronto"].strip())
                elif t in ("click", "ocr"):
                    if t == "click":
                        x, y = p["ponto"]
                    else:
                        area = p["area"]
                        future = OCR.submit(detectar, captura(area), valor)
                        while not future.done():
                            yield 0.03
                        rect, conf = future.result()
                        x = rect.center().x() + (area[0] if area else 0) + p["dx"]
                        y = rect.center().y() + (area[1] if area else 0) + p["dy"]
                        self.pos += f" • OCR {conf}% • ({x}, {y})"
                    self.verificar((x, y))
                    self.entrada.clicar(x, y, p["modo"])
                elif t == "wait":
                    yield p["segundos"]
                elif t == "fill":
                    self.verificar()
                    if p["substituir"]:
                        self.entrada.tecla("Ctrl+A")
                        yield 0.11
                    self.verificar()
                    if valor:
                        clip = QApplication.clipboard()
                        if self.anterior is None:
                            self.anterior = clip.text()
                        self.colado = valor
                        clip.setText(valor)
                        yield 0.09
                        self.verificar()
                        if clip.text() != valor:
                            raise RuntimeError(
                                "O conteúdo da área de transferência mudou."
                            )
                        self.entrada.tecla("Ctrl+V")
                    elif p["substituir"]:
                        self.entrada.tecla("Backspace")
                else:
                    self.verificar()
                    self.entrada.tecla("Ctrl+A" if t == "select" else p["tecla"])
                self.historico.append(self.pos)
                yield 0.28
