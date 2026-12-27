"""Fila persistente. A interface é o único produtor e despacha um processo por vez."""

import json
import sqlite3
from datetime import datetime
from uuid import uuid4

from .agenda import LOGIN, UNICA, proxima

PENDENTE = "Pendente"
RODANDO = "Executando"
PARANDO = "Interrompendo"
OK = "Concluído"
FALHA = "Falhou"
CANCELADO = "Cancelado"
REVER = "Requer atenção"
ATIVOS = (PENDENTE, RODANDO, PARANDO)


def instante(agora=None):
    return (agora or datetime.now()).isoformat(timespec="seconds")


class Fila:
    def __init__(self, path):
        self.db = db = sqlite3.connect(path, timeout=3)
        db.row_factory = sqlite3.Row
        db.executescript("""
        CREATE TABLE IF NOT EXISTS preferencias(chave TEXT PRIMARY KEY,valor INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS fluxos(
            id INTEGER PRIMARY KEY AUTOINCREMENT,nome TEXT NOT NULL COLLATE NOCASE UNIQUE,
            config TEXT NOT NULL, ativo INTEGER NOT NULL, proxima TEXT, bloqueado INTEGER NOT NULL DEFAULT 0);
        CREATE TABLE IF NOT EXISTS tarefas(
            id INTEGER PRIMARY KEY AUTOINCREMENT, fluxo INTEGER NOT NULL,nome TEXT NOT NULL,
            origem TEXT,estado TEXT,criada TEXT,inicio TEXT,fim TEXT,controle TEXT,
            mensagem TEXT,log INTEGER);
        CREATE INDEX IF NOT EXISTS por_fluxo ON tarefas(fluxo,id);
        CREATE INDEX IF NOT EXISTS por_estado ON tarefas(estado,id);
        CREATE UNIQUE INDEX IF NOT EXISTS pendente_unica ON tarefas(fluxo) WHERE estado='Pendente';
        """)

    def pausada(self):
        item = self.db.execute(
            "SELECT valor FROM preferencias WHERE chave='pausa'"
        ).fetchone()
        return bool(item and item[0])

    def pausar(self, ativo):
        with self.db:
            self.db.execute(
                "INSERT OR REPLACE INTO preferencias VALUES('pausa',?)", (bool(ativo),)
            )

    def fluxos(self):
        return self.db.execute("""SELECT f.*,
          (SELECT estado FROM tarefas WHERE fluxo=f.id ORDER BY id DESC LIMIT 1) ultima,
          (SELECT inicio FROM tarefas WHERE fluxo=f.id AND inicio IS NOT NULL ORDER BY id DESC LIMIT 1) quando
          FROM fluxos f ORDER BY nome""").fetchall()

    def fluxo(self, i):
        r = self.db.execute("SELECT * FROM fluxos WHERE id=?", (i,)).fetchone()
        if not r:
            raise ValueError("Automação removida.")
        return r

    def livre(self, i):
        if self.db.execute(
            "SELECT 1 FROM tarefas WHERE fluxo=? AND estado IN (?,?,?)", (i, *ATIVOS)
        ).fetchone():
            raise ValueError("Conclua ou cancele as tarefas desta automação primeiro.")

    def salvar(self, c, i=None, proxima=None):
        nome = c["nome"].strip()
        if not nome:
            raise ValueError("Informe o nome da automação.")
        valores = (
            nome,
            json.dumps(c, ensure_ascii=False),
            bool(c.get("ativo")),
            proxima,
        )
        with self.db:
            if i is not None:
                self.livre(i)
                self.db.execute(
                    "UPDATE fluxos SET nome=?,config=?,ativo=?,proxima=?,bloqueado=0 WHERE id=?",
                    (*valores, i),
                )
                return i
            return self.db.execute(
                "INSERT INTO fluxos(nome,config,ativo,proxima) VALUES(?,?,?,?)", valores
            ).lastrowid

    def excluir(self, i):
        with self.db:
            self.livre(i)
            self.db.execute("DELETE FROM fluxos WHERE id=?", (i,))

    def tarefas(self, historico=False):
        filtro = "NOT IN" if historico else "IN"
        ordem = "DESC LIMIT 250" if historico else "ASC"
        return self.db.execute(
            f"SELECT * FROM tarefas WHERE estado {filtro} (?,?,?) ORDER BY id {ordem}",
            ATIVOS,
        ).fetchall()

    def inserir(self, i, origem, agora=None):
        f = self.fluxo(i)
        if f["bloqueado"]:
            raise ValueError(
                "Confira o último resultado e salve novamente o cadastro antes de executar."
            )
        self.livre(i)
        return self.db.execute(
            "INSERT INTO tarefas(fluxo,nome,origem,estado,criada,controle,mensagem) VALUES(?,?,?,?,?,?,?)",
            (i, f["nome"], origem, PENDENTE, instante(agora), uuid4().hex, ""),
        ).lastrowid

    def enfileirar(self, i):
        with self.db:
            return self.inserir(i, "Manual")

    def retirar(self):
        with self.db:
            t = self.db.execute(
                "SELECT * FROM tarefas WHERE estado=? ORDER BY id LIMIT 1", (PENDENTE,)
            ).fetchone()
            if t:
                self.db.execute(
                    "UPDATE tarefas SET estado=?,inicio=? WHERE id=?",
                    (RODANDO, instante(), t["id"]),
                )
            return t

    def cancelar(self, id):
        with self.db:
            self.db.execute(
                "UPDATE tarefas SET estado=?,fim=?,mensagem=? WHERE id=? AND estado=?",
                (CANCELADO, instante(), "Cancelado antes do início.", id, PENDENTE),
            )

    def parar(self, id):
        with self.db:
            self.db.execute(
                "UPDATE tarefas SET estado=? WHERE id=? AND estado=?",
                (PARANDO, id, RODANDO),
            )

    def finalizar(self, t, estado, msg, log=None):
        with self.db:
            if estado == PENDENTE:
                # Outro executor está ativo. A tarefa não chegou a iniciar.
                self.db.execute(
                    "UPDATE tarefas SET estado=?,inicio=NULL WHERE id=?",
                    (estado, t["id"]),
                )
                return
            self.db.execute(
                "UPDATE tarefas SET estado=?,fim=?,mensagem=?,log=? WHERE id=?",
                (estado, instante(), msg[:3000], log, t["id"]),
            )
            if estado in (REVER, FALHA, CANCELADO):
                self.db.execute(
                    "UPDATE fluxos SET bloqueado=1 WHERE id=?", (t["fluxo"],)
                )
                self.db.execute(
                    "UPDATE tarefas SET estado=?,fim=?,mensagem=? WHERE fluxo=? AND estado=?",
                    (
                        REVER,
                        instante(),
                        "Execução anterior não concluída.",
                        t["fluxo"],
                        PENDENTE,
                    ),
                )

    def recuperar(self):
        with self.db:
            linhas = self.tarefas()
            for t in linhas:
                self.db.execute(
                    "UPDATE tarefas SET estado=?,fim=?,mensagem=? WHERE id=?",
                    (
                        REVER,
                        instante(),
                        "Robot encerrado com tarefa em aberto. Confira o destino antes de reagendar.",
                        t["id"],
                    ),
                )
                self.db.execute(
                    "UPDATE fluxos SET bloqueado=1 WHERE id=?", (t["fluxo"],)
                )
            return len(linhas)

    def vencer(self, agora=None, login=False):
        """Enfileira e avança o calendário na mesma transação, sem acumular repetições."""
        agora = (agora or datetime.now()).replace(microsecond=0)
        mudou = False
        with self.db:
            fluxos = self.db.execute(
                """SELECT * FROM fluxos WHERE ativo=1 AND bloqueado=0
              AND (proxima<=? OR (proxima IS NULL AND ?)) ORDER BY proxima,id""",
                (instante(agora), login),
            ).fetchall()
            for f in fluxos:
                i = f["id"]
                regra = json.loads(f["config"])["regra"]
                tipo = regra["tipo"]
                if tipo == LOGIN and not login:
                    continue
                perdeu = (
                    tipo != LOGIN
                    and (agora - datetime.fromisoformat(f["proxima"])).total_seconds()
                    > 60
                )
                novo = proxima(regra, agora)
                self.db.execute(
                    "UPDATE fluxos SET proxima=?, ativo=? WHERE id=?",
                    (instante(novo) if novo else None, tipo != UNICA, i),
                )
                mudou = True
                if self.db.execute(
                    "SELECT 1 FROM tarefas WHERE fluxo=? AND estado IN (?,?,?)",
                    (i, *ATIVOS),
                ).fetchone():
                    continue
                tarefa = self.inserir(i, "Login" if tipo == LOGIN else "Agenda", agora)
                if perdeu:
                    self.db.execute(
                        "UPDATE tarefas SET estado=?,fim=?,mensagem=? WHERE id=?",
                        (
                            REVER,
                            instante(agora),
                            "Horário perdido em "
                            + f["proxima"]
                            + ". A tarefa não foi executada. Confira a agenda.",
                            tarefa,
                        ),
                    )
                    self.db.execute("UPDATE fluxos SET bloqueado=1 WHERE id=?", (i,))
        return mudou
