"""Testes de diagnóstico sem alterar os dados importados."""

import tempfile
from pathlib import Path
from unittest import TestCase
from zipfile import ZipFile
from fluxo import ler
from notas import Lote

BASE = Path(__file__).parent / "exemplos" / "notas.xlsx"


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
