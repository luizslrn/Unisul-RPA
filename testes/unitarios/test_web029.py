import unittest
from unittest.mock import Mock
from tempfile import TemporaryDirectory
from pathlib import Path
from unisul.motor.fluxo import validar, novo
from unisul.sistema.web import Navegador


class TestWeb(unittest.TestCase):
    def test_sem_navegador(self):
        for tipo in ("web_tab", "web_back", "web_ready", "web_upload", "web_download"):
            with self.assertRaisesRegex(ValueError, "Usar navegador"):
                validar([novo(tipo)])

    def test_aba_ambigua(self):
        web = Navegador()
        web.contexto = Mock()
        web.contexto.pages = [Mock(), Mock()]
        for aba in web.contexto.pages:
            aba.is_closed.return_value = False
            aba.title.return_value = "Relatório"
        with self.assertRaisesRegex(ValueError, "uma aba"):
            web.acao_web(novo("web_tab"))
        for aba in web.contexto.pages:
            aba.bring_to_front.assert_not_called()

    def test_sem_sobrescrita(self):
        with TemporaryDirectory() as pasta:
            web = Navegador()
            web.localizar = Mock()
            p = novo("web_download")
            arquivo = Path(pasta) / p["caminho"]
            arquivo.write_bytes(b"original")
            with self.assertRaises(ValueError):
                web.acao_web(p, {}, pasta)
            web.localizar.return_value.click.assert_not_called()
            self.assertEqual(arquivo.read_bytes(), b"original")
