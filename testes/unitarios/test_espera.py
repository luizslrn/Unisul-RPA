"""Testes determinísticos dos leitores, do relógio e dos desvios JSON."""

import base64
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import Mock, patch

from PySide6.QtGui import QImage, QColor

from unisul.sistema.acessibilidade import via_pyatspi
from unisul.sistema.acessibilidade_windows import coletar
from unisul.motor.contrato import desserializar, serializar
from unisul.sistema.drivers import ElementState, LinuxDriver, WindowsDriver, OutraJanela
from unisul.motor.espera import WaitEngine, indicar_espera, localizar_imagem, modelo
from unisul.motor.executar import Execucao
from unisul.motor.fluxo import novo, validar

VAZIO = ElementState()
OK = ElementState(True, True, True, (10, 20, 30, 40))
ALVO = {"linux": {"name": "Editar", "role": "push button"}}
EXEMPLO = Path(__file__).resolve().parents[2] / "exemplos" / "espera.json"


class Leitores(unittest.TestCase):
    def test_uia(self):
        el = NS(
            CachedName="Abrir",
            CachedAutomationId="go",
            CachedIsPassword=False,
            CachedIsEnabled=False,
            CachedControlType=50005,
            CachedIsOffscreen=False,
            CachedBoundingRectangle=NS(left=10, top=20, right=40, bottom=60),
        )
        uia = Mock()
        raiz = uia.ElementFromHandle.return_value
        raiz.CurrentProcessId = 1
        raiz.FindAllBuildCache.return_value = NS(Length=1, GetElement=lambda i: el)
        with (
            patch("unisul.sistema.drivers.janela", return_value=(2, 1, None)),
            patch("unisul.sistema.drivers.estrutura") as ler,
        ):
            ler.side_effect = lambda info, estado: dict(
                itens=coletar(uia, 2, 1, estado), aplicativo="a.exe"
            )

            def ler_link():
                return WindowsDriver().inspect_element(
                    {"name": "Abrir", "control_type": "Hyperlink"}
                )

            self.assertEqual(ler_link(), ElementState(True, True, False, OK.rect))
            self.assertEqual(ler.call_count, 1)
            el.CachedIsOffscreen = True
            self.assertFalse(ler_link().visible)
            self.assertTrue(ler_link().found)
            self.assertFalse(coletar(uia, 2, 1))
            el.CachedIsOffscreen = False
            el.CachedBoundingRectangle.right = 10
            self.assertFalse(ler_link().visible)
            el.CachedIsPassword = True
            self.assertFalse(ler_link().found)

    def test_linux(self):
        class Acessivel(list):
            def getState(self):
                return NS(contains=estados.__contains__)

        obj = Acessivel()
        obj.name = "Editar"
        obj.getRoleName = lambda: "button"
        obj.get_attributes = lambda: {}
        comp = Mock()
        comp.getExtents.return_value = NS(x=10, y=20, width=30, height=40)
        obj.queryComponent = lambda: comp
        app = Acessivel([Acessivel([obj])])
        app.name = "app"
        app.get_process_id = lambda: 10
        api = NS(
            STATE_ACTIVE=1,
            STATE_SHOWING=2,
            STATE_VISIBLE=3,
            STATE_ENABLED=4,
            STATE_DEFUNCT=5,
            DESKTOP_COORDS=0,
            Registry=NS(getDesktop=lambda i: [app]),
        )
        estados = {1, 2, 3, 4}

        def ler():
            with (
                patch("unisul.sistema.drivers.janela", return_value=(1, 10, None)),
                patch(
                    "unisul.sistema.drivers.estrutura",
                    return_value=via_pyatspi(10, api),
                ),
            ):
                return LinuxDriver().inspect_element(ALVO["linux"])

        self.assertEqual(ler(), OK)
        comp.getExtents.assert_called_once_with(0)
        for ausente in [2, 3]:
            estados.remove(ausente)
            self.assertFalse(ler().visible)
            estados.add(ausente)
        comp.getExtents.side_effect = PermissionError("Wayland")
        self.assertEqual(ler(), ElementState(True, False, True))
        estados.add(5)
        self.assertEqual(ler(), VAZIO)


