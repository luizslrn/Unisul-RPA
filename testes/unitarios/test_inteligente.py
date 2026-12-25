"""Testes sem captura real e sem enviar cliques à sessão do usuário."""

import json
import unittest
from unittest.mock import patch
from PySide6.QtCore import QRect, QPoint
from PySide6.QtGui import QImage
from unisul.motor.fluxo import novo, validar
from unisul.sistema.inteligente import (
    escolher,
    indicar,
    localizar,
    PERFIS,
    parecido,
    ponto_final,
    recorte,
    resolver_variaveis,
    verificar_alvo,
)
from unisul.sistema.tela import Ausente


def item(nome, x, y, tipo="button", ident=""):
    return dict(
        texto=nome, papel=tipo, identificador=ident, caixa=[x, y, 72, 20], ativo=True
    )


def alvo(**kw):
    return dict(novo("smart"), **kw)


class TestesInteligentes(unittest.TestCase):
    def setUp(self):
        self.area = QRect(100, 150, 360, 175)
        self.img = QImage(360, 175, QImage.Format_RGB32)
        self.img.fill(0xFFFFFFFF)
        for x in range(30, 42):
            self.img.setPixel(x, 30, 0xFF121212)
        self.foto = recorte(self.img.copy(28, 27, 16, 8))
        self.itens = [
            item("Editar", 230, 190, ident="bt1"),
            item("Editar", 230, 240, ident="bt2"),
            item("Alpha", 105, 190, "label"),
            item("Beta", 105, 240, "label"),
        ]
        self.dados = {"aplicativo": "Firefox", "itens": self.itens}

    def resolver(self, p):
        with patch("unisul.sistema.inteligente.estrutura", return_value=self.dados):
            return localizar(p, self.img, self.area, None)

    def test_indicar_e_mover(self):
        p = alvo(**indicar(self.dados, [245, 196]))
        self.assertEqual(p["identificador"], "bt1")
        self.itens[0]["caixa"][0] += 40
        self.assertEqual(self.resolver(p), (QRect(270, 190, 72, 20), "Estrito"))
        p["papel"] = "link"
        with self.assertRaises(Ausente):
            self.resolver(p)

    def test_ancora(self):
        p = alvo(texto="Editar", ancora="Beta")
        self.assertEqual(self.resolver(p)[0].y(), 240)
        p["lado"] = "À direita"
        with self.assertRaises(Ausente):
            self.resolver(p)
        p["ancora"] = "Alpha"
        self.itens.append(item("Alpha", 120, 270, "label"))
        with self.assertRaisesRegex(ValueError, "Âncora repetida"):
            self.resolver(p)

    def test_aproximado_optativo(self):
        p = alvo(texto="Editar cadastro")
        self.itens[0]["texto"] = "Editar cadastro."
        with self.assertRaises(Ausente):
            self.resolver(p)
        p["aproximar"] = True
        self.assertEqual(self.resolver(p)[1], "Aproximado")
        self.itens[1]["texto"] = p["texto"]
        self.assertEqual(self.resolver(p)[1], "Estrito")
        self.itens[1]["texto"] = "Editar cadastro!"
        with self.assertRaisesRegex(ValueError, "Mais de um"):
            self.resolver(p)
        self.assertFalse(parecido("Processar item 1", "Processar item 2"))
        self.assertFalse(parecido("Não confirmar pagamento", "Confirmar pagamento"))

    def test_ambiguo_nao_usa_imagem(self):
        p = alvo(texto="Editar", perfil=PERFIS[1], imagem=self.foto)
        with self.assertRaisesRegex(ValueError, "Mais de um"):
            self.resolver(p)
        p["identificador"] = "bt1"
        self.itens[0]["ativo"] = False
        with self.assertRaisesRegex(ValueError, "desabilitado"):
            self.resolver(p)
        p["aplicativo"] = "Outro"
        with self.assertRaisesRegex(ValueError, "aplicativo"):
            self.resolver(p)

    def test_imagem_e_ordem(self):
        p = alvo(
            texto="Editar", identificador="bt1", perfil=PERFIS[1], imagem=self.foto
        )
        validar(json.loads(json.dumps([p])))
        self.assertEqual(self.resolver(p)[1], "Estrito")
        p["texto"] = "Faltando"
        self.assertEqual(self.resolver(p), (QRect(128, 177, 16, 8), "Imagem"))
        p["perfil"] = PERFIS[2]
        for x in range(110, 122):
            self.img.setPixel(x, 90, 0xFF121212)
        with self.assertRaisesRegex(ValueError, "Mais de um"):
            self.resolver(p)

    def test_rdp_ocr_com_ancora(self):
        grupos = [
            [("Editar", QRect(100, 10, 21, 20), 95)],
            [
                ("Beta", QRect(20, 50, 30, 20), 92),
                ("Editar", QRect(100, 50, 21, 20), 88),
            ],
        ]
        p = alvo(texto="Editar", ancora="Beta", perfil=PERFIS[2])
        with (
            patch("unisul.sistema.inteligente.estrutura", side_effect=AssertionError),
            patch("unisul.sistema.inteligente.reconhecer", return_value=grupos),
        ):
            r = localizar(p, self.img, self.area, None)
            self.assertEqual(r, (QRect(200, 200, 21, 20), "OCR"))
            grupos[1][1] = ("Editar", QRect(100, 50, 21, 20), 43)
            with self.assertRaisesRegex(ValueError, "confiança"):
                self.resolver(p)

    def test_seguranca(self):
        with self.assertRaisesRegex(ValueError, "fora"):
            ponto_final(alvo(dx=500), (self.area, "OCR"), self.area)
        with patch(
            "unisul.sistema.inteligente.janela", return_value=(11, 99, self.area)
        ):
            with self.assertRaisesRegex(ValueError, "janela mudou"):
                verificar_alvo(self.img, self.area, None, QPoint(110, 190))
        with (
            patch("unisul.sistema.inteligente.janela", return_value=None),
            patch("unisul.sistema.inteligente.captura", return_value=QImage()),
        ):
            with self.assertRaisesRegex(ValueError, "tela mudou"):
                verificar_alvo(self.img, self.area, None, QPoint(110, 190))

    def test_restricoes(self):
        p = alvo(
            texto="Editar",
            ancora="{{linha}}",
            aplicativo="Firefox",
            perfil=PERFIS[1],
            imagem=self.foto,
        )
        with self.assertRaisesRegex(ValueError, "vazio"):
            resolver_variaveis(p, {"linha": " "})
        p = resolver_variaveis(p, {"linha": "Beta"})
        self.assertEqual(self.resolver(p)[0].y(), 240)
        with patch("unisul.sistema.inteligente.estrutura", side_effect=Ausente):
            with self.assertRaisesRegex(ValueError, "confirmar o aplicativo"):
                localizar(p, self.img, self.area, None)

    def test_formatos(self):
        validar([novo("smart")], False)
        for p in [
            alvo(),
            alvo(texto="A", perfil="inválido"),
            alvo(texto="A", dx=True),
            alvo(texto="A", modo=4),
            alvo(imagem=[6, 6, "fixture!"]),
            alvo(texto="A", area=[1, 2, 0, 10]),
        ]:
            with self.assertRaises(ValueError):
                validar([p])
        with self.assertRaises(ValueError):
            recorte(self.img.copy(0, 0, 12, 12))
        with self.assertRaises(Ausente):
            escolher([], None, "Acima")
