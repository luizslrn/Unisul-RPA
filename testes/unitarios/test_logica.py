"""Testes do interpretador de blocos sem movimentar o mouse."""

import unittest
from concurrent.futures import Future
from unittest.mock import patch

from unisul.sistema.controle import localizar_janela
from unisul.motor.executar import Execucao
from unisul.motor.fluxo import novo, validar
from unisul.motor.logica import comparar, substituir_vars
from unisul.sistema.tela import Ausente


def passo(t, **kw):
    return dict(novo(t), **kw)


@patch("unisul.motor.executar.Entrada")
class TestesLogica(unittest.TestCase):
    def test_ramos_e_linhas(self, entrada):
        passos = [
            passo("set", nome="lista", texto="Início"),
            passo(
                "each",
                corpo=[
                    passo(
                        "if",
                        texto="{{Preço}}",
                        operador="Maior que",
                        valor="10,50",
                        entao=[
                            passo("set", nome="lista", texto="{{lista}} {{indice}}A")
                        ],
                        senao=[
                            passo("set", nome="lista", texto="{{lista}} {{indice}}B")
                        ],
                    )
                ],
            ),
            passo("set", nome="fim", texto="{{lista}}!"),
        ]
        job = Execucao(passos, [{"Preço": "10,50"}, {"Preço": "10.51"}, {"Preço": "8"}])
        list(job.fluxo)
        self.assertEqual(job.variaveis["fim"], "Início 1B 2A 3B!")

    def test_lista_aninhada(self, entrada):
        job = Execucao(
            [
                passo("set", nome="s", texto=""),
                passo(
                    "each",
                    fonte="lista",
                    texto="A|B",
                    corpo=[
                        passo(
                            "each",
                            fonte="lista",
                            texto="C|D",
                            nome="outro",
                            corpo=[
                                passo(
                                    "set",
                                    nome="s",
                                    texto="{{s}}{{item}}{{outro}}{{indice}}",
                                )
                            ],
                        ),
                        passo("set", nome="s", texto="{{s}}-{{indice}}-"),
                    ],
                ),
            ],
            [{}],
        )
        list(job.fluxo)
        self.assertEqual(job.variaveis["s"], "AC1AD2-1-BC1BD2-2-")

    def test_ramo_inativo(self, entrada):
        job = Execucao(
            [
                passo(
                    "if",
                    texto="não",
                    entao=[
                        passo("key", tecla="Enter"),
                        passo("set", texto="{{ausente}}"),
                    ],
                    senao=[passo("key", tecla="Tab")],
                )
            ],
            [{}],
        )
        list(job.fluxo)
        job.entrada.tecla.assert_called_once_with("Tab")

    def test_validacao(self, entrada):
        for p in [
            novo("each"),
            novo("if"),
            novo("window"),
            passo("until", texto="A", segundos=-1),
            passo("set", nome="a b"),
            passo("if", texto="sim", senao=[novo("ocr")]),
            passo("exists", texto="Sim", area=[0, 0, 0, 1]),
        ]:
            with self.subTest(p=p), self.assertRaises(ValueError):
                validar([p])
        p = novo("key")
        for _ in range(9):
            p = passo("if", texto="a", entao=[p])
        with self.assertRaises(ValueError):
            validar([p])
        with self.assertRaises(ValueError):
            Execucao([passo("each", corpo=[novo("key")])], [{}])

    def test_protecao_recursiva(self, entrada):
        with self.assertRaisesRegex(ValueError, "formulário"):
            Execucao(
                [passo("if", texto="sim", senao=[passo("window", texto="Teste")])],
                [{}],
                protecao=lambda p: None,
            )

    def test_titulo_unico(self, entrada):
        lista = [(5, "Texto"), (8, "Texto novo")]
        self.assertEqual(localizar_janela(lista, "texto", True), 5)
        self.assertEqual(localizar_janela(lista, "novo"), 8)
        self.assertIsNone(localizar_janela(lista, "Nada"))
        with self.assertRaises(ValueError):
            localizar_janela(lista, "texto")

    def test_espera_e_timeout(self, entrada):
        def futuro():
            f = Future()
            f.set_exception(Ausente())
            return f

        for parar in [True, False]:
            job = Execucao(
                [passo("until", texto="XYZ", parar=parar, segundos=1), novo("key")],
                [{}],
            )
            with (
                patch("unisul.motor.executar.monotonic", side_effect=[0, 0, 0.2, 1.1]),
                patch("unisul.motor.executar.captura"),
                patch("unisul.motor.executar.OCR.submit", return_value=futuro()),
            ):
                if parar:
                    with self.assertRaises(TimeoutError):
                        list(job.fluxo)
                    job.entrada.tecla.assert_not_called()
                else:
                    list(job.fluxo)
                    self.assertEqual(job.variaveis["encontrado"], "não")
                    job.entrada.tecla.assert_called_once_with("Tab")

    def test_falha_motor_nao_e_ausencia(self, entrada):
        f = Future()
        f.set_exception(RuntimeError("Tesseract indisponível"))
        job = Execucao([passo("exists", texto="Teste"), novo("key")], [{}])
        with (
            patch("unisul.motor.executar.captura"),
            patch("unisul.motor.executar.OCR.submit", return_value=f),
            self.assertRaises(RuntimeError),
        ):
            list(job.fluxo)
        job.entrada.tecla.assert_not_called()

    def test_operadores(self, entrada):
        self.assertTrue(comparar(" São Paulo ", "Contém", "PAULO"))
        self.assertTrue(comparar(" ", "Está vazio", ""))
        self.assertFalse(comparar("abc", "Diferente de", "ABC"))
        with self.assertRaises(ValueError):
            comparar("N/A", "Maior que", "4")
        with self.assertRaises(ValueError):
            substituir_vars("{{falta}}", {})

    def test_foco(self, entrada):
        job = Execucao([passo("window", texto="Teste"), novo("key")], [{}])
        with patch("unisul.motor.executar.controle") as c:
            c.return_value.listar.return_value = [(1, "Teste")]
            c.return_value.ativa.return_value = False
            with self.assertRaisesRegex(RuntimeError, "foco"):
                list(job.fluxo)
        job.entrada.tecla.assert_not_called()


if __name__ == "__main__":
    unittest.main()
