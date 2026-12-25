"""Rolagem vertical da janela ativa e política de busca dos cliques."""

from time import monotonic
from PySide6.QtCore import QPoint, QRect
from PySide6.QtGui import QCursor
from PySide6.QtWidgets import QApplication
from unisul.sistema.inteligente import (
    Encoberto,
    janela,
    preparar_alvo,
    ponto_final,
    verificar_alvo,
    SemEstrutura,
)
from unisul.sistema.tela import DestinoAlterado, Ausente

DIRECOES = ("Para baixo", "Para cima", "Automática")
POSICOES = ("Centro da área", "Posição do mouse", "Ponto indicado")
ACOES = ("Interromper", "Aguardar", "Rolar até encontrar")


def nova_rolagem():
    return dict(
        tipo="scroll",
        direcao=DIRECOES[0],
        quantidade=3,
        intervalo=0.15,
        onde=POSICOES[0],
        ponto=None,
    )


def nova_busca(acao=ACOES[2]):
    return dict(
        acao=acao,
        limite=15.0,
        intervalo=0.5,
        direcao=DIRECOES[0],
        onde=POSICOES[0],
        ponto=None,
    )


def validar_rolagem(c, completo, busca=False):
    modelo = nova_busca() if busca else nova_rolagem()
    if not isinstance(c, dict) or set(c) != set(modelo):
        raise ValueError("Configuração de rolagem inválida.")
    if busca:
        if (
            c["acao"] not in ACOES[1:]
            or type(c["limite"]) not in (float, int)
            or not 1 <= c["limite"] <= 120
        ):
            raise ValueError("Confira a ação e o tempo limite da busca.")
    elif type(c["quantidade"]) != int or not 1 <= c["quantidade"] <= 100:
        raise ValueError("Escolha entre 1 e 100 movimentos da roda.")
    if (
        c["direcao"] not in (DIRECOES if busca else DIRECOES[:2])
        or c["onde"] not in POSICOES
    ):
        raise ValueError("Direção ou posição de rolagem inválida.")
    if type(c["intervalo"]) not in (int, float) or not 0.1 <= c["intervalo"] <= 5:
        raise ValueError("Escolha um intervalo de 0,1 a 5 segundos.")
    p = c["ponto"]
    if p is not None and (
        type(p) != list
        or len(p) != 2
        or any(type(n) != int or not 0 <= n < 100000 for n in p)
    ):
        raise ValueError("Ponto de rolagem inválido.")
    if (
        completo
        and (not busca or c["acao"] == ACOES[2])
        and c["onde"] == POSICOES[2]
        and p is None
    ):
        raise ValueError("Indique onde rolar dentro da janela de destino.")


def posicao_mouse():
    tela = QApplication.primaryScreen()
    pos = QCursor.pos() - tela.geometry().topLeft()
    return QPoint(
        round(pos.x() * tela.devicePixelRatio()),
        round(pos.y() * tela.devicePixelRatio()),
    )


def destino(c, area):
    if c["onde"] == POSICOES[2]:
        ponto = QPoint(*c["ponto"])
    elif c["onde"] == POSICOES[1]:
        ponto = posicao_mouse()
    else:
        ponto = area.center()
    if not area.contains(ponto):
        raise ValueError(
            "O ponto de rolagem está fora da área da janela ativa. Confira a posição da lista."
        )
    return ponto


def sentido(c, decorrido, sem_mudanca):
    if c["direcao"] == DIRECOES[2]:
        # Reserve a maior parte do tempo para retornar e procurar acima da origem.
        return (
            DIRECOES[1]
            if sem_mudanca >= 2 or decorrido >= c["limite"] / 3
            else DIRECOES[0]
        )
    return c["direcao"]


