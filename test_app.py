"""Testes sem abrir aplicativos reais nem controlar a tela."""

import sys
import tempfile
import unittest
from concurrent.futures import Future
from pathlib import Path
from unittest.mock import patch

from executar import Execucao
from fluxo import novo, validar
from tela import Ausente


class TestesApp(unittest.TestCase):
    def setUp(self):
        self.app = dict(novo("app"), caminho=sys.executable)

    def test_caminho_obrigatorio_apenas_ao_rodar(self):
        validar([novo("app")], False)
        for s in [
            "",
            "app",
            "{{Programa}}",
            sys.executable + " --help",
            str(Path(sys.executable).parent),
        ]:
            with self.subTest(s=s), self.assertRaisesRegex(ValueError, "Passo 1"):
                validar([dict(self.app, caminho=s)])

    def test_sem_permissao(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "arquivo.txt"
            p.write_text("texto")
            with self.assertRaises(ValueError):
                validar([dict(self.app, caminho=str(p))])

    def test_fluxo_antigo(self):
        validar(
            [
                {
                    "tipo": "key",
                    "texto": "",
                    "ponto": None,
                    "area": None,
                    "tecla": "Enter",
                    "modo": 0,
                    "substituir": True,
                    "segundos": 1,
                    "dx": 0,
                    "dy": 0,
                }
            ]
        )

    def test_modo_teste(self):
        with self.assertRaisesRegex(ValueError, "formulário"):
            Execucao([self.app], [{}], protecao=lambda p: None)

    @patch("executar.Entrada")
    @patch("executar.abrir_programa", return_value="teste")
    def test_repeticao(self, abrir, entrada):
        for uma, total in [(True, 1), (False, 3)]:
            abrir.reset_mock()
            job = Execucao([dict(self.app, uma_vez=uma)], [{}, {}, {}])
            tempos = list(job.fluxo)
            self.assertEqual(tempos, [2.0, 0.28] * total)
            self.assertEqual(abrir.call_count, total)

    @patch("executar.Entrada")
    @patch("executar.abrir_programa", side_effect=RuntimeError("Programa inválido"))
    def test_falha_interrompe(self, abrir, entrada):
        job = Execucao([self.app, novo("key")], [{}])
        with self.assertRaisesRegex(RuntimeError, "Programa inválido"):
            list(job.fluxo)
        entrada.return_value.tecla.assert_not_called()

    @patch("executar.monotonic", side_effect=[0, 0, 1, 22])
    @patch("executar.OCR.submit")
    @patch("executar.captura")
    @patch("executar.Entrada")
    @patch("executar.abrir_programa", return_value="teste")
    def test_tempo_esgotado(self, abrir, entrada, tela, enviar, relogio):
        f = Future()
        f.set_exception(Ausente())
        enviar.return_value = f
        job = Execucao([dict(self.app, pronto="Arquivo"), novo("key")], [{}])
        with self.assertRaises(TimeoutError):
            list(job.fluxo)
        entrada.return_value.tecla.assert_not_called()


if __name__ == "__main__":
    unittest.main()
