"""Cobertura dos arquivos antigos e do contrato UI Automation, sem mover o mouse."""

import copy
import json
import sys
import unittest
from types import SimpleNamespace as NS
from unittest.mock import Mock, patch

from PySide6.QtCore import QRect
from PySide6.QtGui import QImage

from unisul.sistema import acessibilidade_windows as uia
from unisul.motor.fluxo import novo, validar
from unisul.sistema.inteligente import (
    PERFIS,
    estrutura,
    indicar,
    janela,
    localizar,
    por_estrutura,
)
from unisul.studio.painel_inteligente import CliqueEmEdicao, metodo_atual


class TesteClique(unittest.TestCase):
    def test_rascunhos_e_json(self):
        ponto = dict(novo("click"), modo=2, ponto=[20, 32])
        p = CliqueEmEdicao(ponto, "Texto (OCR)")
        p.update(texto="Alterar", dx=-4, dy=5, area=[2, 3, 100, 120])
        q = CliqueEmEdicao(p, "Elemento")
        q.update(ancora="Beta", identificador="bt")
        self.assertEqual(q["modo"], 2)
        self.assertEqual(q["texto"], "Alterar")
        self.assertEqual(q["area"], p["area"])
        r = CliqueEmEdicao(q, "Ponto fixo")
        self.assertEqual(json.loads(json.dumps(r)), ponto)
        self.assertEqual(CliqueEmEdicao(copy.deepcopy(r), "Elemento"), q)
        self.assertEqual(CliqueEmEdicao(r, "Texto (OCR)"), p)
        validar([dict(novo("group"), acoes=[r, p, q])])

    def test_arquivo_08(self):
        p = dict(novo("smart"), texto="Cadastrar", perfil="Estrutura (Linux)")
        validar([p])
        self.assertEqual(metodo_atual(p), "Elemento")
        with (
            patch(
                "unisul.sistema.inteligente.estrutura",
                return_value={"aplicativo": "Firefox", "itens": []},
            ),
            patch("unisul.sistema.inteligente.reconhecer", side_effect=AssertionError),
        ):
            with self.assertRaisesRegex(ValueError, "estrutura"):
                localizar(p, QImage(), QRect(0, 0, 500, 500), None)

    def test_janela_windows(self):
        with (
            patch.object(sys, "platform", "win32"),
            patch("unisul.sistema.controle.Windows") as windows,
        ):
            windows.return_value.primeiro_plano.return_value = (
                456,
                20,
                (-8, -8, 1280, 720),
            )
            info = janela()
            self.assertEqual(info, (456, 20, QRect(-8, -8, 1280, 720)))
            with patch(
                "unisul.sistema.inteligente.subprocess.run",
                return_value=NS(stdout=b'{"aplicativo":"Teste.exe","itens":[]}'),
            ) as rodar:
                self.assertEqual(estrutura(info)["aplicativo"], "Teste.exe")
                cmd = rodar.call_args.args[0]
                self.assertEqual(cmd[:2], [sys.executable, "-I"])
                self.assertTrue(cmd[2].endswith("acessibilidade_windows.py"))
                self.assertEqual(cmd[3:], ["456", "20"])

    def test_janela_invalida(self):
        from unisul.sistema.controle import Windows
        import ctypes

        w = Windows.__new__(Windows)
        w.u = Mock()
        w.c = ctypes
        w.u.GetForegroundWindow.return_value = 0
        with self.assertRaisesRegex(ValueError, "Ative"):
            w.primeiro_plano()

    def test_provedor_uia(self):
        def el(n, t, x, y, ident="", ativo=True):
            return NS(
                CachedIsPassword=False,
                CachedIsOffscreen=False,
                CachedName=n,
                CachedAutomationId=ident,
                CachedIsEnabled=ativo,
                CachedControlType=t,
                CachedBoundingRectangle=NS(left=x, top=y, right=x + 70, bottom=y + 20),
            )

        controles = [
            NS(CachedIsPassword=True),
            NS(CachedIsPassword=False, CachedIsOffscreen=True),
            el("Editar", 50000, 120, 20, "id1"),
            el("Editar", 50000, 120, 80, "id2"),
            el("Beta", 50020, 10, 80),
            el("Salvar", 50000, 220, 80, "id3", False),
        ]
        leitor = Mock()
        janela = leitor.ElementFromHandle.return_value
        janela.CurrentProcessId = 20
        janela.FindAllBuildCache.return_value = NS(
            Length=len(controles), GetElement=controles.__getitem__
        )
        dados = {"aplicativo": "app.exe", "itens": uia.coletar(leitor, 456, 20)}
        self.assertEqual(len(dados["itens"]), 4)
        janela.FindAllBuildCache.assert_called_once_with(
            4, leitor.ControlViewCondition, leitor.CreateCacheRequest.return_value
        )
        p = dict(novo("smart"), **indicar(dados, (130, 86)))
        area = QRect(0, 0, 500, 500)
        self.assertEqual(p["identificador"], "id2")
        self.assertEqual(p["papel"], "button")
        self.assertEqual(
            por_estrutura(dados, p, area), (QRect(120, 80, 70, 20), "Estrito")
        )
        p.update(identificador="", ancora="Beta", aproximar=True, texto="Editar.")
        self.assertEqual(
            por_estrutura(dados, p, area), (QRect(120, 80, 70, 20), "Aproximado")
        )
        with self.assertRaisesRegex(ValueError, "desabilitado"):
            indicar(dados, (222, 85))
        with self.assertRaisesRegex(ValueError, "diferente"):
            uia.coletar(leitor, 456, 19)
        janela.FindAllBuildCache.return_value.Length = 2501
        self.assertIn("erro", uia.coletar(leitor, 456, 20))

    def test_falha_uia_nao_clica(self):
        with (
            patch.object(sys, "platform", "win32"),
            patch("unisul.sistema.inteligente.subprocess.run", side_effect=OSError),
            patch("unisul.sistema.inteligente.reconhecer", side_effect=AssertionError),
        ):
            with self.assertRaisesRegex(ValueError, "UI Automation"):
                localizar(
                    dict(novo("smart"), texto="Salvar", perfil=PERFIS[1]),
                    QImage(),
                    QRect(0, 0, 500, 500),
                    (12, 34, QRect()),
                )
