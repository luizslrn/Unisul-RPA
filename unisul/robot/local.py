"""Recursos compartilhados pelas instâncias do mesmo usuário."""

import json
import os
import sqlite3
import sys
from contextlib import closing
from hashlib import sha256
from pathlib import Path
from time import sleep

from PySide6.QtCore import QLockFile
from PySide6.QtNetwork import QLocalServer, QLocalSocket

from unisul.dados.registros import caminho


def pasta_robot():
    return caminho().parent.parent / "Robot"


def diretorio():
    raiz = pasta_robot()
    # Desde o Python 3.13, 0700 aplica uma ACL especial no Windows.
    # Herdar as permissões da pasta privada do perfil, como no restante do AppData.
    if sys.platform == "win32":
        raiz.mkdir(parents=True, exist_ok=True)
    else:
        raiz.mkdir(mode=0o700, parents=True, exist_ok=True)
    return raiz


def bloquear(nome):
    arquivo = diretorio() / (nome + ".lock")
    trava = QLockFile(str(arquivo))
    trava.setStaleLockTime(0)
    if trava.tryLock(0):
        return trava
    erro = trava.error()
    if erro == QLockFile.LockError.LockFailedError:
        pid, _, _ = trava.getLockInfo()
        if pid > 0:
            raise BlockingIOError(
                f"Outra instância está usando {arquivo.name} (PID {pid})."
            )
        # Uma gravação negada também pode ser reportada como LockFailedError.
        if not arquivo.exists():
            raise PermissionError(f"Não foi possível criar o bloqueio em {arquivo}.")
        raise OSError(f"Não foi possível identificar quem está usando {arquivo}.")
    if erro == QLockFile.LockError.PermissionError:
        raise PermissionError(f"Sem permissão para criar ou abrir {arquivo}.")
    raise OSError(
        f"Não foi possível bloquear {arquivo}. Confira o espaço e a permissão de gravação."
    )


def nome_canal():
    pasta = os.path.normcase(str(pasta_robot()))
    return "unisul-robot-" + sha256(os.fsencode(pasta)).hexdigest()[:24]


def ouvir_pedidos(janela):
    """O único pedido aceito é apresentar a janela desta conta."""
    servidor = QLocalServer(janela)
    servidor.setSocketOptions(QLocalServer.UserAccessOption)
    nome = nome_canal()
    # Só o titular de central.lock pode retirar um socket Unix órfão.
    if sys.platform != "win32":
        QLocalServer.removeServer(nome)

    def atender():
        while servidor.hasPendingConnections():
            conexao = servidor.nextPendingConnection()
            conexao.disconnected.connect(conexao.deleteLater)
            janela.exibir()
            conexao.write(b"ok")
            conexao.disconnectFromServer()

    servidor.newConnection.connect(atender)
    if not servidor.listen(nome):
        janela.status("Para reabrir o Robot, use a bandeja. " + servidor.errorString())
    return servidor


def pedir_janela():
    # Na abertura simultânea, o primeiro processo pode ainda estar montando a UI.
    for tentativa in range(15):
        canal = QLocalSocket()
        canal.connectToServer(nome_canal())
        if canal.waitForConnected(100):
            if canal.bytesAvailable() or canal.waitForReadyRead(2000):
                return bytes(canal.readAll()) == b"ok"
            return False
        if tentativa < 14:
            sleep(0.1)
    return False


def precisa_revisao(arquivo, resumo):
    """Consulta opcional após salvar, sem criar nem alterar um cadastro."""
    try:
        base = pasta_robot() / "central.sqlite3"
        if not base.is_file():
            return False
        uri = base.as_uri() + "?mode=ro"
        with closing(sqlite3.connect(uri, uri=True, timeout=0.1)) as db:
            for (json_fluxo,) in db.execute("SELECT config FROM fluxos"):
                config = json.loads(json_fluxo)
                if (
                    os.path.normcase(config["arquivo"])
                    == os.path.normcase(Path(arquivo).resolve())
                    and config["assinatura"] != resumo.hex()
                ):
                    return True
    except (OSError, sqlite3.Error, ValueError, KeyError, TypeError, RuntimeError):
        # A indisponibilidade do Robot não invalida o salvamento do Studio.
        return False
    return False
