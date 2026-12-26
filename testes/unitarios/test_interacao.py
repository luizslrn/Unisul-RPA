"""Esquema, níveis e armazenamento. Não requer desktop."""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
import csv
from unisul.dados.registros import ArquivoLogs, Historico, NIVEIS, exportar
from unisul.motor.fluxo import novo, validar
from unisul.motor.contrato import serializar
from unisul.motor.interacao import Senha, opcoes, publicos, MASCARA
from unisul.motor.executar import Execucao
from unisul.motor.logica import substituir_vars


class TestInteracao(TestCase):
    def test_legado(self):
        passos = [
            {"tipo": "message", "texto": "Olá"},
            {"tipo": "input", "texto": "Nome?", "nome": "nome"},
        ]
        self.assertEqual(validar(passos), passos)

    def test_formato(self):
        p = [
            dict(
                novo("input"),
                texto="Unidade",
                entrada="Escolha",
                opcoes="A|B",
                estado="situacao",
            ),
            dict(
                novo("message"),
                texto="Confirmar?",
                nome="decisao",
                fechar_s=30,
                botoes="Sim / Não",
                cancelar="Continuar",
                frente=True,
            ),
        ]
        self.assertEqual(validar(serializar(p)), p)
        for invalido in (
            dict(p[0], estado="resposta"),
            dict(p[0], opcoes="A|A"),
            dict(p[0], opcoes=""),
            dict(p[1], fechar_s=-1),
            dict(p[1], fechar_s=True),
            dict(p[1], botoes="X"),
            dict(p[1], cancelar="Sim"),
            dict(novo("log"), nivel="X", texto="erro"),
        ):
            with self.subTest(invalido=invalido), self.assertRaises(ValueError):
                validar([invalido])

    def test_escolhas(self):
        self.assertEqual(
            opcoes("{{itens}}", dict(itens=["A", "B", "C"])), ["A", "B", "C"]
        )
        self.assertEqual(opcoes(" {{x}} | Sul", dict(x="Norte")), ["Norte", "Sul"])
        with self.assertRaises(ValueError):
            opcoes("A||B", {})

    def test_senha(self):
        s = Senha("marcador_interno")
        self.assertEqual(publicos({"s": s}), {"s": MASCARA})
        self.assertEqual(substituir_vars("{{s}}", {"s": s}), MASCARA)
        self.assertNotIn("marcador_interno", repr([s]))
        s.apagar()
        self.assertEqual(s.preencher(), "")

    @patch("unisul.motor.executar.Entrada")
    def test_niveis_nao_param_o_fluxo(self, _):
        passos = [dict(novo("log"), nivel=n, texto="Nota {{ID}}") for n in NIVEIS]
        passos.append(dict(novo("log"), privado=True, texto="{{dado}}"))
        job = Execucao(passos, [dict(ID="123", dado="protegido")])
        try:
            list(job.fluxo)
        finally:
            job.pool.shutdown()
        self.assertEqual([x.nivel for x in job.historico.eventos], NIVEIS + ["Info"])
        self.assertEqual(job.historico.eventos[0].mensagem, "Nota 123")
        self.assertEqual(job.historico.eventos[0].passo, "1")
        self.assertNotIn("protegido", repr(job.historico))
        self.assertNotIn("protegido", repr(job.historico.eventos))

    def test_retencao_e_exclusao(self):
        with TemporaryDirectory() as tmp:
            arq = Path(tmp) / "historico.sqlite3"
            banco = ArquivoLogs(arq)
            self.assertEqual(banco.listar(), [])
            self.assertFalse(arq.exists())
            h = Historico()
            h.append("Registro 1 • Passo 9 • Ação")
            chaves = [banco.salvar(f"Pedido {i}", h, True) for i in range(51)]
            banco = ArquivoLogs(arq)
            self.assertEqual(len(banco.listar()), 50)
            self.assertEqual(banco.ler(chaves[0]), [])
            self.assertEqual(banco.ler(chaves[-1]), h.eventos)
            banco.excluir(chaves[-1])
            self.assertEqual(banco.ler(chaves[-1]), [])

    def test_limite_de_eventos(self):
        with (
            TemporaryDirectory() as tmp,
            patch("unisul.dados.registros.MAX_EVENTOS", 2),
        ):
            banco = ArquivoLogs(Path(tmp) / "teste.sqlite")
            h = Historico()
            for n in range(4):
                h.append(str(n))
            r = banco.ler(banco.salvar("Fluxo", h, False))
            self.assertEqual(r[0].nivel, "Warn")
            self.assertEqual([x.mensagem for x in r[1:]], ["2", "3"])

    def test_csv(self):
        with TemporaryDirectory() as tmp:
            h = Historico()
            h.mensagem("=2+2", "Warn", 1, "Registro 1 • ")
            h.mensagem('ação "A";\nsegunda linha', "Info", 2, "")
            path = Path(tmp) / "eventos.csv"
            exportar(path, h.eventos)
            with path.open(encoding="utf-8-sig", newline="") as f:
                linhas = list(csv.reader(f, delimiter=";"))
            self.assertEqual(linhas[1][1:], ["Warn", "1", "Registro 1", "'=2+2"])
            self.assertEqual(linhas[2][-1], h.eventos[1].mensagem)
