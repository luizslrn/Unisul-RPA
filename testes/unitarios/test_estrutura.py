"""Verifica o conteúdo do pacote como o usuário o recebe."""

import json
from pathlib import Path
import unittest

from unisul.caminhos import RAIZ, EXEMPLOS, LABORATORIO, ICONES
from unisul.motor.fluxo import validar
from unisul.sistema import inteligente
from unisul.studio.editor import EXEMPLO, Editor
from unisul.studio.estilo import LOGO
import unisul_rpa


class Estrutura(unittest.TestCase):
    def test_inicializadores(self):
        self.assertIs(unisul_rpa.Editor, Editor)
        for nome in ["iniciar.sh", "iniciar.bat"]:
            self.assertIn("unisul_rpa.py", (RAIZ / nome).read_text(encoding="utf8"))
        self.assertTrue((RAIZ / "requirements.txt").is_file())
        self.assertTrue(any((RAIZ / "instalador").glob("pip-*.whl")))

    def test_recursos(self):
        self.assertEqual(LOGO, ICONES / "unisul.svg")
        for icone in ("unisul.svg", "seta.svg", "subir.svg"):
            self.assertTrue((ICONES / icone).is_file())
        for script in ("acessibilidade_windows.py", "acessibilidade.py"):
            self.assertTrue(Path(inteligente.__file__).with_name(script).is_file())

    def test_exemplos(self):
        self.assertTrue(EXEMPLO.is_file())
        self.assertTrue((LABORATORIO / "simulador.py").is_file())
        for caminho in [*EXEMPLOS.glob("*.json"), LABORATORIO / "fluxo.json"]:
            with self.subTest(caminho=caminho.name):
                fluxo = json.loads(caminho.read_text(encoding="utf8"))
                validar(fluxo["passos"], False)
                if fluxo.get("planilha"):
                    self.assertTrue((caminho.parent / fluxo["planilha"]).is_file())
