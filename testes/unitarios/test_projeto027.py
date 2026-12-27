import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unisul.robot.plano import carregar
from unisul.motor.projetos import vinculos

EX = Path(__file__).resolve().parents[2] / "exemplos" / "projeto029"


class TestProjeto(unittest.TestCase):
    def test_revisao_da_rotina(self):
        with TemporaryDirectory() as pasta:
            p = Path(pasta) / "Principal.json"
            c = p.with_name("Calcular.json")
            p.write_bytes((EX / p.name).read_bytes())
            c.write_bytes((EX / c.name).read_bytes())
            plano = carregar(p)
            self.assertIn("expression", plano.tipos)
            c.write_bytes(c.read_bytes() + b" ")
            with self.assertRaisesRegex(ValueError, "mudou"):
                carregar(p, assinatura=plano.assinatura)
            c.write_bytes(p.read_bytes())
            with self.assertRaisesRegex(ValueError, "circular"):
                carregar(p)

    def test_vinculos(self):
        self.assertEqual(vinculos("a=b,c=d"), {"a": "b", "c": "d"})
        for s in ("a=b,c=b", "a", "a=3"):
            with self.assertRaises(ValueError):
                vinculos(s)
