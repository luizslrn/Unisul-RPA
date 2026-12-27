from pathlib import Path
import unittest
from tempfile import TemporaryDirectory
from unisul.dados.registros import Historico, ArquivoLogs, proteger, exportar, Evento


class Privacidade(unittest.TestCase):
    def test_mascara(self):
        for msg in ('{"password": "teste123"}', 'Bearer teste123', 'api_key=teste123',
                    'senha: abc\nteste123', 'https://u:teste123@example.org',
                    '?access_token=teste123', 'Authorization: Basic teste123'):
            self.assertNotIn('teste123', proteger(msg))
        self.assertEqual(proteger("Total do pedido 17"), "Total do pedido 17")

    def test_canais(self):
        with TemporaryDirectory() as d:
            h = Historico()
            h.mensagem("senha=teste123", "Info", 2, "token=teste123")
            h.append("Passo 3 • cookie: teste123")
            self.assertNotIn("teste123", str(h))
            h.eventos.append(Evento("", "Info", "", "", "password=teste123"))
            db = ArquivoLogs(Path(d) / "banco")
            i = db.salvar("secret=teste123", h, True)
            self.assertNotIn("teste123", str(db.ler(i)))
            self.assertNotIn(b"teste123", db.arquivo.read_bytes())
            csv = Path(d) / "eventos.csv"
            exportar(csv, h.eventos)
            self.assertNotIn(b"teste123", csv.read_bytes())