class Rolagem:
    def mover_roda(self, info, ponto, direcao, limite=None):
        self.verificar(ponto.toTuple())
        if janela() != info:
            raise DestinoAlterado("A janela mudou antes da rolagem.")
        if posicao_mouse() != ponto:
            self.entrada.mover(*ponto.toTuple())
            yield 0.10
        self.verificar(ponto.toTuple())
        if janela() != info or (posicao_mouse() - ponto).manhattanLength() > 2:
            raise DestinoAlterado("A janela ou o ponteiro mudou. Rolagem interrompida.")
        if limite is not None and monotonic() >= limite:
            return False
        self.entrada.rolar(direcao == DIRECOES[1])
        return True

    def rolar_mouse(self, p):
        self.verificar_foco()
        info = janela()
        tela = QApplication.primaryScreen()
        area = QRect(QPoint(), tela.size() * tela.devicePixelRatio()).intersected(
            info[2]
        )
        ponto = destino(p, area)
        for _ in range(p["quantidade"]):
            yield from self.mover_roda(info, ponto, p["direcao"])
            yield p["intervalo"]
        self.pos += (
            f" • {p['direcao']} • {p['quantidade']} movimento(s) • {ponto.toTuple()}"
        )

    def procurar_e_clicar(self, p, executor, localizador):
        pos = yield from self.buscar(self.procurar_posicao, p, executor, localizador)
        self.entrada.clicar(pos.x(), pos.y(), p["modo"])

    def procurar_posicao(self, p, executor, localizador):
        cfg = p.get("busca")
        rolar = cfg and cfg["acao"] == ACOES[2]
        inicio = monotonic()
        fim = inicio + cfg["limite"] if cfg else None
        janela_inicial = anterior = ponto = None
        tentativas = movimentos = iguais = bloqueados = 0
        subindo = False
        motivo = "A consulta não terminou a tempo."

        def conferir_tempo():
            if fim is not None and monotonic() >= fim:
                raise TimeoutError(
                    f"Tempo limite de {cfg['limite']:g} s • {tentativas} busca(s) • {movimentos} rolagem(ns). {motivo}"
                )

        while True:
            conferir_tempo()
            self.verificar_foco()
            img, area, info = preparar_alvo(p)
            if not tentativas:
                janela_inicial = info
            elif info != janela_inicial:
                raise DestinoAlterado(
                    "A janela mudou durante a procura. Clique cancelado."
                )
            tentativas += 1
            futuro = executor.submit(localizador, p, img, area, info)
            while not futuro.done():
                if fim is not None and monotonic() >= fim:
                    futuro.cancel()
                    conferir_tempo()
                yield 0.03
            conferir_tempo()
            cobertura = None
            try:
                resultado = futuro.result()
            except SemEstrutura:
                raise
            except Ausente as exc:
                if not cfg:
                    raise Ausente(
                        f"{exc} Confira a parte visível da janela ou escolha Rolar até encontrar."
                    ) from exc
                motivo = str(exc)
                if isinstance(exc, Encoberto):
                    cobertura = exc.acima
                    bloqueados += 1
            else:
                pos, metodo = ponto_final(p, resultado, area)
                self.verificar(pos.toTuple())
                verificar_alvo(img, area, info, pos)
                conferir_tempo()
                self.pos += f" • {metodo} • ({pos.x()}, {pos.y()})"
                if cfg:
                    self.pos += f" • {tentativas} busca(s) • {movimentos} rolagem(ns)"
                if bloqueados:
                    self.pos += f" • Alvo encoberto em {bloqueados} busca(s)"
                return pos
            if janela() != info:
                raise DestinoAlterado(
                    "A janela mudou durante a procura. Clique cancelado."
                )
            if rolar:
                if ponto is None:
                    ponto = destino(cfg, area)
                iguais = iguais + 1 if anterior is not None and anterior == img else 0
                anterior = img
                direcao = sentido(cfg, monotonic() - inicio, iguais)
                if cfg["direcao"] == DIRECOES[2] and cobertura is not None:
                    # Borda superior sob um cabeçalho fixo ou inferior sob um rodapé.
                    direcao = DIRECOES[1] if cobertura else DIRECOES[0]
                    if direcao == DIRECOES[0]:
                        subindo = False
                if direcao == DIRECOES[1] and not subindo:
                    subindo = True
                    iguais = 0
                # Uma página que parou de se mover ainda pode carregar novos itens.
                if iguais < 2 and movimentos < 100:
                    if (
                        yield from self.mover_roda(
                            info, ponto, DIRECOES[1] if subindo else direcao, fim
                        )
                    ):
                        movimentos += 1
            self.progresso.emit(
                f"{self.pos} • {tentativas} busca(s) • {movimentos} rolagem(ns)"
            )
            conferir_tempo()
            yield min(cfg["intervalo"], fim - monotonic())
