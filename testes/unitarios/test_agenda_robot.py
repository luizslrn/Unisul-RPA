import tempfile
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from unisul.robot.agenda import (
    DIARIA,
    INTERVALO,
    LOGIN,
    MENSAL,
    SEMANAL,
    UNICA,
    UTEIS,
    proxima,
)
from unisul.robot.fila import CANCELADO, OK, PENDENTE, REVER, Fila, instante
from unisul.robot.login import entrada
from unisul.robot.sessao import conferir


class Agendamento(TestCase):
    def setUp(self):
        self.agora = datetime(2026, 1, 30, 15, 0)
        self.f = Fila(":memory:")
        self.addCleanup(self.f.db.close)

    def cadastro(self, nome="A", tipo=INTERVALO, quando=0):
        regra = dict(tipo=tipo, hora="15:00", data="2026-01-30", minutos=1)
        return self.f.salvar(
            dict(nome=nome, ativo=True, regra=regra),
            proxima=None
            if tipo == LOGIN
            else instante(self.agora + timedelta(seconds=quando)),
        )

    def test_regras(self):
        def calcular(tipo, **kw):
            return proxima(dict(tipo=tipo, hora="15:00", **kw), self.agora)

        self.assertEqual(calcular(DIARIA), datetime(2026, 1, 31, 15))
        self.assertEqual(calcular(UTEIS), datetime(2026, 2, 2, 15))
        self.assertEqual(calcular(SEMANAL, semana=4), datetime(2026, 2, 6, 15))
        self.assertEqual(calcular(MENSAL, dia=30), datetime(2026, 3, 30, 15))
        self.assertEqual(calcular(INTERVALO, minutos=10), datetime(2026, 1, 30, 15, 10))
        self.assertIsNone(calcular(UNICA, data="2026-01-30"))

    def test_uma_vez_e_login(self):
        i = self.cadastro(tipo=UNICA)
        self.cadastro("B", LOGIN)
        self.assertFalse(self.f.vencer(self.agora - timedelta(seconds=1)))
        self.assertTrue(self.f.vencer(self.agora))
        self.assertFalse(self.f.fluxo(i)["ativo"])
        self.assertFalse(self.f.vencer(self.agora))
        self.f.vencer(self.agora, login=True)
        self.assertEqual([t["origem"] for t in self.f.tarefas()], ["Agenda", "Login"])

    def test_sem_sobreposicao(self):
        i = self.cadastro()
        self.f.vencer(self.agora)
        t = self.f.retirar()
        with self.assertRaises(ValueError):
            self.f.enfileirar(i)
        self.f.vencer(self.agora + timedelta(minutes=1))
        self.assertEqual(len(self.f.tarefas()), 1)
        self.f.finalizar(t, PENDENTE, "Ocupado")
        self.f.finalizar(self.f.retirar(), OK, "")
        self.f.vencer(self.agora + timedelta(minutes=2))
        self.assertEqual(len(self.f.tarefas()), 1)

    def test_perdida(self):
        i = self.cadastro(quando=-61)
        self.f.vencer(self.agora)
        self.assertFalse(self.f.tarefas())
        self.assertEqual(self.f.tarefas(True)[0]["estado"], REVER)
        self.assertTrue(self.f.fluxo(i)["bloqueado"])
        self.assertFalse(self.f.vencer(self.agora + timedelta(minutes=3)))

    def test_parar_ou_cancelar(self):
        i = self.cadastro()
        tid = self.f.enfileirar(i)
        self.f.cancelar(tid)
        self.assertFalse(self.f.fluxo(i)["bloqueado"])
        self.f.enfileirar(i)
        t = self.f.retirar()
        self.f.parar(t["id"])
        self.f.finalizar(t, CANCELADO, "")
        self.assertTrue(self.f.fluxo(i)["bloqueado"])

    def test_reabrir(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "central.db"
            f = Fila(path)
            ids = [f.salvar(dict(nome=x)) for x in "AB"]
            for i in ids:
                f.enfileirar(i)
            f.retirar()
            f.db.close()
            f = Fila(path)
            try:
                self.assertEqual(f.recuperar(), 2)
                self.assertEqual(f.recuperar(), 0)
                self.assertFalse(f.tarefas())
                with self.assertRaises(ValueError):
                    f.enfileirar(ids[0])
                f.salvar(dict(nome="A"), ids[0])
                f.enfileirar(ids[0])
            finally:
                f.db.close()

    def test_sessao_e_dialogos(self):
        with patch("unisul.robot.sessao.desbloqueada", return_value=False):
            with self.assertRaisesRegex(ValueError, "desbloqueada"):
                conferir(SimpleNamespace(tipos={"key"}))
            with self.assertRaisesRegex(ValueError, "manual"):
                conferir(SimpleNamespace(tipos={"message"}))

    def test_atalho_linux(self):
        self.assertIn(
            'Exec="/Área do usuário/10%%" "--robot-login"',
            entrada(["/Área do usuário/10%", "--robot-login"]),
        )

    def test_dois_anos_de_agenda(self):
        i = self.cadastro(tipo=DIARIA)
        for dias in range(731):
            horario = self.agora + timedelta(days=dias)
            self.assertTrue(self.f.vencer(horario))
            self.assertFalse(self.f.vencer(horario))
            t = self.f.retirar()
            self.assertEqual(t["fluxo"], i)
            self.f.finalizar(t, OK, "Fim")
        self.assertEqual(
            self.f.db.execute("SELECT COUNT(*) FROM tarefas").fetchone()[0], 731
        )
        self.assertEqual(len(self.f.tarefas(True)), 250)

    def test_pausa_e_revisao_apos_salvar(self):
        from unisul.robot.local import precisa_revisao
        from contextlib import closing

        with tempfile.TemporaryDirectory() as raiz:
            d = Path(raiz)
            (d / "Robot").mkdir()
            db = d / "Robot" / "central.sqlite3"
            with closing(Fila(db).db) as banco:
                self.assertFalse(banco.execute("SELECT * FROM preferencias").fetchone())
            f = Fila(db)
            f.pausar(True)
            fluxo = d / "ação.json"
            f.salvar(dict(nome="A", arquivo=str(fluxo.resolve()), assinatura="0102"))
            f.db.close()
            with patch(
                "unisul.robot.local.caminho", return_value=d / "Historico" / "x"
            ):
                self.assertFalse(precisa_revisao(fluxo, bytes.fromhex("0102")))
                self.assertTrue(precisa_revisao(fluxo, bytes.fromhex("0203")))
            f = Fila(db)
            self.assertTrue(f.pausada())
            f.pausar(False)
            self.assertFalse(f.pausada())
            f.db.close()
