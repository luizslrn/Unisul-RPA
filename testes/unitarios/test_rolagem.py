"""Validação e execução simulada da rolagem sem acessar o desktop."""

import sys
import unittest
from unittest.mock import Mock, patch, call
from concurrent.futures import Future
from PySide6.QtCore import QRect
from PySide6.QtGui import QImage

from unisul.sistema.acessibilidade import parte_visivel
from unisul.motor.executar import Execucao
from unisul.motor.fluxo import validar, novo
from unisul.sistema.inteligente import SemEstrutura, Encoberto
from unisul.sistema.rolagem import ACOES, POSICOES, nova_busca, destino, sentido
from unisul.sistema.tela import Ausente, Entrada


class Configuracao(unittest.TestCase):
    def test_formatos(self):
        p = novo("scroll")
        validar([p])
        for campo, valor in (
            ("direcao", "outra"),
            ("onde", 2),
            ("ponto", [1.5, 0]),
            ("quantidade", True),
            ("quantidade", 101),
            ("intervalo", float("nan")),
            ("onde", POSICOES[2]),
        ):
            with self.assertRaises(ValueError):
                validar([dict(p, **{campo: valor})])
        for valor in (
            None,
            {},
            dict(nova_busca(), limite=0),
            dict(nova_busca(), acao="tentar"),
        ):
            with self.assertRaises(ValueError):
                validar([dict(novo("smart"), texto="Procurar", busca=valor)])
        with self.assertRaises(ValueError):
            validar([dict(novo("click"), ponto=[2, 3], busca=nova_busca())])
        with self.assertRaisesRegex(ValueError, "formulário"):
            Execucao([p], [{}], lambda ponto: None)

    def test_posicao_e_direcao(self):
        rect = QRect(100, 100, 200, 50)
        self.assertEqual(destino(novo("scroll"), rect), rect.center())
        with self.assertRaisesRegex(ValueError, "fora"):
            destino(dict(novo("scroll"), onde="Ponto indicado", ponto=[1, 2]), rect)
        c = dict(nova_busca(), direcao="Automática")
        self.assertEqual(sentido(c, 1, 0), "Para baixo")
        self.assertEqual(sentido(c, 2, 2), "Para cima")
        self.assertEqual(sentido(c, 6, 0), "Para cima")

    def test_item_parcial(self):
        self.assertEqual(
            parte_visivel((10, 60, 70, 45), (0, 90, 110, 180)), (10, 90, 70, 15)
        )

    def test_eventos_windows(self):
        entrada = Entrada.__new__(Entrada)
        entrada.api = Mock()
        with patch.object(sys, "platform", "win32"):
            entrada.rolar(False)
            entrada.rolar(True)
        self.assertEqual(
            entrada.api.mouse_event.call_args_list,
            [call(2048, 0, 0, -120, 0), call(2048, 0, 0, 120, 0)],
        )
        entrada.api.SetCursorPos.assert_not_called()


class Busca(unittest.TestCase):
    def setUp(self):
        def simular(nome, **kw):
            ctx = patch(nome, **kw)
            obj = ctx.start()
            self.addCleanup(ctx.stop)
            return obj

        self.entrada = simular("unisul.motor.executar.Entrada").return_value
        self.area = QRect(10, 10, 100, 100)
        self.info = (123, 321, self.area)
        img = QImage(100, 100, QImage.Format_RGB32)
        img.fill(0xFFFFFFFF)
        simular(
            "unisul.sistema.rolagem.preparar_alvo",
            return_value=(img, self.area, self.info),
        )
        self.janela = simular("unisul.sistema.rolagem.janela", return_value=self.info)
        simular("unisul.sistema.rolagem.posicao_mouse", return_value=self.area.center())
        simular("unisul.sistema.rolagem.verificar_alvo")
        self.hora = simular("unisul.sistema.rolagem.monotonic", return_value=0)
        self.envio = simular("unisul.motor.executar.OCR").submit
        self.p = dict(novo("smart"), texto="Recife", busca=nova_busca())
        self.ok = (QRect(20, 30, 20, 20), "Estrito")

    def job(self, *resultados):
        fs = []
        for valor in resultados:
            f = Future()
            if isinstance(valor, Exception):
                f.set_exception(valor)
            else:
                f.set_result(valor)
            fs.append(f)
        self.envio.side_effect = fs
        return Execucao([self.p], [{}])

    def test_ausente_e_encontrado(self):
        job = self.job(Ausente(), self.ok)
        list(job.fluxo)
        self.entrada.rolar.assert_called_once_with(False)
        self.entrada.clicar.assert_called_once_with(29, 39, 0)

    def test_espera_sem_rolar(self):
        self.p["busca"] = nova_busca(ACOES[1])
        list(self.job(Ausente(), self.ok).fluxo)
        self.entrada.rolar.assert_not_called()
        self.entrada.clicar.assert_called_once()

    def test_nao_rola_se_visivel(self):
        list(self.job(self.ok).fluxo)
        self.entrada.rolar.assert_not_called()

    def test_falhas_interrompem(self):
        for falha in (ValueError("ambíguo"), SemEstrutura("falha de acessibilidade")):
            with self.assertRaises(ValueError):
                list(self.job(falha).fluxo)
        self.janela.return_value = (321, 2, self.area)
        with self.assertRaisesRegex(ValueError, "janela mudou"):
            list(self.job(Ausente()).fluxo)
        self.entrada.rolar.assert_not_called()
        self.entrada.clicar.assert_not_called()

    def test_cabecalho_na_direcao_automatica(self):
        self.p["busca"].update(direcao="Automática", limite=30, intervalo=0.30)
        job = self.job(Encoberto(True), self.ok)
        list(job.fluxo)
        self.entrada.rolar.assert_called_once_with(True)
        self.entrada.clicar.assert_called_once_with(29, 39, 0)
        self.assertIn("Alvo encoberto", job.historico[-1])

    def test_rodape_e_limite(self):
        self.p["busca"]["direcao"] = "Automática"
        job = self.job(Encoberto(False))
        while not self.entrada.rolar.called:
            next(job.fluxo)
        self.entrada.rolar.assert_called_once_with(False)
        self.hora.return_value = 16
        with self.assertRaisesRegex(TimeoutError, "encoberto"):
            list(job.fluxo)
        self.entrada.clicar.assert_not_called()

    def test_tempo_esgotado(self):
        job = self.job(Ausente(), self.ok)
        while not self.entrada.rolar.called:
            next(job.fluxo)
        self.hora.return_value = 16
        with self.assertRaisesRegex(TimeoutError, "Tempo limite"):
            list(job.fluxo)
        self.entrada.clicar.assert_not_called()
