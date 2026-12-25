"""Testes sem interação com a área de trabalho."""

import json
from unittest import TestCase
from unittest.mock import Mock, patch

from PySide6.QtCore import QPoint, QRect
from PySide6.QtGui import QImage
from tempfile import TemporaryDirectory
from pathlib import Path
from unisul.motor.tratamento import salvar_captura
from unisul.sistema.drivers import OutraJanela
from unisul.motor.contrato import serializar
from unisul.motor.executar import Execucao
from unisul.motor.fluxo import novo, validar
from unisul.sistema.tela import Ausente, DestinoAlterado
from unisul.motor.tratamento import Interrupcao


def definir(texto, nome="x"):
    return dict(novo("set"), texto=texto, nome=nome)


def regra(*acoes, **op):
    return dict(novo("try"), tentar=list(acoes), **op)


def resposta(valor):
    yield 0
    if isinstance(valor, Exception):
        raise valor
    return valor


class Formato(TestCase):
    def test_captura_parcial_e_nome_unico(self):
        tela = QImage(120, 80, QImage.Format_RGB32)
        tela.fill(0)
        with (
            TemporaryDirectory() as tmp,
            patch(
                "unisul.motor.tratamento.janela",
                return_value=(1, 2, QRect(-8, -8, 100, 100)),
            ),
            patch("unisul.motor.tratamento.pasta_capturas", return_value=Path(tmp)),
            patch("unisul.motor.tratamento.captura", return_value=tela),
        ):
            a = salvar_captura(2)
            b = salvar_captura(2)
            self.assertNotEqual(a, b)
            self.assertEqual(QImage(a).rect(), QRect(0, 0, 92, 80))

    def test_campos(self):
        p = regra(novo("key"))
        for k, v in [
            ("intervalo_ms", 9),
            ("intervalo_ms", 60001),
            ("repeticoes", True),
            ("repeticoes", -1),
            ("repeticoes", 6),
            ("continuar", 1),
            ("capturar", "sim"),
            ("pasta", "local"),
        ]:
            with self.subTest(k=k, v=v), self.assertRaises(ValueError):
                validar([{**p, k: v}])
        validar([novo("try")], False)
        with self.assertRaisesRegex(ValueError, "Tentar"):
            validar([regra(novo("group"))])

    def test_json_espera_e_ramos(self):
        espera = dict(
            novo("wait_element"),
            target={"linux": {"name": "Salvar"}},
            encontrado=[definir("OK")],
        )
        a = [
            regra(
                espera,
                erro=[definir("{{erro}}")],
                continuar=True,
                capturar=True,
                repeticoes=2,
            ),
            definir("fim"),
        ]
        self.assertEqual(validar(json.loads(json.dumps(serializar(a)))), a)

    def test_lote_nao_ignora_falhas(self):
        interno = regra(definir("teste"), continuar=True)
        nfe = dict(
            novo("nfe"),
            texto="OK",
            area=[5, 5, 50, 50],
            corpo=[
                dict(novo("group"), acoes=[interno]),
                dict(novo("key"), tecla="Enter"),
            ],
        )
        with self.assertRaisesRegex(ValueError, "Interromper"):
            validar([nfe])
        interno["continuar"] = False
        validar([nfe])
        with self.assertRaisesRegex(ValueError, "principal"):
            validar([regra(nfe)])


