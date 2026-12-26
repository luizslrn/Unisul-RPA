"""Primeira abertura e recuperação sem baixar dependências durante os testes."""

import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import call, patch

from unisul.sistema import preparacao as prep


class PreparacaoTest(TestCase):
    def setUp(self):
        pasta = TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        raiz = Path(pasta.name).resolve()
        self.venv = raiz / ".venv"
        self.venv.mkdir()
        self.binarios = {nome: str(raiz / nome) for nome in prep.MOTORES}
        self.instalado = False
        self.substituir(prep, "RAIZ", raiz)
        self.substituir(prep.sys, "prefix", str(self.venv))
        self.substituir(prep, "localizar", return_value=self.binarios)
        self.substituir(prep, "pacotes_prontos", side_effect=lambda: self.instalado)
        self.comando = self.substituir(prep, "executar", side_effect=self.instalar)

    def substituir(self, *args, **kwargs):
        p = patch.object(*args, **kwargs)
        self.addCleanup(p.stop)
        return p.start()

    def instalar(self, *args):
        if args[0] == "pip":
            self.instalado = True
        else:
            for nome in args[3:]:
                arquivo = Path(self.binarios[nome])
                arquivo.touch()
                arquivo.chmod(0o755)

    def abrir(self):
        prep.preparar(lambda etapa: None)

    def test_primeira_abertura_e_reutilizacao(self):
        self.abrir()
        self.assertTrue(prep.pronto())
        self.abrir()
        self.assertEqual(
            self.comando.call_args_list,
            [
                call(
                    "pip",
                    "install",
                    "--disable-pip-version-check",
                    "-r",
                    str(prep.REQUISITOS),
                ),
                call("playwright", "install", "--no-shell", "chromium", "firefox"),
            ],
        )

    def test_restaurar_so_o_navegador_ausente(self):
        self.abrir()
        self.comando.reset_mock()
        Path(self.binarios["firefox"]).unlink()
        self.assertFalse(prep.pronto())
        self.abrir()
        self.comando.assert_called_once_with(
            "playwright", "install", "--no-shell", "firefox"
        )

    def test_interrupcao_nao_bloqueia_retomada(self):
        self.instalado = True
        self.comando.side_effect = subprocess.CalledProcessError(1, "playwright")
        with self.assertRaises(subprocess.CalledProcessError):
            self.abrir()
        self.assertFalse(prep.marcador().exists())
        self.comando.side_effect = self.instalar
        self.abrir()
        self.assertTrue(prep.pronto())

    def test_marcador_corrompido_com_downloads_existentes(self):
        self.abrir()
        self.comando.reset_mock()
        prep.marcador().write_text("{", encoding="utf-8")
        self.abrir()
        self.comando.assert_not_called()
        self.assertTrue(prep.pronto())

    def test_nao_alterar_python_externo(self):
        with patch.object(prep.sys, "prefix", prep.sys.base_prefix):
            with self.assertRaises(RuntimeError):
                self.abrir()
        self.comando.assert_not_called()

    def test_ambiente_alternativo_windows(self):
        with patch.object(prep.sys, "prefix", str(self.venv.with_name(".venv-unisul"))):
            self.assertTrue(prep.ambiente_local())