class Motor(unittest.TestCase):
    def setUp(self):
        self.t = 0.0
        self.driver = Mock(platform="linux")
        self.driver.inspect_element.return_value = VAZIO
        self.tela = Mock()
        self.motor = WaitEngine(
            self.driver, clock=lambda: self.t, sleep=self.avancar, screenshot=self.tela
        )

    def avancar(self, dt):
        self.t += dt

    def test_estabilidade(self):
        movel = ElementState(True, True, True, (10, 21, 30, 40))
        self.driver.inspect_element.side_effect = [OK, movel, VAZIO, movel, movel]
        self.assertTrue(self.motor.wait(ALVO, {"require_stable": True}))
        self.assertAlmostEqual(self.t, 0.8)

    def test_desaparecer(self):
        self.driver.inspect_element.side_effect = [
            OK,
            ValueError("árvore incompleta"),
            VAZIO,
        ]
        self.assertTrue(
            self.motor.wait(ALVO, {"condition": "vanish", "require_stable": True})
        )
        self.assertAlmostEqual(self.t, 0.4)

    def test_nao_confundir_troca_de_app_com_ausencia(self):
        self.driver.inspect_element.side_effect = OutraJanela("Aplicativo diferente")
        alvo = dict(ALVO, fallback_image="editar.png")
        self.assertFalse(
            self.motor.wait(alvo, {"condition": "vanish", "timeout_ms": 500})
        )
        self.tela.assert_not_called()

    def test_visibilidade(self):
        for st in (
            ElementState(True, False, True, OK.rect),
            ElementState(True, True, True, (0, 0, 0, 10)),
        ):
            self.driver.inspect_element.return_value = st
            self.assertFalse(
                self.motor.wait(ALVO, {"timeout_ms": 123, "require_stable": False})
            )
            self.assertTrue(
                self.motor.wait(
                    ALVO, {"require_visible": False, "require_stable": False}
                )
            )
            self.assertTrue(self.motor.wait(ALVO, {"condition": "vanish"}))

    def test_limite(self):
        with self.assertRaises(TimeoutError):
            self.motor.wait(ALVO, {"timeout_ms": 450, "on_timeout": "fail"})
        self.assertEqual(self.driver.inspect_element.call_count, 3)
        self.assertAlmostEqual(self.t, 0.45)

    def test_consulta_atrasada(self):
        def lenta(_):
            self.avancar(0.5)
            return OK

        self.driver.inspect_element.side_effect = lenta
        self.assertFalse(
            self.motor.wait(ALVO, {"timeout_ms": 400, "require_stable": False})
        )

    @patch("unisul.motor.espera.modelo")
    @patch("unisul.motor.espera.localizar_imagem")
    def test_metade(self, localizar, decodificar):
        alvo = dict(ALVO, fallback_image="botao.png")
        tempos = []
        localizar.side_effect = lambda *a: tempos.append(self.t) or OK
        self.assertTrue(self.motor.wait(alvo, {"timeout_ms": 1000}))
        self.assertEqual(tempos, [0.5, 0.7])
        decodificar.assert_called_once()
        self.assertFalse(
            self.motor.wait(alvo, {"condition": "vanish", "timeout_ms": 1000})
        )
        self.driver.inspect_element.return_value = OK
        self.tela.reset_mock()
        self.assertTrue(self.motor.wait(alvo, {"timeout_ms": 1000}))
        self.tela.assert_not_called()

    def test_recorte_real(self):
        img = QImage(101, 80, QImage.Format_RGB32)
        img.fill(QColor("black"))
        for x in range(30, 70):
            for y in range(10, 36):
                img.setPixelColor(x, y, QColor("white" if x < 50 else "red"))
        rect = (30, 10, 40, 26)
        dados = dict(
            aplicativo="app",
            itens=[
                dict(
                    texto="Editar",
                    papel="button",
                    identificador="x",
                    caixa=rect,
                    ativo=False,
                )
            ],
        )
        target = indicar_espera(dados, [42, 20], img, "win", ALVO)
        self.assertEqual(target["linux"], ALVO["linux"])
        self.assertEqual(target["win"]["control_type"], "button")
        with tempfile.TemporaryDirectory() as d:
            arq = Path(d) / "ação.png"
            png = target["fallback_image"]
            arq.write_bytes(base64.b64decode(png))
            for src in (png, "data:image/png;base64," + png, str(arq)):
                resultado = localizar_imagem((img, 5, 10), modelo(src))
                self.assertEqual(resultado.rect, (35, 20, 40, 26))
            img.fill(QColor("black"))
            self.assertFalse(localizar_imagem((img, 0, 0), modelo(png)).found)


class Fluxo(unittest.TestCase):
    def setUp(self):
        self.passos = json.loads(EXEMPLO.read_text(encoding="utf8"))["passos"]

    def test_caminho_relativo(self):
        self.passos[0]["target"]["fallback_image"] = "imagens/editar.png"
        with tempfile.TemporaryDirectory() as d:
            p = desserializar(self.passos, d)[0]
            self.assertEqual(
                Path(p["target"]["fallback_image"]), Path(d) / "imagens" / "editar.png"
            )

    def test_ids_e_juncao(self):
        blocos = validar(self.passos)
        self.assertEqual(blocos[0]["encontrado"][0]["texto"], "Pronto")
        self.assertEqual(blocos[0]["nao_encontrado"][0]["texto"], "Tempo esgotado")
        sub = validar(self.passos)[0]
        sub["nao_encontrado"] = []
        blocos[0]["encontrado"].append(sub)
        blocos.append(dict(novo("set"), nome="fim"))
        externo = serializar(blocos)
        self.assertEqual(set(externo[0]), set(self.passos[0]))
        self.assertEqual(validar(externo), blocos)
        grupo = [dict(novo("group"), acoes=blocos)]
        self.assertEqual(validar(serializar(grupo)), grupo)

    def test_invalido(self):
        for destino in ("step_1", "ausente"):
            self.passos[0]["next_if_found"] = destino
            with self.assertRaises(ValueError):
                desserializar(self.passos)
        self.passos[0]["next_if_found"] = "step_2"
        for k, v in (
            ("condition", "sumir"),
            ("timeout_ms", True),
            ("poll_interval_ms", 0),
            ("on_timeout", "else"),
            ("require_stable", 1),
        ):
            op = self.passos[0]["options"]
            with patch.dict(op, {k: v}), self.assertRaises(ValueError):
                validar(self.passos)

    @patch("unisul.motor.executar.Entrada")
    def test_execucao(self, _):
        def simular(*a):
            yield 0
            return ok

        for ok in [True, False]:
            with patch.object(WaitEngine, "poll", simular):
                job = Execucao(self.passos, [{}])
                list(job.rodar())
                self.assertEqual(
                    job.variaveis, {"resultado": "Pronto" if ok else "Tempo esgotado"}
                )
                self.assertEqual(len(job.historico), 2)
