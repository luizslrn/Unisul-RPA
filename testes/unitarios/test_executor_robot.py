from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
import json
from unisul.robot.plano import carregar, usa_tela
from unisul.motor.fluxo import novo


class PlanoTest(TestCase):
    def setUp(self):
        d = TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.f = Path(d.name) / "fluxo teste.json"

    def salvar(self, passos, teste=False, **extra):
        self.f.write_text(
            json.dumps(
                dict(
                    versao=3,
                    nome="Exemplo",
                    teste=teste,
                    todos=False,
                    passos=passos,
                    **extra,
                )
            ),
            encoding="utf-8",
        )

    def test_assinatura_e_edicao(self):
        self.salvar([novo("wait"), novo("key")], editor={"2": {"desativado": True}})
        p = carregar(self.f)
        self.assertFalse(p.tela)
        self.assertEqual(len(p.passos), 1)
        self.salvar([novo("wait")])
        with self.assertRaisesRegex(ValueError, "mudou"):
            carregar(self.f, assinatura=p.assinatura)

    def test_web_e_desktop(self):
        web = dict(novo("browser"), passos=[dict(novo("fill"), ref="alvo")])
        self.assertFalse(usa_tela([web]))
        self.assertTrue(usa_tela([dict(novo("group"), acoes=[web, novo("key")])]))
        self.assertTrue(usa_tela([dict(novo("try"), capturar=True)]))
        self.assertTrue(usa_tela([dict(novo("browser"), passos=[novo("input")])]))

    def test_teste_nao_vira_execucao_real(self):
        self.salvar([novo("key")], teste=True)
        with self.assertRaisesRegex(ValueError, "formulário de teste"):
            carregar(self.f)

    def test_planilha_relativa(self):
        self.salvar([novo("wait")], planilha="base.csv")
        self.f.with_name("base.csv").write_text(
            "Nome;ID\nLia;1\nLeo;2\n", encoding="utf8"
        )
        self.assertEqual(carregar(self.f).dados()[0], [dict(Nome="Lia", ID="1")])
