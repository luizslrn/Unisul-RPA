"""Os testes não enviam eventos nem precisam do Windows."""

from pathlib import Path
import json
import unittest
from types import SimpleNamespace as NS
from unittest.mock import Mock, patch

from PySide6.QtCore import QRect

from unisul.sistema.acessibilidade_windows import conferir_ponto
from unisul.sistema.inteligente import Encoberto, localizar, novo_alvo, pontos_de_teste


class Cobertura(unittest.TestCase):
    def setUp(self):
        self.p = json.loads(
            (
                Path(__file__).resolve().parents[2] / "exemplos" / "cabecalho.json"
            ).read_text(encoding="utf-8")
        )["passos"][0]
        self.area = QRect(500, 80, 1200, 680)
        self.info = (23, 42, self.area)
        self.item = dict(
            texto="Minhas disciplinas",
            papel="link",
            identificador="",
            caixa=[598, 235, 170, 31],
            ativo=True,
        )
        self.dados = dict(aplicativo="chrome.exe", itens=[self.item])
        self.consulta = dict(
            alvo=self.item, pontos=pontos_de_teste(QRect(*self.item["caixa"]), self.p)
        )
        self.uia = Mock()
        self.raiz = NS(CurrentProcessId=42)
        self.uia.ElementFromHandle.return_value = self.raiz
        self.uia.CompareElements.side_effect = lambda a, b: a is b
        self.link = NS(
            CurrentIsPassword=False,
            CurrentControlType=50005,
            CurrentName="Minhas disciplinas",
            CurrentAutomationId="",
            CurrentBoundingRectangle=NS(left=598, top=235, right=768, bottom=266),
            CurrentIsEnabled=True,
            CurrentIsOffscreen=False,
        )
        self.cabecalho = NS(CurrentIsPassword=False, CurrentControlType=50033)
        self.uia.RawViewWalker.GetParentElement.return_value = self.raiz

    def livre(self):
        return conferir_ponto(self.uia, 23, 42, self.consulta)

    def test_centro_e_folga(self):
        self.assertEqual(self.consulta["pontos"], [(682, 250), (682, 245), (682, 255)])
        self.uia.ElementFromPoint.side_effect = [self.link, self.cabecalho, self.link]
        self.assertFalse(self.livre())

    def test_centro_encoberto(self):
        self.uia.ElementFromPoint.return_value = self.cabecalho
        self.assertFalse(self.livre())

    def test_link_e_texto_interno(self):
        self.uia.ElementFromPoint.return_value = self.link
        self.assertTrue(self.livre())
        self.uia.ElementFromPoint.return_value = NS(
            CurrentControlType=50020, CurrentIsPassword=False
        )
        self.uia.RawViewWalker.GetParentElement.return_value = self.link
        self.assertTrue(self.livre())

    def test_controle_diferente_ou_movido(self):
        self.uia.ElementFromPoint.return_value = self.link
        self.link.CurrentBoundingRectangle.left += 1
        self.assertFalse(self.livre())
        self.link.CurrentBoundingRectangle.left -= 1
        self.link.CurrentAutomationId = "outra-acao"
        self.assertFalse(self.livre())

    def test_sem_fallback_quando_encoberto(self):
        p = dict(self.p, perfil="Automático")
        with (
            patch(
                "unisul.sistema.inteligente.estrutura",
                side_effect=[self.dados, {"livre": False}],
            ),
            patch("unisul.sistema.inteligente.reconhecer", side_effect=AssertionError),
        ):
            with self.assertRaises(Encoberto) as erro:
                localizar(p, None, self.area, self.info)
            self.assertTrue(erro.exception.acima)

    def test_faixa_estreita(self):
        self.item["caixa"][3] = 8
        with patch(
            "unisul.sistema.inteligente.estrutura", return_value=self.dados
        ) as ler:
            with self.assertRaises(Encoberto):
                localizar(self.p, None, self.area, self.info)
            ler.assert_called_once_with(self.info)

    def test_ajuste_no_controle(self):
        p = dict(novo_alvo(), dx=12, dy=1)
        self.assertEqual(pontos_de_teste(QRect(*self.item["caixa"]), p)[0], (694, 251))