@patch("unisul.motor.executar.Entrada")
class Motor(TestCase):
    def setUp(self):
        j = patch("unisul.motor.tratamento.janela", return_value=(1, 2, 3))
        self.janela = j.start()
        self.addCleanup(j.stop)

    def test_sucesso_pula_tratamento(self, entrada):
        job = Execucao(
            [regra(definir("OK"), erro=[novo("key")]), definir("{{x}}!")], [{}]
        )
        list(job.fluxo)
        entrada.return_value.tecla.assert_not_called()
        self.assertEqual(job.variaveis["x"], "OK!")
        self.assertEqual(job.tratados, 0)

    def test_parar_por_padrao(self, entrada):
        job = Execucao(
            [
                regra(definir("{{faltou}}"), erro=[definir("{{passo_erro}}")]),
                novo("key"),
            ],
            [{}],
        )
        with self.assertRaisesRegex(ValueError, "faltou"):
            list(job.fluxo)
        self.assertEqual(job.variaveis["x"], "2")
        self.assertIn("Passo 2", job.pos)
        entrada.return_value.tecla.assert_not_called()

    def test_repeticao_so_da_busca(self, entrada):
        p = regra(
            novo("key"),
            dict(novo("until"), texto="Abrir"),
            definir("OK"),
            repeticoes=2,
            intervalo_ms=350,
        )
        job = Execucao([p], [{}])
        job.esperar_texto = Mock(
            side_effect=[
                resposta(TimeoutError()),
                resposta(TimeoutError()),
                resposta("sim"),
            ]
        )
        tempos = list(job.fluxo)
        self.assertEqual(tempos.count(0.35), 2)
        self.assertEqual(job.esperar_texto.call_count, 3)
        entrada.return_value.tecla.assert_called_once_with("Tab")
        self.assertEqual(job.variaveis["x"], "OK")

    def test_nao_repetir_clique_enviado(self, entrada):
        p = regra(
            dict(novo("smart"), texto="Salvar"),
            repeticoes=3,
            erro=[definir("{{tentativa}}")],
            continuar=True,
        )
        job = Execucao([p], [{}])
        job.procurar_posicao = Mock(
            side_effect=[resposta(Ausente("Ausente")), resposta(QPoint(10, 20))]
        )
        entrada.return_value.clicar.side_effect = TimeoutError("Resposta incerta")
        list(job.fluxo)
        self.assertEqual(job.procurar_posicao.call_count, 2)
        entrada.return_value.clicar.assert_called_once()
        self.assertEqual(job.variaveis["x"], "2")

    def test_esgotamento_e_escopo(self, entrada):
        p = regra(
            dict(novo("until"), texto="Abrir"),
            novo("key"),
            repeticoes=1,
            continuar=True,
            capturar=True,
            erro=[definir("{{erro}}|{{passo_erro}}|{{tentativa}}|{{captura_erro}}")],
        )
        job = Execucao([p, definir("{{erro}}", "depois")], [{"erro": "da linha"}])
        job.esperar_texto = Mock(
            side_effect=[resposta(TimeoutError("A")), resposta(TimeoutError("B"))]
        )
        with patch(
            "unisul.motor.tratamento.salvar_captura", return_value="foto.png"
        ) as salvar:
            list(job.fluxo)
            salvar.assert_called_once_with(2)
        self.assertEqual(job.variaveis, {"x": "B|2|2|foto.png", "depois": "da linha"})
        entrada.return_value.tecla.assert_not_called()
        self.assertEqual(job.tratados, 1)

    def test_sem_imagem_por_padrao(self, entrada):
        job = Execucao([regra(definir("{{faltou}}"), continuar=True)], [{}])
        with patch("unisul.motor.tratamento.salvar_captura") as salvar:
            list(job.fluxo)
            salvar.assert_not_called()

    def test_erro_de_disco_preserva_falha_original(self, entrada):
        job = Execucao(
            [
                regra(
                    definir("{{faltou}}"),
                    capturar=True,
                    erro=[definir("{{captura_erro}}")],
                )
            ],
            [{}],
        )
        with (
            patch(
                "unisul.motor.tratamento.salvar_captura",
                side_effect=OSError("Sem espaço"),
            ),
            self.assertRaisesRegex(ValueError, "faltou"),
        ):
            list(job.fluxo)
        self.assertEqual(job.variaveis["x"], "")
        self.assertIn("Sem espaço", " ".join(job.historico))

    def test_falha_no_ramo_chega_ao_pai(self, entrada):
        interno = regra(definir("{{a}}"), erro=[definir("{{b}}")], continuar=True)
        job = Execucao(
            [regra(interno, erro=[definir("{{passo_erro}}")], continuar=True)], [{}]
        )
        list(job.fluxo)
        self.assertEqual(job.variaveis["x"], "4")
        self.assertEqual(job.tratados, 1)
        self.assertIsNone(job.politica)

    def test_escopo_por_item(self, entrada):
        p = regra(
            definir("{{Nome}}"),
            erro=[definir("linha {{indice}}", "ruim")],
            continuar=True,
        )
        job = Execucao(
            [dict(novo("each"), corpo=[p])], [{"outra": "A"}, {"Nome": "Ana"}]
        )
        list(job.fluxo)
        self.assertEqual(job.variaveis, {"ruim": "linha 1", "x": "Ana"})

    def test_timeout_normal_segue_ramo(self, entrada):
        espera = dict(
            novo("wait_element"),
            target={"linux": {"name": "Salvar"}},
            nao_encontrado=[definir("ausente")],
        )
        job = Execucao([regra(espera, erro=[novo("key")], repeticoes=3)], [{}])
        with (
            patch("unisul.motor.executar.driver_atual"),
            patch(
                "unisul.motor.executar.WaitEngine.poll", return_value=resposta(False)
            ) as poll,
        ):
            list(job.fluxo)
            poll.assert_called_once()
        self.assertEqual(job.variaveis["x"], "ausente")
        entrada.return_value.tecla.assert_not_called()

    def test_foco_e_cancelamento(self, entrada):
        p = regra(
            dict(novo("until"), texto="Abrir"),
            repeticoes=1,
            continuar=True,
            erro=[novo("key")],
        )
        job = Execucao([p], [{}])
        job.esperar_texto = Mock(return_value=resposta(TimeoutError()))
        self.janela.side_effect = [(1, 2, 3), (4, 5, 6)]
        with self.assertRaises(Interrupcao):
            list(job.fluxo)
        entrada.return_value.tecla.assert_not_called()
        job = Execucao([p], [{}])
        job.esperar_texto = Mock(return_value=resposta(DestinoAlterado("Mudou")))
        with self.assertRaises(DestinoAlterado):
            list(job.fluxo)
        entrada.return_value.tecla.assert_not_called()

    def test_troca_de_janela_no_ultimo_timeout(self, entrada):
        p = regra(
            dict(novo("until"), texto="Abrir"), continuar=True, erro=[novo("key")]
        )
        job = Execucao([p], [{}])
        job.esperar_texto = Mock(return_value=resposta(TimeoutError()))
        self.janela.side_effect = [(1, 2, 3), (4, 5, 6)]
        with self.assertRaises(Interrupcao):
            list(job.fluxo)
        entrada.return_value.tecla.assert_not_called()

    def test_driver_recusou_janela(self, entrada):
        p = regra(
            dict(novo("until"), texto="Abrir"), continuar=True, erro=[novo("key")]
        )
        job = Execucao([p], [{}])
        exc = TimeoutError()
        exc.__cause__ = OutraJanela("Outro aplicativo")
        job.esperar_texto = Mock(return_value=resposta(exc))
        with self.assertRaises(Interrupcao):
            list(job.fluxo)
        entrada.return_value.tecla.assert_not_called()

    def test_encerrar_durante_intervalo(self, entrada):
        p = regra(
            dict(novo("until"), texto="Abrir"),
            repeticoes=1,
            continuar=True,
            erro=[novo("key")],
        )
        job = Execucao([p], [{}])
        job.esperar_texto = Mock(return_value=resposta(TimeoutError()))
        next(job.fluxo)
        self.assertEqual(next(job.fluxo), 1)
        job.fluxo.close()
        job.esperar_texto.assert_called_once()
        entrada.return_value.tecla.assert_not_called()
        self.assertIsNone(job.politica)
