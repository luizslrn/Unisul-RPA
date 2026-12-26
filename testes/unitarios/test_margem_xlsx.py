"""Leitura de arquivos com células formatadas além das colunas úteis."""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from openpyxl import Workbook

from unisul.dados.celulas import Tabela
from unisul.dados.notas import ler_lote
from unisul.motor.fluxo import ler


class MargemXlsx(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "original.xlsx"
        self.wb = Workbook()
        self.addCleanup(self.wb.close)
        self.aba = self.wb.active
        self.aba.append(["ID", "NumNota", "DataValidade", "Total", "Registro "])
        self.aba.append([1, "00001", "16/02/2026", 15, "OK"])
        self.aba.append([])
        self.aba.append([2, "00002", "18/02/2026", 18])
        self.aba["H1000"].number_format = "@"

    def test_margem_sem_dados_preserva_arquivo_e_linhas(self):
        self.wb.save(self.path)
        original = self.path.read_bytes()
        dados = ler(self.path)
        tabela = Tabela(self.path)
        self.assertEqual(dados, tabela.dados)
        self.assertEqual(tabela.posicoes, [2, 4])
        self.assertEqual(tabela.colunas[-1], "Registro")
        self.assertEqual(len(tabela.colunas), 5)
        self.assertEqual(dados[1]["NumNota"], "00002")
        _, registros, ids, pendentes = ler_lote(original)
        self.assertEqual(registros, dados)
        self.assertEqual(ids, {"1": 2, "2": 4})
        self.assertEqual([p["ID"] for p in pendentes], ["2"])
        self.assertEqual(original, self.path.read_bytes())

    def test_conteudo_sem_titulo_inclusive_formula_sem_cache(self):
        for valor in (0, False, "texto", " ", "=1+1"):
            with self.subTest(valor=valor):
                self.aba["G1000"] = valor
                self.wb.save(self.path)
                for leitor in (ler, Tabela):
                    with self.assertRaisesRegex(ValueError, "linha 1000"):
                        leitor(self.path)

    def test_lacuna_interna_nao_desloca_coluna(self):
        self.aba["G1"] = "Cidade"
        self.wb.save(self.path)
        with self.assertRaisesRegex(ValueError, "títulos únicos"):
            ler(self.path)

    def test_csv_continua_estrito(self):
        path = self.path.with_suffix(".csv")
        path.write_text("Nome;Telefone;\nAna;123;\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "títulos únicos"):
            ler(path)
