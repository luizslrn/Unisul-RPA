from tempfile import TemporaryDirectory
from pathlib import Path
from unittest import TestCase
from unisul.motor.expressoes import avaliar, dependencias, usa_arquivo


class Formulas(TestCase):
    def test_casos(self):
        dados = {"linha": {"Total": "1.224,60", "Registro": " "}, "lista": [1, 2, 1]}
        self.assertTrue(
            avaliar(
                'linha["Total"].ParaDecimal() > 1000 and linha["Registro"].EstaVazio()',
                dados,
            )
        )
        self.assertEqual(avaliar("lista.Unicos().Somar()", dados), 3)
        self.assertEqual(avaliar("lista[1]", dados), 2)
        self.assertEqual(avaliar("[10, 20, 30][1]", {}), 20)
        self.assertEqual(avaliar("[1, 2, 3].Somar()", {}), 6)
        with self.assertRaises(ValueError):
            avaliar("[x for x in lista]", dados)
        self.assertEqual(
            avaliar('Data("29/02/2024").Formatar("yyyy-MM-dd")', {}), "2024-02-29"
        )
        self.assertEqual(dependencias("Arquivo.Existe(linha['XML'])"), {"linha"})
        self.assertTrue(usa_arquivo({"formula": "Arquivo.Existe(nome)"}))

    def test_limites(self):
        with TemporaryDirectory() as d:
            Path(d, "arquivo").touch()
            self.assertTrue(avaliar('Arquivo.Existe("arquivo")', {}, pasta=d))
            for s in (
                "a.b",
                "abc.__class__()",
                "a[0].__class__",
                "Arquivo.Existe('../fora')",
                "Arquivo.Existe('/etc/hosts')",
                "Arquivo.abrir('x')",
                "True or a.excluir()",
            ):
                with self.assertRaises(ValueError):
                    avaliar(s, {}, pasta=d)
