import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from openpyxl import load_workbook

from unisul.motor.executar import Execucao
from unisul.motor.fluxo import ler, novo, validar
from unisul.dados.notas import Lote, reais, selecionar

BASE = Path(__file__).resolve().parents[2] / "exemplos" / "notas.xlsx"


def bloco(**params):
    p = dict(
        novo("nfe"),
        texto="Nota confirmada",
        area=[20, 30, 200, 35],
        corpo=[dict(novo("key"), tecla="Enter")],
    )
    p.update(params)
    return p


class TestesNotas(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(shutil.copy(BASE, temp.name))

    def test_ordem_id_e_formulas(self):
        lote = Lote(self.path)
        self.addCleanup(lote.liberar)
        self.assertEqual([r["ID"] for r in lote.pendentes], ["1", "4"])
        a, b = lote.pendentes
        self.assertEqual((a["DataValidade"], a["Total"]), ("18/10/2026", "689133,08"))
        self.assertEqual((b["NumNota"], b["Total"]), ("001025", "1287,50"))
        lote.iniciar(a)
        with self.assertRaises(ValueError):
            lote.concluir(b, "OK")
        lote.concluir(a, "LANÇADO")
        self.assertEqual(lote.backup.read_bytes(), BASE.read_bytes())
        self.assertEqual([r["ID"] for r in Lote(self.path).pendentes], ["4"])
        lote.iniciar(b)
        lote.concluir(b, "OK")
        self.assertEqual(
            [r["Registro"] for r in ler(self.path)],
            ["LANÇADO", "Sim", "", "OK", "OK", "", "", ""],
        )
        self.assertEqual(ler(self.path)[0]["Total"], "689133.08")
        wb = load_workbook(self.path, read_only=True)
        try:
            self.assertEqual(wb.active["F2"].data_type, "f")
        finally:
            wb.close()
        self.assertEqual(Lote(self.path).pendentes, [])

    def test_simulacao(self):
        copia = Lote(self.path).simular("OK")
        self.assertEqual(self.path.read_bytes(), BASE.read_bytes())
        self.assertEqual(Lote(copia).pendentes, [])

    def test_gravacao_interrompida(self):
        lote = Lote(self.path)
        self.addCleanup(lote.liberar)
        a = lote.pendentes[0]
        lote.iniciar(a)
        with (
            patch("unisul.dados.notas.os.replace", side_effect=PermissionError),
            self.assertRaises(PermissionError),
        ):
            lote.concluir(a, "OK")
        self.assertEqual(BASE.read_bytes(), self.path.read_bytes())
        self.assertIn("ID 1", lote.aviso.read_text(encoding="utf-8"))
        with self.assertRaisesRegex(ValueError, "pendente"):
            Lote(self.path)

    def test_edicao_externa(self):
        lote = Lote(self.path)
        self.addCleanup(lote.liberar)
        a = lote.pendentes[0]
        lote.iniciar(a)
        novo_conteudo = BASE.read_bytes() + b" "
        self.path.write_bytes(novo_conteudo)
        with self.assertRaisesRegex(ValueError, "mudou"):
            lote.concluir(a, "OK")
        self.assertEqual(self.path.read_bytes(), novo_conteudo)

    def test_linhas_em_ordem_diferente(self):
        cab = ("ID", "NumNota", "DataValidade", "Total", "Registro")
        registros = [
            cab,
            (100, "123", "18/10/2026", 10, None),
            (None,) * 5,
            (99, "122", None, None, "qualquer texto"),
            (98, "121", None, None, 0),
            (97, "120", "20/10/2026", 0, ""),
            (96, "109", None, None, " "),
        ]
        _, ids, fila = selecionar(registros)
        self.assertEqual([r["ID"] for r in fila], ["100", "97"])
        self.assertEqual(ids["97"], 6)

    def test_ids_e_totais(self):
        linha = {
            "ID": "3",
            "NumNota": "123",
            "DataValidade": "18/10/2026",
            "Total": "0,00",
            "Registro": "",
        }
        for alteracao in [
            dict(ID="4"),
            dict(ID=""),
            dict(Total=""),
            dict(DataValidade="31/02/2026"),
        ]:
            dados = [
                tuple(linha),
                tuple((linha | alteracao).values()),
                ("4", None, None, 0, None),
            ]
            with self.subTest(alteracao=alteracao), self.assertRaises(ValueError):
                selecionar(dados)

    @patch("unisul.motor.executar.Entrada")
    def test_fluxo_interrompe_no_segundo_id(self, entrada):
        lote = Lote(self.path)
        self.addCleanup(lote.liberar)
        job = Execucao([bloco()], [], lote=lote)
        respostas = iter(["não", "sim", "não", "não"])

        def espera(*args):
            yield 0
            return next(respostas)

        job.esperar_texto = espera
        with self.assertRaisesRegex(ValueError, "ausente"):
            list(job.fluxo)
        self.assertEqual(job.registros, 1)
        self.assertEqual(lote.atual["ID"], "4")
        self.assertEqual(
            [r["Registro"] for r in ler(self.path)][:4], ["OK", "Sim", "", ""]
        )

    @patch("unisul.motor.executar.Entrada")
    def test_mensagem_antiga(self, entrada):
        lote = Lote(self.path)
        self.addCleanup(lote.liberar)
        job = Execucao([bloco()], [], lote=lote)

        def espera(*args):
            yield 0
            return "sim"

        job.esperar_texto = espera
        with self.assertRaisesRegex(ValueError, "já estava"):
            list(job.fluxo)
        entrada.return_value.tecla.assert_not_called()
        self.assertEqual(self.path.read_bytes(), BASE.read_bytes())

    def test_mensagem_completa(self):
        from PySide6.QtCore import QRect

        from unisul.sistema.tela import Ausente, confirmar_nota

        for texto, conf, erro in [
            ("Nota confirmada com erro", 95, Ausente),
            ("Nota confirmada", 52, ValueError),
            ("Erro na nota", 98, Ausente),
        ]:
            grupos = [[(p, QRect(0, 0, 30, 20), conf) for p in texto.split()]]
            with (
                patch("unisul.sistema.tela.reconhecer", return_value=grupos),
                self.assertRaises(erro),
            ):
                confirmar_nota(None, "Nota confirmada")

    def test_validacao(self):
        for p in [
            bloco(area=None),
            bloco(marca="x"),
            bloco(texto=""),
            bloco(corpo=[novo("wait")]),
            dict(novo("each"), corpo=[bloco()]),
        ]:
            with self.assertRaises(ValueError):
                validar([p])
        self.assertEqual(reais("1.250,08"), "1250,08")
        self.assertEqual(reais(0), "0,00")
        with self.assertRaises(ValueError):
            Lote("teste.csv")


if __name__ == "__main__":
    unittest.main()
