import unittest
from decimal import Decimal

from unisul.motor.expressoes import avaliar
from unisul.motor.fluxo import validar
from unisul.studio.variaveis import validar_formula


class Variaveis(unittest.TestCase):
    def test_logica(self):
        self.assertTrue(avaliar("not False and (total > 10 or ausente)", {"total":Decimal("11.2")}))
        self.assertFalse(avaliar("False and 1 / 0 > 0", {}))
        self.assertTrue(avaliar('Contem(Maiusculas("Sul"), "UL")', {}))
        self.assertIn("faltou", validar_formula("x + faltou", {"x"}))

    def test_validar_antes(self):
        for formula in ("True or aberto()", "x.atributo", "a +"):
            with self.assertRaises(ValueError):
                validar([dict(tipo="declare", nome="x", formato="Inteiro", formula=formula, escopo="Fluxo")])
