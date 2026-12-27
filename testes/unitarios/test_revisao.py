import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from unisul.motor.contrato import serializar
from unisul.motor.executar import Execucao
from unisul.motor.fluxo import ler, validar
from unisul.dados.notas import Lote, Revisao
from unisul.dados.xml_nfe import conferir, verificar_atual, verificar_lote


class TestesRevisao(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        shutil.copytree(
            Path(__file__).resolve().parents[2] / "Laboratorio-NFe",
            self.base,
            dirs_exist_ok=True,
        )
        self.plan = self.base / "notas.xlsx"
        self.lote = Lote(self.plan)
        self.p = self.lote.pendentes[0]
        self.arq = self.base / "xml" / "101023.xml"
        self.passos = json.loads((self.base / "fluxo.json").read_text(encoding="utf8"))[
            "passos"
        ]
        self.xml = self.passos[1]["xml"]

    def interromper(self):
        self.lote.iniciar(self.p)
        self.lote.liberar()
        return Revisao(self.plan)

    def test_marcacao_sem_reenvio(self):
        rev = self.interromper()
        caminho = rev.resolver("LANÇADO")
        self.assertIn("LANÇADO", caminho.read_text(encoding="utf8"))
        self.assertEqual(rev.lote.backup.read_bytes(), self.lote.conteudo)
        self.assertEqual(ler(self.plan)[0]["Registro"], "LANÇADO")
        self.assertEqual(
            [r["ID"] for r in Lote(self.plan).pendentes], ["3", "4", "5", "6"]
        )
        with self.assertRaises(ValueError):
            rev.resolver("pendente")

    def test_outra_execucao(self):
        self.lote.iniciar(self.p)
        try:
            with self.assertRaisesRegex(ValueError, "ativa"):
                Revisao(self.plan)
        finally:
            self.lote.liberar()

    def test_retomar_sem_gravar(self):
        rev = self.interromper()
        rev.resolver("pendente")
        self.assertEqual(self.plan.read_bytes(), self.lote.conteudo)
        self.assertEqual(Lote(self.plan).pendentes[0]["ID"], "1")

    def test_revisao_desatualizada(self):
        rev = self.interromper()
        Revisao(self.plan).resolver("pendente")
        self.lote = Lote(self.plan)
        self.p = self.lote.pendentes[0]
        outro = self.interromper()
        with self.assertRaisesRegex(ValueError, "aviso mudou"):
            rev.resolver("OK")
        self.assertTrue(outro.lote.aviso.exists())

    def test_alteracao_planilha(self):
        rev = self.interromper()
        self.plan.write_bytes(self.lote.conteudo + b" ")
        with self.assertRaisesRegex(ValueError, "mudou"):
            rev.resolver("OK")
        self.assertTrue(self.lote.aviso.exists())

    def test_identidade(self):
        self.interromper()
        arq = self.lote.aviso
        aviso = arq.read_text(encoding="utf8").splitlines()
        meta = json.loads(aviso.pop())
        meta["linha"] = "outra"
        arq.write_text("\n".join(aviso + [json.dumps(meta)]), encoding="utf8")
        with self.assertRaisesRegex(ValueError, "mudaram"):
            Revisao(self.plan)

    def test_aviso_014_e_registro_existente(self):
        self.lote.aviso.write_text(
            "ID 2 \nNota 101024\nConfira no ERP se houve lançamento. Se sim, marque a linha na planilha.\n",
            encoding="utf8",
        )
        rev = Revisao(self.plan)
        self.assertTrue(rev.legado)
        with self.assertRaises(ValueError):
            rev.resolver("OK")
        rev.resolver("preservar")
        self.assertEqual(self.plan.read_bytes(), self.lote.conteudo)

    def test_falha_salvamento(self):
        rev = self.interromper()
        with (
            patch("unisul.dados.notas.os.replace", side_effect=PermissionError),
            self.assertRaises(PermissionError),
        ):
            rev.resolver("OK")
        self.assertTrue(self.lote.aviso.exists())
        self.assertEqual(self.plan.read_bytes(), self.lote.conteudo)
        Revisao(self.plan).resolver("OK")

    def test_apos_gravacao_sem_arquivamento(self):
        rev = self.interromper()
        with patch("unisul.dados.notas.datetime") as dt:
            dt.now.side_effect = OSError
            with self.assertRaises(OSError):
                rev.resolver("OK")
        self.assertTrue(self.lote.aviso.exists())
        novo = Revisao(self.plan)
        self.assertEqual(novo.row["Registro"], "OK")
        novo.resolver("preservar")

    def test_contrato(self):
        self.assertEqual(validar(serializar(self.passos)), self.passos)
        for x in [
            None,
            {},
            {"coluna": "", "pasta": "xml"},
            {"coluna": 42, "pasta": "xml"},
        ]:
            self.passos[1]["xml"] = x
            with self.assertRaises(ValueError):
                validar(self.passos)
        del self.passos[1]["xml"]
        validar(self.passos)

    def test_apenas_pendentes(self):
        self.p["ArquivoXML"] = str(self.arq)
        docs = verificar_lote(self.lote, self.xml)
        self.assertEqual(list(docs), ["1", "3", "4", "5", "6"])
        # No Windows, TEMP pode usar um alias curto (8.3) para o mesmo diretório.
        self.assertTrue(docs["1"].caminho.samefile(self.arq))
        self.arq.write_bytes(b"<invalido/>")
        with self.assertRaisesRegex(ValueError, "mudou"):
            verificar_atual(docs["1"])

    def test_xml_processado(self):
        original = self.arq.read_text(encoding="utf8").split("<NFe ", 1)[1]
        self.arq.write_text(
            '<nfeProc xmlns="http://www.portalfiscal.inf.br/nfe"><NFe '
            + original
            + "</nfeProc>",
            encoding="utf8",
        )
        conferir(dict(self.p, NumNota="000101023"), self.arq)

    def test_numero_e_total(self):
        for campo in [dict(NumNota="10"), dict(Total="1287,51")]:
            with self.assertRaisesRegex(ValueError, "divergente"):
                conferir(self.p | campo, self.arq)

    def test_duplicata(self):
        self.lote.pendentes[1] = dict(self.p, ID="3")
        with self.assertRaisesRegex(ValueError, "repetido"):
            verificar_lote(self.lote, self.xml)

    def test_xml_proibido(self):
        for xml in [b"<!DOCTYPE x><x/>", b"<NFe>", b"<x/>"]:
            self.arq.write_bytes(xml)
            with self.assertRaises(ValueError):
                conferir(self.p, self.arq)

    @patch("unisul.motor.executar.Entrada")
    def test_xml_ausente_na_ultima_nota(self, entrada):
        self.lote.pendentes[-1]["ArquivoXML"] = "ausente.xml"
        with self.assertRaisesRegex(ValueError, "ID 6"):
            Execucao(self.passos, [], lote=self.lote)
        entrada.assert_not_called()
        self.assertFalse(self.lote.aviso.exists())

    @patch("unisul.motor.executar.Entrada")
    def test_alteracao_antes_do_enter(self, entrada):
        bloco = self.passos[1]
        bloco["corpo"] = bloco["corpo"][-1:]
        job = Execucao([bloco], [], lote=self.lote)

        def espera(*args):
            self.arq.write_bytes(b"outro")
            yield 0
            return "não"

        job.esperar_texto = espera
        try:
            with self.assertRaisesRegex(ValueError, "mudou"):
                list(job.fluxo)
            entrada.return_value.tecla.assert_not_called()
            self.assertTrue(self.lote.aviso.exists())
        finally:
            self.lote.liberar()
