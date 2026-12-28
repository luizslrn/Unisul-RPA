import unittest
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from decimal import Decimal
from unittest.mock import patch, Mock
from unisul.motor.fluxo import validar, novo
from unisul.motor.contrato import serializar
from unisul.motor.catalogo import ACOES
from unisul.motor.expressoes import avaliar
from unisul.motor.executar import Execucao
from unisul.dados.operacoes import resolver, operar, consultar
from unisul.studio.previa import ativos
from unisul.studio.edicao import editar, preferencias, aplicar_preferencias
from unisul.sistema.tela import Ausente
from unisul.sistema.inteligente import Encoberto
from unisul.sistema.acessibilidade_windows import conferir_ponto


def passo(t, **kw):
    return dict(novo(t), **kw)


def executar(passos):
    with patch("unisul.motor.executar.Entrada"):
        e = Execucao(passos, [{}])
        try:
            list(e.fluxo)
        finally:
            e.pool.shutdown()
    return e.variaveis


class Previa(unittest.TestCase):
    def test_esquemas(self):
        for t in ACOES:
            with self.subTest(t=t):
                self.assertEqual(validar([novo(t)], False), [novo(t)])

    def test_exemplos(self):
        for path in (Path(__file__).resolve().parents[2] / "exemplos/previa016").glob(
            "*.json"
        ):
            a = validar(json.loads(path.read_text(encoding="utf8"))["passos"])
            self.assertEqual(validar(serializar(a)), a)

    def test_calculo(self):
        self.assertEqual(
            avaliar(
                "Valor01 + {{Valor 02}}", {"Valor01": "1.200,33", "Valor 02": "2,67"}
            ),
            Decimal("1203.00"),
        )
        self.assertEqual(
            avaliar('FormatarData(Data("28/02/2024")+Dias(1))', {}), "29/02/2024"
        )
        self.assertEqual(avaliar("Moeda(0.10+0.20)", {}), "0,30")
        self.assertEqual(avaliar('Item(it, "id")', {"it": {"id": 7}}), 7)

    def test_expressoes_limitadas(self):
        self.assertEqual(avaliar("[1,2]", {}), [1, 2])
        for x in (
            "abc.atributo",
            "open('arquivo')",
            "10**100",
            "1/0",
            "[" + "1," * 100 + "]",
            "1+" * 150 + "2",
        ):
            with self.assertRaises(ValueError):
                avaliar(x, {})
        self.assertEqual(avaliar("{{col}}", {"col": "Hoje()"}), "Hoje()")

    def test_lacos(self):
        inc = passo("expression", nome="n", formula="n+1")
        self.assertEqual(
            executar(
                [
                    passo("expression", nome="n", formula="0"),
                    passo("while", formula="n < 2", passos=[inc]),
                    passo("do_until", formula="n >= 4", passos=[inc.copy()]),
                    passo("subflow", isolado=True, passos=[inc.copy()]),
                ]
            ),
            {"n": 4},
        )
        with self.assertRaisesRegex(RuntimeError, "iterações"):
            executar(
                [passo("while", formula="True", maximo=2, passos=[passo("continue")])]
            )
        self.assertEqual(
            executar([passo("while", formula="True", passos=[passo("break")])]), {}
        )

    def test_referencias(self):
        e = passo("element", texto="Salvar")
        with self.assertRaisesRegex(ValueError, "duplicado"):
            validar([e, e.copy()])
        with self.assertRaisesRegex(ValueError, "não definido"):
            validar([passo("smart", ref="x")])
        with self.assertRaisesRegex(ValueError, "substituir"):
            validar(
                [
                    e,
                    passo(
                        "fill",
                        ref="campo",
                        texto="Teste",
                        conferir=True,
                        tentativas=1,
                        substituir=False,
                    ),
                ]
            )

    def test_passo_inativo(self):
        p = [passo("group", acoes=[passo("wait")])]
        editar(p[0]["acoes"], 0).desativado = True
        editar(p, 0).anotacao = "Aguardar"
        novo_fluxo = json.loads(json.dumps(p))
        aplicar_preferencias(novo_fluxo, preferencias(p))
        self.assertEqual(novo_fluxo[0].anotacao, "Aguardar")
        self.assertEqual(ativos(novo_fluxo)[0]["acoes"], [])
        self.assertTrue(novo_fluxo[0]["acoes"])
        with self.assertRaises(ValueError):
            ativos(novo_fluxo + [novo("nfe")])

    def test_arquivos(self):
        with TemporaryDirectory() as pasta:
            d = Path(pasta)
            (d / "a.xml").write_text('<doc xmlns="teste"><n>5</n></doc>')
            self.assertEqual(operar(d, passo("xml", caminho="a.xml", tag="n")), "5")
            copiar = passo("copy_file", caminho="a.xml", destino="b.xml")
            operar(d, copiar)
            with self.assertRaises(FileExistsError):
                operar(d, copiar)
            operar(d, passo("move_file", caminho="b.xml", destino="c.xml"))
            operar(d, passo("rename_file", caminho="c.xml", destino="d.xml"))
            self.assertEqual(operar(d, novo("list_files")), ["a.xml", "d.xml"])
            for x in ("../fora", str(d / "a.xml")):
                with self.assertRaises(ValueError):
                    resolver(d, x)

    def test_api(self):
        with self.assertRaises(ValueError):
            consultar("http://example.invalid", False)
        with patch("unisul.dados.operacoes.build_opener") as cliente:
            cliente.return_value.open.return_value.__enter__.return_value.read.return_value = b'{"valor":3}'
            self.assertEqual(consultar("https://example.invalid", True), {"valor": 3})

    def test_sem_repetir_clique(self):
        def ausente(self, p, acao, *args):
            yield 0
            chamadas.append(acao)
            if acao != "smart":
                raise Ausente("ausente")

        chamadas = []
        with patch.object(Execucao, "consultar_alvo", ausente):
            with self.assertRaises(TimeoutError):
                executar(
                    [
                        passo("element", texto="Salvar"),
                        passo(
                            "smart",
                            ref="campo",
                            depois="Aparecer",
                            verificar_ref="campo",
                            prazo=1,
                        ),
                    ]
                )
        self.assertEqual(chamadas.count("smart"), 1)

    def test_encoberto_nao_e_ausente(self):
        with patch.object(Execucao, "consultar_alvo", side_effect=Encoberto(True)):
            p = novo("wait_element")
            p["target"] = {"ref": "campo"}
            p["options"]["condition"] = "vanish"
            with self.assertRaises(Encoberto):
                executar([passo("element", texto="Salvar"), p])

    def test_valor_windows(self):
        uia = Mock()
        uia.ElementFromHandle.return_value.CurrentProcessId = 1
        uia.CompareElements.return_value = False
        campo = uia.ElementFromPoint.return_value
        campo.configure_mock(
            CurrentControlType=50004,
            CurrentIsEnabled=True,
            CurrentIsPassword=False,
            CurrentName="Total",
            CurrentAutomationId="total",
            CurrentIsOffscreen=False,
        )
        campo.CurrentBoundingRectangle.configure_mock(
            left=1, top=2, right=31, bottom=22
        )
        campo.GetCurrentPropertyValue.side_effect = lambda k: {
            30043: True,
            30045: "12,13",
        }[k]
        from unisul.sistema.acessibilidade_windows import PAPEIS

        c = dict(
            alvo=dict(
                papel=PAPEIS[50004],
                texto="Total",
                identificador="total",
                caixa=[1, 2, 30, 20],
            ),
            ler=True,
            pontos=[[10, 10]],
        )
        self.assertTrue(conferir_ponto(uia, 2, 1, c))
        self.assertEqual(c.pop("valor"), "12,13")
        campo.CurrentIsPassword = True
        self.assertFalse(conferir_ponto(uia, 2, 1, c))
        self.assertNotIn("valor", c)

    def test_contexto_web(self):
        with self.assertRaisesRegex(ValueError, "ambiente"):
            validar(
                [
                    passo("element", origem="CSS", seletor="#nome"),
                    passo("smart", ref="campo"),
                ]
            )
        with self.assertRaisesRegex(ValueError, "CSS"):
            validar(
                [passo("browser", url="https://example.invalid", passos=[passo("key")])]
            )

    def test_repetir_apenas_campo(self):
        chamadas = []

        def consultar(self, p, acao, *args):
            yield 0
            chamadas.append(acao)

        def checar(self, *args):
            yield 0
            if chamadas.count("fill") == 1:
                raise TimeoutError("Valor divergente")
            return True

        with (
            patch.object(Execucao, "consultar_alvo", consultar),
            patch.object(Execucao, "aguardar_ref", checar),
        ):
            with patch("unisul.motor.extensoes.Navegador"):
                executar(
                    [
                        passo("element", origem="CSS", seletor="#nome"),
                        passo(
                            "browser",
                            url="https://example.invalid",
                            passos=[
                                passo(
                                    "fill",
                                    ref="campo",
                                    texto="ABC",
                                    conferir=True,
                                    tentativas=1,
                                    final="Enter",
                                )
                            ],
                        ),
                    ]
                )
        self.assertEqual(chamadas, ["fill", "fill", "final"])
