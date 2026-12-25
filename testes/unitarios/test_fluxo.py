import tempfile
import unittest
from pathlib import Path

from openpyxl import Workbook
from PySide6.QtCore import QRect

from unisul.motor.fluxo import expandir, ler, novo, validar
from unisul.sistema.tela import localizar


class Testes(unittest.TestCase):
    def test_excel(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "base.xlsx"
            w = Workbook()
            w.active.append(["Nome", "Saldo", "Cidade"])
            w.active.append(["João", 0, "Belém"])
            w.active.append(["Ana", 10, None])
            w.save(p)
            rows = ler(p)
            self.assertEqual(
                rows,
                [
                    dict(Nome="João", Saldo="0", Cidade="Belém"),
                    dict(Nome="Ana", Saldo="10", Cidade=""),
                ],
            )
            self.assertEqual(
                expandir(dict(novo("fill"), texto="{{Nome}} / {{ Saldo }}"), rows[0]),
                "João / 0",
            )

    def test_csv(self):
        for sep in (",", ";", "\t"):
            with tempfile.TemporaryDirectory() as d:
                p = Path(d) / "base.csv"
                p.write_text(
                    f'Nome{sep}Cidade\n"A, B"{sep}São Paulo\n\n', encoding="utf-8-sig"
                )
                self.assertEqual(ler(p), [dict(Nome="A, B", Cidade="São Paulo")])
                p.write_text("A,A\n1,2")
                with self.assertRaises(ValueError):
                    ler(p)

    def test_variavel(self):
        with self.assertRaises(ValueError):
            expandir(dict(novo("fill"), texto="{{Coluna}}"), {})
        self.assertEqual(
            expandir(dict(novo("fill"), texto="{{a}}"), dict(a="{{b}}")), "{{b}}"
        )

    def test_validacao(self):
        for p in [
            novo("ocr"),
            novo("click"),
            dict(novo("key"), tecla="desconhecida"),
            dict(novo("wait"), segundos=-2),
        ]:
            with self.assertRaises(ValueError):
                validar([p])

    def test_frase(self):
        linha = [
            ("São", QRect(10, 10, 20, 20), 95),
            ("Paulo", QRect(40, 10, 35, 20), 88),
        ]
        self.assertEqual(localizar([linha], "SAO PAULO"), (QRect(10, 10, 65, 20), 88))
        for g in (
            [linha, linha],
            [],
            [linha[:1], linha[1:]],
            [[("São", QRect(), 10), linha[1]]],
        ):
            with self.assertRaises(ValueError):
                localizar(g, "São Paulo")


if __name__ == "__main__":
    unittest.main()
