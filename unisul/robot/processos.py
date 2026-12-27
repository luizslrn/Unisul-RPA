"""O painel nunca executa as ações do usuário no próprio processo."""

import json
import sys

from PySide6.QtCore import QObject, QProcess, Signal

from unisul.caminhos import RAIZ
from unisul.robot.fila import CANCELADO, FALHA, OK, PENDENTE, REVER
from unisul.robot.local import bloquear, diretorio


class Despacho(QObject):
    mudou = Signal()
    vai_usar_tela = Signal()
    aviso = Signal(str)
    terminou = Signal(str, str)

    def __init__(self, fila):
        super().__init__()
        self.fila = fila
        self.tarefa = None
        self.processo = None
        self.pausado = fila.pausada()
        self.sinal = None

    def iniciar(self):
        if self.tarefa or self.pausado:
            return
        pendentes = self.fila.tarefas()
        if not pendentes:
            return
        try:
            bloqueio = bloquear("executor")
        except BlockingIOError:
            self.aviso.emit("Aguardando outra execução terminar…")
            return
        bloqueio.unlock()
        t = self.fila.retirar()
        if not t:
            return
        self.tarefa = t
        self.ultimo = {}
        self.sinal = diretorio() / ("parar-" + t["controle"])
        self.erro = ""
        self.detalhe = ""
        self.mudou.emit()
        try:
            f = self.fila.fluxo(t["fluxo"])
            if f["bloqueado"]:
                raise ValueError("Confira o cadastro antes de continuar.")
            c = json.loads(f["config"])
            args = [
                "-E",
                "-B",
                "-u",
                "-m",
                "unisul.robot",
                "executar",
                c["arquivo"],
                "--confirmar",
                "--controle",
                t["controle"],
                "--assinatura",
                c["assinatura"],
            ]
            for k in ("pasta", "planilha"):
                if c[k]:
                    args.extend(["--" + k, c[k]])
            if t["origem"] != "Manual":
                args.append("--agendado")
            if c["visivel"]:
                args.append("--visivel")
            if not c["log"]:
                args.append("--sem-log")
            proc = self.processo = QProcess(self)
            proc.setWorkingDirectory(str(RAIZ))
            proc.readyReadStandardOutput.connect(self.ler)
            proc.readyReadStandardError.connect(self.ler_erro)
            proc.finished.connect(self.fim)
            proc.errorOccurred.connect(self.falhou)
            self.aviso.emit(
                "Iniciando "
                + t["nome"]
                + (" • Focalize o aplicativo de destino em 3 s." if c["tela"] else "…")
            )
            if c["tela"]:
                self.vai_usar_tela.emit()
            proc.start(sys.executable, args)
        except Exception as exc:
            self.concluir(REVER, str(exc))

    def ler(self):
        while self.processo and self.processo.canReadLine():
            linha = bytes(self.processo.readLine())
            try:
                d = json.loads(linha)
                if isinstance(d, dict) and d.get("evento") in (
                    "inicio",
                    "passo",
                    "fim",
                    "erro",
                    "ocupado",
                ):
                    self.ultimo = d
                    if d["evento"] == "passo":
                        self.aviso.emit(self.tarefa["nome"] + " • " + d["mensagem"])
            except (ValueError, UnicodeError):
                continue

    def ler_erro(self):
        if self.processo:
            self.erro = (
                self.erro
                + bytes(self.processo.readAllStandardError()).decode(errors="replace")
            )[-1000:]

    def falhou(self, erro):
        if erro == QProcess.FailedToStart and self.tarefa:
            self.concluir(REVER, self.processo.errorString())

    def fim(self, codigo, saida):
        if not self.tarefa:
            return
        self.ler()
        d = self.ultimo
        msg = d.get("mensagem", "")
        if saida != QProcess.NormalExit or d.get("evento") not in (
            "fim",
            "erro",
            "ocupado",
        ):
            self.concluir(
                REVER,
                "O executor encerrou sem confirmar o resultado. Confira o destino. "
                + self.erro[-350:],
            )
            return
        estado = {0: OK, 1: FALHA, 2: REVER, 75: PENDENTE, 130: CANCELADO}.get(
            codigo, REVER
        )
        if d.get("revisar"):
            estado = REVER
        if estado == PENDENTE and self.sinal.exists():
            estado = CANCELADO
        self.concluir(estado, msg, d.get("log"))

    def concluir(self, estado, msg, log=None):
        t = self.tarefa
        self.fila.finalizar(t, estado, msg, log)
        if self.processo:
            self.processo.deleteLater()
        self.processo = self.tarefa = None
        try:
            self.sinal.unlink(missing_ok=True)
        except OSError as exc:
            msg += f" • Falha ao limpar pedido de parada. {exc}"
        self.mudou.emit()
        resumo = msg if estado == OK else f"{estado} • {msg}"
        self.aviso.emit(f"{t['nome']} • {resumo}")
        if estado != PENDENTE:
            self.terminou.emit(t["nome"], estado)

    def parar(self):
        if self.tarefa:
            try:
                self.sinal.touch()
            except OSError as exc:
                self.aviso.emit(f"Não foi possível enviar a parada. {exc}")
                return
            self.fila.parar(self.tarefa["id"])
            self.aviso.emit("Interrompendo… Aguarde o encerramento do executor.")
            self.mudou.emit()
