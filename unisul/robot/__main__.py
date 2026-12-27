"""Interface de terminal e processo executor do Unisul Robot."""

import argparse
import json
import os
import re
import signal
import sys

from PySide6.QtCore import QCoreApplication, QTimer

from unisul.caminhos import RAIZ
from unisul.dados.registros import ArquivoLogs
from unisul.motor.executar import Execucao
from unisul.robot.local import bloquear, diretorio
from unisul.robot.plano import carregar


def emitir(evento, mensagem, **extra):
    from unisul.dados.registros import proteger
    print(
        json.dumps(
            dict(evento=evento, mensagem=proteger(mensagem), **extra), ensure_ascii=True
        ),
        flush=True,
    )


def executar(args, plano):
    trava = bloquear("executor")
    parar = diretorio() / ("parar-" + args.controle) if args.controle else None
    try:
        if parar and parar.exists():
            emitir("fim", "Cancelado antes do início.")
            return 130
        dados, lote, tabela = plano.dados()
        job = Execucao(
            plano.passos,
            dados,
            lote=lote,
            tabela=tabela,
            pasta=plano.pasta,
            sem_tela=not (plano.tela or args.visivel),
        )
        if args.comando == "validar":
            emitir(
                "valido",
                plano.nome,
                modo=plano.modo,
                avisos=plano.riscos,
                registros=len(dados),
                pendentes=len(lote.pendentes) if lote else None,
            )
            return 0
        if not args.confirmar:
            raise ValueError(
                "Revise o fluxo com validar e use --confirmar para executar."
            )
        if args.agendado and (plano.tela or args.visivel):
            from unisul.robot.sessao import conferir

            conferir(plano)
            # Além da validação inicial, recuse entrada se a sessão for bloqueada.
            job.guarda_studio = lambda ponto: conferir(plano)

        def concluir(ok, texto):
            chave = None
            if not args.sem_log:
                try:
                    chave = ArquivoLogs().salvar(plano.nome, job.historico, ok)
                except Exception as exc:
                    texto += f" • Histórico indisponível. {exc}"
            cancelado = job.cancelado or job.interrompida
            emitir(
                "fim", texto, log=chave, revisar=bool(lote and lote.atual is not None)
            )
            QCoreApplication.exit(130 if cancelado else 0 if ok else 1)

        job.progresso.connect(lambda msg: emitir("passo", msg))
        job.fim.connect(concluir)
        for sig in (signal.SIGINT, signal.SIGTERM):
            signal.signal(sig, lambda *_: job.solicitar_parada())
        vigia = QTimer()
        if parar:

            def verificar():
                if parar.exists():
                    job.solicitar_parada()

            vigia.timeout.connect(verificar)
            vigia.start(100)
        emitir("inicio", plano.nome, modo=plano.modo)
        job.iniciar(3 if plano.tela else 0)
        return QCoreApplication.exec()
    finally:
        trava.unlock()
        if parar:
            parar.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(
        description="Unisul Robot • sem argumentos abre a central"
    )
    parser.add_argument(
        "comando",
        nargs="?",
        choices=["painel", "validar", "executar"],
        default="painel",
    )
    parser.add_argument("fluxo", nargs="?")
    parser.add_argument("--planilha", help="CSV ou XLSX que substitui a fonte do JSON")
    parser.add_argument("--pasta", help="Pasta autorizada para operações de arquivo")
    parser.add_argument(
        "--confirmar",
        action="store_true",
        help="Autoriza executar o fluxo e seus efeitos reais",
    )
    parser.add_argument(
        "--visivel", action="store_true", help="Mostrar a janela do navegador"
    )
    parser.add_argument(
        "--sem-log",
        action="store_true",
        help="Não salvar eventos no histórico do Studio",
    )
    parser.add_argument("--controle", help=argparse.SUPPRESS)
    parser.add_argument("--assinatura", help=argparse.SUPPRESS)
    parser.add_argument("--agendado", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--login", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.comando == "painel":
        from unisul.robot.painel import iniciar

        return iniciar(args.login)
    if not args.fluxo or (
        args.controle and not re.fullmatch("[a-f0-9]{32}", args.controle)
    ):
        parser.error("Indique o caminho do fluxo JSON.")
    try:
        plano = carregar(args.fluxo, args.planilha, args.pasta, args.assinatura)
        if args.agendado and (plano.tela or args.visivel):
            from unisul.robot.sessao import conferir

            conferir(plano)
        if plano.tela or args.visivel:
            if sys.platform.startswith("linux") and (
                not os.environ.get("DISPLAY")
                or os.getenv("XDG_SESSION_TYPE") == "wayland"
            ):
                raise ValueError("Este fluxo exige uma sessão Linux X11 ativa.")
            from PySide6.QtWidgets import QApplication

            app = QApplication(["Unisul Robot"])
            app.setQuitOnLastWindowClosed(False)
        else:
            app = QCoreApplication(["Unisul Robot"])
        app.setApplicationName("Unisul RPA")
        from atualizar import sessao

        registro = sessao(RAIZ)
        try:
            return executar(args, plano)
        finally:
            registro.unlock()
    except BlockingIOError as exc:
        emitir("ocupado", exc)
        return 75
    except Exception as exc:
        emitir("erro", str(exc) or type(exc).__name__)
        return 2


if __name__ == "__main__":
    sys.exit(main())
