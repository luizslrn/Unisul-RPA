import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from unisul.dados.tabelas import transformar, planilha


class TestTabelas(unittest.TestCase):
    def test_operacoes(self):
        a = [{"ID": 10}, {"ID": 2}, {"ID": 2}]
        p = dict(coluna="ID", comparacao="Maior que", criterio="5",
                 decrescente=False, numerico=True, posicao=2, linha_json='{"ID":9}')
        op = lambda t: transformar(t, a, p)
        self.assertEqual(op("filter_rows"), a[:1])
        self.assertEqual(op("sort_rows")[-1], a[0])
        self.assertEqual(op("unique_rows"), a[:2])
        self.assertEqual(op("find_row"), a[0])
        self.assertEqual(op("remove_row"), a[:2])
        self.assertEqual(op("add_row")[-1]["ID"], 9)
        self.assertEqual(op("row_count"), 3)
        self.assertEqual(transformar("merge_rows", a, p, [{"ID": 2, "N": "x"}])[1]["N"], "x")
        with self.assertRaises(ValueError):
            transformar("merge_rows", a, p, a)

    def test_xlsx(self):
        with TemporaryDirectory() as pasta:
            p = dict(tipo="write_range", caminho="saida.xlsx", aba="Dados", inicio="B2", cabecalho=True)
            linhas = [{"ID": 1, "Nome": "=1+2"}]
            planilha(pasta, p, linhas)
            with self.assertRaises(FileExistsError):
                planilha(pasta, p, linhas)
            p.update(tipo="read_range", intervalo="B2:C4")
            self.assertEqual(planilha(pasta, p), linhas)
            with self.assertRaises(ValueError):
                planilha(pasta, dict(p, caminho="../saida.xlsx"))
            planilha(pasta, dict(tipo="new_book", caminho="teste.xlsx", aba=""))
            self.assertTrue(Path(pasta, "teste.xlsx").is_file())
