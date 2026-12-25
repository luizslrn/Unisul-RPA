"""Testes de diagnóstico sem alterar os dados importados."""

import tempfile
from pathlib import Path
from unittest import TestCase
from zipfile import ZipFile
from unisul.motor.fluxo import ler
from unisul.dados.notas import Lote

BASE = Path(__file__).resolve().parents[2] / "exemplos" / "notas.xlsx"


class Importacao(TestCase):
    def setUp(self):
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.arquivo = Path(pasta.name) / "Entrada.XLSX"

    def rejeitar(self, mensagem):
        antes = self.arquivo.read_bytes()
        for fn in [ler, Lote]:
            with (
                self.subTest(fn=fn.__name__),
                self.assertRaisesRegex(ValueError, mensagem),
            ):
                fn(self.arquivo)
            self.assertEqual(antes, self.arquivo.read_bytes())
            self.assertEqual(list(self.arquivo.parent.iterdir()), [self.arquivo])

    def test_xlsx_invalido(self):
        for dados, msg in [
            (b"", "vazio"),
            (b"ID;Total\n1;2", "CSV"),
            (b"<html>", "HTML"),
            (b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1", "senha"),
            (BASE.read_bytes()[:400], "incompleto"),
            (b"dados", "Ctrl\\+Shift\\+S"),
        ]:
            self.arquivo.write_bytes(dados)
            self.rejeitar(msg)

    def test_ods_renomeado(self):
        with ZipFile(self.arquivo, "w") as z:
            z.writestr("content.xml", "")
            z.writestr("META-INF/manifest.xml", "")
        self.rejeitar("ODS")

    def test_zip_comum(self):
        with ZipFile(self.arquivo, "w") as z:
            z.writestr("notas.xlsx", BASE.read_bytes())
        self.rejeitar("pasta de trabalho XLSX")

    def test_temporario(self):
        for prefixo in ("~$", ".~lock."):
            with self.assertRaisesRegex(ValueError, "temporário"):
                ler(self.arquivo.with_name(prefixo + "notas.xlsx"))

    def test_xlsx_valido(self):
        self.arquivo.write_bytes(BASE.read_bytes())
        self.assertEqual(len(ler(self.arquivo)), 8)
        lote = Lote(self.arquivo)
        self.assertEqual(len(lote.pendentes), 2)
        self.assertFalse(Lote(lote.simular("OK")).pendentes)
        self.assertEqual(self.arquivo.read_bytes(), BASE.read_bytes())


class ImportacaoCSV(TestCase):
    def setUp(self):
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.csv = Path(pasta.name) / "base.CSV"

    def test_erro_excel_posicao_98(self):
        prefixo = "NumNota;Fornecedor;Total\r\n001025;"
        nome = "A" * (98 - len(prefixo)) + "ÇÃO"
        dados = (prefixo + nome + ";1287,50\r\n").encode("cp1252")
        self.assertEqual(dados[98], 0xC7)
        self.csv.write_bytes(dados)
        self.assertEqual(
            ler(self.csv), [dict(NumNota="001025", Fornecedor=nome, Total="1287,50")]
        )
        self.assertEqual(self.csv.read_bytes(), dados)

    def test_formatos_excel(self):
        for formato in ["utf-8", "utf-8-sig", "utf-16", "cp1252"]:
            for sep in [";", ",", "\t"]:
                with self.subTest(formato=formato, sep=sep):
                    texto = f'Código{sep}Descrição{sep}Total\r\n001{sep}"Ação, São José – €"{sep}"10,25"\r\n'
                    self.csv.write_bytes(texto.encode(formato))
                    self.assertEqual(
                        ler(self.csv),
                        [
                            {
                                "Código": "001",
                                "Descrição": "Ação, São José – €",
                                "Total": "10,25",
                            }
                        ],
                    )

    def test_acento_apos_amostra(self):
        texto = "ID;Nome\n" + "1;Ana\n" * 4000 + "2;Conceição\n"
        self.csv.write_bytes(texto.encode("cp1252"))
        dados = ler(self.csv)
        self.assertEqual(len(dados), 4001)
        self.assertEqual(dados[-1]["Nome"], "Conceição")

    def test_utf8_invalido_com_marcador_e_arquivos_ilegíveis(self):
        for dados in (
            b"\xef\xbb\xbfID;Nome\n1;A\xc7O",
            b"ID;Nome\n1;\x81",
            b"ID;\x00Nome\n1;Ana",
        ):
            with (
                self.subTest(dados=dados),
                self.assertRaisesRegex(ValueError, "CSV UTF-8"),
            ):
                self.csv.write_bytes(dados)
                ler(self.csv)

    def test_csv_com_colunas_incorretas(self):
        self.csv.write_bytes("Código;Nome\n01;Ana;Maria\n".encode("cp1252"))
        with self.assertRaisesRegex(ValueError, "Linha 2"):
            ler(self.csv)
