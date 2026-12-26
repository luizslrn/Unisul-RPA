"""Pacotes descartáveis. Nenhum caso acessa o GitHub ou troca o Studio em uso."""

from hashlib import sha256
from io import BytesIO
from pathlib import Path
import shutil
import subprocess
import tempfile
from threading import Event
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import atualizar as a
from unisul.sistema import versoes as v


class Atualizacao(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="teste com espaço ")
        self.addCleanup(tmp.cleanup)
        self.raiz = Path(tmp.name)
        self.cancelar = Event()
        self.antes = {n: b"base" for n in a.ESSENCIAIS}
        self.antes.update(
            {"exemplos/fluxo.json": b"exemplo", "unisul/remover.py": b"antes"}
        )
        self.depois = {
            **self.antes,
            "unisul_rpa.py": b"nova",
            "atualizar.py": b"assistente",
            "unisul/novo.py": b"novo",
            "exemplos/fluxo.json": b"novo exemplo",
        }
        del self.depois["unisul/remover.py"]
        for nome, conteudo in self.antes.items():
            f = self.raiz / nome
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes(conteudo)

    def pacote(self, arquivos):
        buf = BytesIO()
        with ZipFile(buf, "w") as z:
            for nome, conteudo in arquivos.items():
                z.writestr("Unisul-RPA/" + nome, conteudo)
        return buf.getvalue()

    def preparar(self, invalido=False):
        blobs = {
            v.ATUAL.arquivo: self.pacote(self.antes),
            "Unisul-RPA-9.9.zip": self.pacote(self.depois),
        }
        itens = [v.identificar(n, sha256(b).hexdigest()) for n, b in blobs.items()]
        if invalido:
            blobs[itens[1].arquivo] = b"corrompido"
        with patch.object(a, "obter_anexo", side_effect=lambda nome, *_: blobs[nome]):
            return a.preparar(self.raiz, itens[1], itens, self.cancelar)

    def conferir_originais(self):
        for n, b in self.antes.items():
            self.assertEqual((self.raiz / n).read_bytes(), b)
        self.assertFalse((self.raiz / "atualizar.py").exists())
        self.assertFalse((self.raiz / "unisul/novo.py").exists())

    def test_atualiza_com_backup_sem_tocar_em_dados(self):
        for n in (
            "exemplos/fluxo.json",
            "notas.xlsx",
            "XML/pedido.xml",
            ".venv/pyvenv.cfg",
            "unisul/meu.json",
        ):
            p = self.raiz / n
            p.parent.mkdir(exist_ok=True)
            p.write_bytes(b"pessoal")
        plano = self.preparar()
        a.trocar(self.raiz, plano, plano.resumo_plano())
        self.assertEqual((plano.pasta / "backup/unisul_rpa.py").read_bytes(), b"base")
        self.assertEqual((self.raiz / "unisul_rpa.py").read_bytes(), b"nova")
        self.assertFalse((self.raiz / "unisul/remover.py").exists())
        for n in (
            "exemplos/fluxo.json",
            "notas.xlsx",
            "XML/pedido.xml",
            ".venv/pyvenv.cfg",
            "unisul/meu.json",
        ):
            self.assertEqual((self.raiz / n).read_bytes(), b"pessoal")

    def test_falha_no_meio_reverte(self):
        plano = self.preparar()
        original = Path.replace

        def mover(f, local):
            if f.name == "unisul_rpa.py":
                raise PermissionError("em uso")
            return original(f, local)

        with patch.object(Path, "replace", mover), self.assertRaises(PermissionError):
            a.trocar(self.raiz, plano, plano.resumo_plano())
        self.conferir_originais()

    def test_falha_ao_reabrir_reverte(self):
        plano = self.preparar()
        with (
            patch.object(a, "abrir", side_effect=OSError("início")),
            self.assertRaises(OSError),
        ):
            a.aplicar(self.raiz, plano.pasta, plano.resumo_plano())
        self.conferir_originais()

    def test_pacote_alterado(self):
        plano = self.preparar()
        (plano.nova / "unisul_rpa.py").write_bytes(b"outro")
        with self.assertRaises(ValueError):
            a.aplicar(self.raiz, plano.pasta, plano.resumo_plano())
        self.conferir_originais()

    def test_cancelar_e_hash_invalido(self):
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            self.preparar(True)
        self.cancelar.set()
        with self.assertRaises(InterruptedError):
            self.preparar()
        self.conferir_originais()

    def test_codigo_editado_e_pasta_git(self):
        (self.raiz / "unisul_rpa.py").write_bytes(b"personalizado")
        with self.assertRaisesRegex(ValueError, "diferente"):
            self.preparar()
        (self.raiz / ".git").mkdir()
        with self.assertRaisesRegex(ValueError, "Git"):
            self.preparar()

    def test_dependencias_incompativeis(self):
        self.depois["requirements.txt"] = b"outra"
        with self.assertRaisesRegex(ValueError, "dependências"):
            self.preparar()
        self.conferir_originais()

    def test_link_no_destino(self):
        try:
            (self.raiz / "unisul/novo.py").symlink_to(self.raiz / "iniciar.bat")
        except OSError:
            self.skipTest("Sistema sem permissão de criar links")
        with self.assertRaisesRegex(ValueError, "Link"):
            self.preparar()

    def test_sessao_ocupada(self):
        trava = a.QLockFile(str(a.base(self.raiz) / "studio-123.lock"))
        self.assertTrue(trava.tryLock(0))
        try:
            with self.assertRaisesRegex(RuntimeError, "janelas"):
                self.preparar()
        finally:
            trava.unlock()

    def test_assinatura_exigida_sem_fallback(self):
        with (
            patch.object(v, "CHAVE_PUBLICA", "ssh-ed25519 teste"),
            patch.object(v, "obter", side_effect=[b"lista", OSError("sem assinatura")]),
            self.assertRaises(OSError),
        ):
            v.consultar(self.cancelar)

    @unittest.skipUnless(shutil.which("ssh-keygen"), "OpenSSH necessário")
    def test_assinatura_temporaria_real(self):
        chave = self.raiz / "teste"
        arq = self.raiz / "catalogo"
        arq.write_bytes(b"a" * 64 + b"  Unisul-RPA-0.21.zip\n")
        subprocess.run(
            ["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(chave)],
            check=True,
        )
        subprocess.run(
            [
                "ssh-keygen",
                "-Y",
                "sign",
                "-n",
                "unisul-rpa",
                "-f",
                str(chave),
                str(arq),
            ],
            check=True,
            capture_output=True,
        )
        publica = " ".join(chave.with_suffix(".pub").read_text().split()[:2])
        assinatura = arq.with_suffix(".sig").read_bytes()
        with (
            patch.object(v, "CHAVE_PUBLICA", publica),
            patch.object(v, "obter", side_effect=[arq.read_bytes(), assinatura]),
        ):
            self.assertEqual(v.consultar(self.cancelar)[0].numero, "0.21")
        with self.assertRaises(ValueError):
            v.verificar_assinatura(arq.read_bytes() + b" ", assinatura, publica)
