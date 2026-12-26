"""Eventos em memória e arquivo local opcional, com retenção por execução."""

import csv
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
import re
import sqlite3
from PySide6.QtCore import QStandardPaths

NIVEIS = ["Info", "Trace", "Warn", "Error", "Fatal"]
COLUNAS = ("Horário", "Nível", "Passo", "Contexto", "Mensagem")
MAX_EXECUCOES = 50
MAX_EVENTOS = 20000


@dataclass(frozen=True)
class Evento:
    hora: str
    nivel: str
    passo: str
    contexto: str
    mensagem: str

    def campos(self):
        return (self.hora, self.nivel, self.passo, self.contexto, self.mensagem)


class Historico(list):
    """Preserva a lista textual usada pelos fluxos e testes anteriores."""

    def __init__(self):
        super().__init__()
        self.eventos = []
        self.inicio = datetime.now().astimezone().isoformat(timespec="seconds")

    def registrar(self, mensagem, nivel="Info", passo="", contexto=""):
        if nivel not in NIVEIS:
            raise ValueError("Nível de log inválido.")
        texto = str(mensagem)
        if len(texto) > 10000:
            texto = texto[:9980] + "… [truncado]"
        hora = datetime.now().astimezone().isoformat(timespec="milliseconds")
        self.eventos.append(
            Evento(hora, nivel, str(passo), contexto.strip(" •"), texto)
        )

    def append(self, texto, nivel="Info"):
        super().append(texto)
        partes = re.match(r"^(.*?)Passo (\d+) • (.*)$", texto, re.S)
        if partes:
            self.registrar(partes[3], nivel, partes[2], partes[1])
        else:
            self.registrar(texto, nivel)

    def mensagem(self, texto, nivel, passo, contexto):
        self.registrar(texto, nivel, passo, contexto)
        super().append(
            f"{contexto}Passo {passo} • {nivel} • {self.eventos[-1].mensagem}"
        )


def caminho():
    raiz = QStandardPaths.writableLocation(QStandardPaths.AppLocalDataLocation)
    if not raiz:
        raise OSError("Pasta de dados indisponível.")
    return Path(raiz) / "Historico" / "execucoes.sqlite3"


class ArquivoLogs:
    def __init__(self, arquivo=None):
        self.arquivo = Path(arquivo) if arquivo else caminho()

    def abrir(self):
        self.arquivo.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        db = sqlite3.connect(self.arquivo, timeout=1)
        try:
            db.execute("PRAGMA foreign_keys=ON")
            db.execute(
                "CREATE TABLE IF NOT EXISTS execucoes(id INTEGER PRIMARY KEY, inicio TEXT, fluxo TEXT, sucesso INTEGER)"
            )
            db.execute(
                "CREATE TABLE IF NOT EXISTS eventos(execucao INTEGER REFERENCES execucoes(id) ON DELETE CASCADE, hora TEXT,nivel TEXT,passo TEXT,contexto TEXT,mensagem TEXT)"
            )
            db.execute("CREATE INDEX IF NOT EXISTS idx_exec ON eventos(execucao)")
        except Exception:
            db.close()
            raise
        return db

    def salvar(self, fluxo, historico, sucesso):
        eventos = historico.eventos
        if len(eventos) > MAX_EVENTOS:
            eventos = [
                Evento(
                    historico.inicio,
                    "Warn",
                    "",
                    "",
                    f"Exibindo os últimos {MAX_EVENTOS} eventos.",
                )
            ] + eventos[-MAX_EVENTOS:]
        with closing(self.abrir()) as db, db:
            chave = db.execute(
                "INSERT INTO execucoes(inicio,fluxo,sucesso) VALUES (?,?,?)",
                (historico.inicio, fluxo, int(sucesso)),
            ).lastrowid
            db.executemany(
                "INSERT INTO eventos VALUES (?,?,?,?,?,?)",
                ((chave, *e.campos()) for e in eventos),
            )
            db.execute(
                "DELETE FROM execucoes WHERE id NOT IN (SELECT id FROM execucoes ORDER BY id DESC LIMIT ?)",
                (MAX_EXECUCOES,),
            )
            return chave

    def listar(self):
        if not self.arquivo.exists():
            return []
        with closing(self.abrir()) as db:
            return db.execute(
                "SELECT id,inicio,fluxo,sucesso FROM execucoes ORDER BY id DESC"
            ).fetchall()

    def ler(self, chave):
        with closing(self.abrir()) as db:
            return [
                Evento(*row)
                for row in db.execute(
                    "SELECT hora,nivel,passo,contexto,mensagem FROM eventos WHERE execucao=? ORDER BY rowid",
                    (chave,),
                )
            ]

    def excluir(self, chave):
        with closing(self.abrir()) as db, db:
            db.execute("DELETE FROM execucoes WHERE id=?", (chave,))


def exportar(destino, eventos):
    def seguro(s):
        return (
            "'" + s
            if s.lstrip().startswith(("=", "+", "-", "@"))
            or s.startswith(("\t", "\r", "\n"))
            else s
        )

    with Path(destino).open("w", encoding="utf-8-sig", newline="") as arq:
        w = csv.writer(arq, delimiter=";", quoting=csv.QUOTE_ALL)
        w.writerow(COLUNAS)
        w.writerows([seguro(x) for x in e.campos()] for e in eventos)
