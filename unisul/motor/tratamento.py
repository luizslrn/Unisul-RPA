"""Tratamento local de falhas e repetição cooperativa de buscas."""

from datetime import datetime
from pathlib import Path
from tempfile import NamedTemporaryFile

from PySide6.QtCore import QStandardPaths

from unisul.motor.logica import ControleLaco
from unisul.sistema.drivers import OutraJanela
from unisul.sistema.inteligente import janela, SemEstrutura
from unisul.sistema.tela import Ausente, captura, DestinoAlterado


class Interrupcao(RuntimeError):
    """Uma barreira de segurança não pode ser ignorada pelo fluxo."""


def pasta_capturas():
    base = QStandardPaths.writableLocation(QStandardPaths.AppLocalDataLocation)
    if not base:
        raise OSError("Pasta de dados local indisponível.")
    return Path(base) / "Falhas"


def salvar_captura(numero):
    antes = janela()
    if not antes or not antes[2].isValid():
        raise ValueError("Janela indisponível.")
    # Janelas maximizadas podem ter a moldura fora do monitor no Windows.
    tela = captura()
    area = antes[2].intersected(tela.rect())
    if area.isEmpty():
        raise ValueError("Janela fora do monitor principal.")
    img = tela.copy(area)
    if antes != janela():
        raise ValueError("Janela alterada durante a captura.")
    pasta = pasta_capturas()
    pasta.mkdir(mode=0o700, parents=True, exist_ok=True)
    prefixo = f"{datetime.now():%Y%m%d-%H%M%S}-passo-{numero:02}-"
    with NamedTemporaryFile(
        dir=pasta, prefix=prefixo, suffix=".png", delete=False
    ) as arq:
        path = Path(arq.name)
    try:
        if not img.save(str(path), "PNG"):
            raise OSError("Não foi possível salvar a imagem.")
    except Exception:
        path.unlink(missing_ok=True)
        raise
    return str(path)


class Tratamento:
    def iniciar_tratamento(self):
        self.politica = None
        self.tentativa = 1
        self.passo_atual = 0
        self.capturas = 0
        self.tratados = 0

    def buscar(self, fn, *args):
        """O chamador mantém o envio de cliques e a escolha de ramos fora do laço."""
        regra = self.politica
        if not regra:
            return (yield from fn(*args))
        try:
            origem = None if self.sem_tela else janela()
        except Exception:
            origem = None

        def proteger_janela():
            if self.sem_tela:
                return
            self.verificar_foco()
            try:
                mesma = origem is not None and janela() == origem
            except Exception:
                mesma = False
            if not mesma:
                raise Interrupcao("Janela indisponível ou alterada durante a busca.")

        for i in range(regra["repeticoes"] + 1):
            self.tentativa = i + 1
            try:
                resultado = yield from fn(*args)
            except SemEstrutura:
                raise
            except (TimeoutError, Ausente) as exc:
                if isinstance(exc.__cause__, OutraJanela):
                    raise Interrupcao(str(exc.__cause__)) from exc
                if origem is not None:
                    proteger_janela()
                if i == regra["repeticoes"]:
                    raise
                self.historico.append(
                    f"{self.pos} • Tentativa {i + 1} falhou • {exc}", "Warn"
                )
                atraso = regra["intervalo_ms"] / 1000
                self.progresso.emit(f"{self.pos} • Nova tentativa em {atraso:g} s")
                yield atraso
                proteger_janela()
            else:
                if i:
                    self.historico.append(
                        f"{self.pos} • Busca concluída na tentativa {i + 1}"
                    )
                return resultado

    def registrar_imagem(self):
        if self.capturas >= 10:
            self.historico.append("Limite de 10 capturas por execução atingido.")
            return ""
        try:
            caminho = salvar_captura(self.passo_atual)
        except Exception as falha:
            self.historico.append(f"Não foi possível registrar a imagem • {falha}")
            return ""
        self.capturas += 1
        self.historico.append(f"Captura local • {caminho}")
        return caminho

    def tratar(self, p, row, locais, prefixo):
        n = self.numeros[id(p)]
        anterior = self.politica
        try:
            self.politica = p
            try:
                yield from self.bloco(
                    p["tentar"], row, locais, f"{prefixo}{n} • Tentar • "
                )
            finally:
                self.politica = anterior
        except (ControleLaco, Interrupcao, DestinoAlterado, OutraJanela):
            raise
        except Exception as exc:
            self.verificar_foco()
            pos, passo, tentativa = self.pos, self.passo_atual, self.tentativa
            from unisul.dados.registros import proteger
            motivo = proteger(str(exc) or type(exc).__name__)
            self.historico.append(
                f"{pos} • Falha na tentativa {tentativa} • {motivo}", "Error"
            )
            caminho = ""
            if p["capturar"]:
                from unisul.motor.logica import iterar
                if any(a.get("entrada") == "Senha" or a.get("privado") for a in iterar(self.passos)):
                    self.historico.append("Captura desativada por privacidade.")
                else:
                    caminho = self.registrar_imagem()
            dados = {
                **locais,
                "erro": motivo,
                "passo_erro": str(passo),
                "tentativa": str(tentativa),
                "captura_erro": caminho,
            }
            yield 0
            yield from self.bloco(
                p["erro"], row, dados, f"{prefixo}{n} • Em caso de erro • "
            )
            if not p["continuar"]:
                self.pos, self.passo_atual, self.tentativa = pos, passo, tentativa
                raise
            self.tratados += 1
            self.historico.append(
                f"{prefixo}Passo {n} • Erro tratado • Continuar após o bloco"
            )
