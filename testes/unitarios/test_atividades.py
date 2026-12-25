"""Execução e validação de grupos, sem interagir com a tela."""

from unittest import TestCase
from unittest.mock import patch, call
from unisul.motor.fluxo import novo, validar
from unisul.motor.executar import Execucao
from unisul.motor.logica import iterar, sem_grupos, por_linha


def grupo(*acoes, fechado=True):
    return dict(
        novo("group"), titulo="Recepção de NF-e", recolhido=fechado, acoes=list(acoes)
    )


class Atividades(TestCase):
    @patch("unisul.motor.executar.Entrada")
    def test_ordem_e_dados(self, entrada):
        for fechado in [True, False]:
            entrada.reset_mock()
            acao = dict(novo("set"), nome="s", texto="{{s}}{{indice}}-{{Nome}}")
            cond = dict(
                novo("if"),
                texto="{{Nome}}",
                valor="Ada",
                entao=[grupo(acao)],
                senao=[grupo(novo("key"))],
            )
            loop = dict(novo("each"), corpo=[grupo(cond)])
            passos = [
                dict(novo("set"), nome="s", texto=""),
                grupo(loop, grupo(), fechado=fechado),
                grupo(dict(novo("key"), tecla="Enter")),
                dict(novo("set"), nome="fim", texto="{{s}}!"),
            ]
            self.assertTrue(por_linha(passos))
            job = Execucao(passos, [{"Nome": "Ada"}, {"Nome": "Ana"}, {"Nome": "Ada"}])
            list(job.fluxo)
            self.assertEqual(job.registros, 3)
            self.assertEqual(job.variaveis["fim"], "1-Ada3-Ada!")
            self.assertEqual(
                job.entrada.tecla.call_args_list, [call("Tab"), call("Enter")]
            )
            self.assertEqual(len(job.numeros), len(list(iterar(passos))))

    @patch("unisul.motor.executar.Entrada")
    def test_verificacoes_antes_de_rodar(self, entrada):
        with self.assertRaisesRegex(ValueError, "coluna ausente"):
            Execucao(
                [novo("key"), grupo(dict(novo("fill"), texto="{{Ausente}}"))], [{}]
            )
        with self.assertRaisesRegex(ValueError, "formulário"):
            Execucao(
                [grupo(dict(novo("window"), texto="Planilha"))],
                [{}],
                protecao=lambda p: None,
            )
        entrada.assert_not_called()

    def test_formato(self):
        for g in [
            dict(grupo(), recolhido=1),
            dict(grupo(), titulo="x" * 101),
            grupo({"tipo": "inválido"}),
            dict(grupo(), acoes=None),
            grupo(*[novo("key") for _ in range(500)]),
        ]:
            with self.assertRaises(ValueError):
                validar([g], False)
        g = novo("key")
        for _ in range(8):
            g = grupo(g)
        validar([g])
        with self.assertRaises(ValueError):
            validar([grupo(g)])

    def test_confirmacao_fiscal(self):
        fim = dict(novo("key"), tecla="Enter")
        nfe = dict(
            novo("nfe"),
            area=[1, 2, 30, 15],
            texto="Confirmada",
            corpo=[grupo(novo("wait"), grupo(fim)), grupo()],
        )
        validar([grupo(grupo(nfe))])
        self.assertIs(list(sem_grupos(nfe["corpo"]))[-1], fim)
        for passos in [
            [grupo(nfe), nfe],
            [dict(novo("if"), texto="sim", entao=[grupo(nfe)])],
            [grupo(nfe, dict(novo("each"), corpo=[novo("key")]))],
        ]:
            with self.assertRaises(ValueError):
                validar(passos)
        nfe["corpo"].append(grupo(novo("wait")))
        with self.assertRaisesRegex(ValueError, "último passo"):
            validar([grupo(nfe)])
