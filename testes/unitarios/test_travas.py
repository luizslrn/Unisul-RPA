"""Travas do atualizador em instalações temporárias, sem alterar o perfil."""

import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import time
from unittest import TestCase, skipIf
from unittest.mock import patch

import atualizar as a


class Travas(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.raiz = Path(tmp.name) / "Unisul RPA" / "0.24-pre.8"
        self.raiz.mkdir(parents=True)
        self.arquivo = a.base(self.raiz) / "troca.lock"

    def test_pastas_independentes(self):
        with TemporaryDirectory(dir=self.raiz.parent, prefix="anterior-") as outra:
            with a.exclusivo(Path(outra)):
                a.sessao(self.raiz).unlock()
        self.assertFalse(Path(outra).exists())
        a.sessao(self.raiz).unlock()

    def test_arquivo_vazio_recente_e_antigo(self):
        self.arquivo.touch()
        with self.assertRaisesRegex(RuntimeError, "sem identificação"):
            a.travar(self.arquivo, "ocupada")
        self.assertTrue(self.arquivo.exists())
        antigo = time.time() - 120
        os.utime(self.arquivo, (antigo, antigo))
        a.sessao(self.raiz).unlock()
        self.assertFalse(self.arquivo.exists())

    def test_processo_ativo_esta_protegido(self):
        with a.exclusivo(self.raiz):
            with self.assertRaisesRegex(RuntimeError, f"PID {os.getpid()}"):
                a.travar(self.arquivo, "em uso")
            self.assertTrue(self.arquivo.exists())
        a.sessao(self.raiz).unlock()

    def test_conteudo_desconhecido_preservado(self):
        self.arquivo.write_bytes(b"incompleto")
        antigo = time.time() - 120
        os.utime(self.arquivo, (antigo, antigo))
        with self.assertRaisesRegex(RuntimeError, "sem identificação"):
            a.travar(self.arquivo, "ocupada")
        self.assertEqual(self.arquivo.read_bytes(), b"incompleto")

    def test_permissao_e_erro_de_disco(self):
        erros = a.QLockFile.LockError
        for erro, mensagem in (
            (erros.PermissionError, "Sem permissão"),
            (erros.UnknownError, "espaço livre"),
            (erros.LockFailedError, "Não foi possível criar"),
        ):
            with (
                patch.object(a.QLockFile, "tryLock", return_value=False),
                patch.object(a.QLockFile, "error", return_value=erro),
                self.assertRaisesRegex(RuntimeError, mensagem),
            ):
                a.sessao(self.raiz)
        with patch.object(Path, "mkdir", side_effect=PermissionError):
            with self.assertRaisesRegex(a.AcessoAtualizacao, "atualizacoes"):
                a.sessao(self.raiz)

    def test_herda_permissoes_windows(self):
        with (
            patch.object(sys, "platform", "win32"),
            patch.object(Path, "mkdir") as criar,
        ):
            a.base(self.raiz)
            criar.assert_called_once_with(exist_ok=True)

    @skipIf(
        sys.platform == "win32" or getattr(os, "geteuid", lambda: 0)() == 0,
        "Unix sem root",
    )
    def test_sem_gravacao_real(self):
        pasta = self.arquivo.parent
        pasta.chmod(0o500)
        try:
            with self.assertRaisesRegex(a.AcessoAtualizacao, "Sem permissão"):
                a.sessao(self.raiz)
        finally:
            pasta.chmod(0o700)
        a.sessao(self.raiz).unlock()

    def test_nao_segue_redirecionamento(self):
        try:
            self.arquivo.symlink_to(self.raiz / "destino")
        except OSError:
            self.skipTest("Sem acesso a links simbólicos")
        with self.assertRaisesRegex(ValueError, "redirecionamento"):
            a.sessao(self.raiz)
