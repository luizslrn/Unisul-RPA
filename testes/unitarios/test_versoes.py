from hashlib import sha256
from io import BytesIO
from pathlib import Path
import stat
from tempfile import TemporaryDirectory
from threading import Event
import unittest
from unittest.mock import patch
from zipfile import ZipFile, ZipInfo

from unisul.sistema.versoes import ATUAL, baixar, catalogo, identificar


class Pacotes(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.cancelar = Event()

    def pacote(self, extra=None):
        dados = BytesIO()
        with ZipFile(dados, "w") as z:
            for nome in ("iniciar.bat", "iniciar.sh", "docs/guia.md"):
                z.writestr("Unisul-RPA/" + nome, nome)
            if extra:
                z.writestr(extra, "extra")
        return dados.getvalue()

    def salvar(self, dados, instalar=True, soma=None):
        v = identificar(ATUAL.arquivo, soma or sha256(dados).hexdigest())
        with patch("unisul.sistema.versoes.obter", return_value=dados):
            return baixar(v, self.base, instalar, self.cancelar)

    def test_ordem_e_legado(self):
        nomes = [
            "Unisul-RPA-0.20.zip",
            "Unisul-RPA-0.20-pre.10.zip",
            "Unisul-RPA-0.20-pre.2.zip",
            "Unisul-RPA-0.9.1.zip",
            "Unisul-RPA-0.9.zip",
            "Trilha-Completo.zip",
        ]
        itens = catalogo("\n".join("a" * 64 + "  " + n for n in reversed(nomes)))
        self.assertEqual([v.arquivo for v in itens], nomes)
        self.assertTrue(itens[1].notas.endswith("/v0.20-preview.10"))
        self.assertEqual(itens[-1].numero, "0.1")

    def test_catalogo_invalido(self):
        linha = "a" * 64 + "  " + ATUAL.arquivo
        for texto in (
            "",
            "zip",
            linha + "\n" + linha,
            "a" * 64 + "  ../x.zip",
            linha + ".exe",
        ):
            with self.subTest(texto=texto), self.assertRaises(ValueError):
                catalogo(texto)

    def test_duas_formas_sem_substituir(self):
        dados = self.pacote()
        zipado = self.salvar(dados, False)
        pasta = self.salvar(dados)
        self.assertTrue((pasta / "docs/guia.md").is_file())
        for instalar in (True, False):
            with self.assertRaises(FileExistsError):
                self.salvar(dados, instalar)
        self.assertEqual(zipado.read_bytes(), dados)
        self.assertEqual((pasta / "iniciar.sh").read_text(), "iniciar.sh")

    def test_integridade_e_cancelamento(self):
        for modo in (False, True):
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                self.salvar(self.pacote(), modo, "0" * 64)
        self.cancelar.set()
        with self.assertRaises(InterruptedError):
            self.salvar(self.pacote())
        self.assertEqual(list(self.base.iterdir()), [])

    def test_recusa_caminhos_inseguros_e_links(self):
        link = ZipInfo("Unisul-RPA/link")
        link.external_attr = stat.S_IFLNK << 16
        for extra in (
            link,
            "Unisul-RPA/../indevido",
            "Unisul-RPA/C:/arquivo",
            "Unisul-RPA/..\\arquivo",
            "Unisul-RPA//absoluto",
            "Outra/pasta",
        ):
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                self.salvar(self.pacote(extra))
            self.assertEqual(list(self.base.iterdir()), [])
