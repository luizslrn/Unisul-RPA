"""Seletores do inspetor, compatibilidade e guardas de clique."""

from unittest import TestCase
from unittest.mock import MagicMock
from unisul.sistema.web import Navegador, SemCorrespondencia
from unisul.sistema.tela import Ausente
from unisul.sistema.inspetor import sugerir, literal, css
from unisul.motor.fluxo import novo, validar
from unisul.motor.contrato import serializar, desserializar


class Selecao(TestCase):
    def setUp(self):
        self.p = dict(
            novo("element"),
            nome="campo",
            origem="CSS",
            seletor="#fixo",
            alternativas=[dict(origem="XPath", seletor="//input")],
        )
        self.web = Navegador()
        self.web.page = MagicMock()
        self.a, self.b = MagicMock(), MagicMock()
        self.web.page.locator.side_effect = [self.a, self.b]
        self.a.count.return_value = 0
        self.b.count.return_value = 1

    def test_escolha(self):
        itens, ignorados = sugerir(
            dict(
                tag="input",
                attrs={
                    "ng-reflect-name": "labelFirstName",
                    "id": "e5QQ1",
                    "name": "e5QQ1",
                },
                ancora="First Name",
                vinculo=True,
            )
        )
        self.assertEqual(itens[0]["seletor"], 'input[ng-reflect-name="labelFirstName"]')
        self.assertIn("/@for", itens[1]["seletor"])
        self.assertEqual(ignorados, ["id", "name"])

    def test_numero_do_preenchimento_sem_alvo(self):
        passos = [dict(novo("smart"), ref="campo"), dict(novo("fill"), texto="um")]
        web = dict(novo("browser"), url="https://example.invalid", passos=passos)
        with self.assertRaisesRegex(
            ValueError, "Passo 12 • Preencher campo • Abra Alvo"
        ):
            validar([self.p, *[novo("wait") for _ in range(8)], web])
        self.assertNotIn("ref", passos[1])

    def test_referencia_inexistente_no_bloco(self):
        clique = dict(novo("smart"), ref="fora")
        web = dict(novo("browser"), url="https://example.invalid", passos=[clique])
        with self.assertRaisesRegex(
            ValueError, "Passo 02 • Clique • Elemento não definido"
        ):
            validar([web])

    def test_aspas(self):
        self.assertEqual(css('a"b'), r'"a\"b"')
        self.assertTrue(literal("a'b\"c").startswith("concat("))

    def test_json(self):
        self.assertEqual(validar(desserializar(serializar([self.p]))), [self.p])
        for itens in (
            {},
            [None],
            [{"origem": "CSS", "seletor": " "}],
            self.p["alternativas"] * 6,
        ):
            with self.assertRaises(ValueError):
                validar([dict(self.p, alternativas=itens)], False)

    def test_ausente(self):
        self.assertIs(self.web.localizar(self.p), self.b)

    def test_oculto(self):
        self.a.count.return_value = 1
        self.a.is_visible.return_value = False
        with self.assertRaises(Ausente):
            self.web.localizar(self.p)
        self.b.count.assert_not_called()

    def test_ambiguo(self):
        self.a.count.return_value = 2
        with self.assertRaisesRegex(ValueError, "ambíguo"):
            self.web.executar(self.p, "smart", 0)
        self.b.click.assert_not_called()

    def test_sem_repetir_clique(self):
        self.a.count.return_value = 1
        self.a.click.side_effect = TimeoutError()
        with self.assertRaises(TimeoutError):
            self.web.executar(self.p, "smart", 0)
        self.b.click.assert_not_called()

    def test_legado(self):
        self.p.pop("alternativas")
        with self.assertRaises(SemCorrespondencia):
            self.web.localizar(self.p)
