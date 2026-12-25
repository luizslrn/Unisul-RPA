"""Depuração sem teclado, mouse nem janelas reais."""

from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from unisul.studio.depurador import valores
from unisul.studio.edicao import aplicar_preferencias, editar, paradas, preferencias
from unisul.motor.executar import Execucao
from unisul.motor.fluxo import novo
from unisul.dados.notas import Lote
from testes.unitarios.test_notas import BASE, bloco


def definir(texto):
    return dict(novo("set"), nome="x", texto=texto)


@patch("unisul.motor.executar.Entrada")
class TestesDepuracao(unittest.TestCase):
    def test_metadados_nao_interrompem_execucao_normal(self, entrada):
        a = [definir("a")]
        editar(a, 0).parada = True
        b = [definir("a")]
        aplicar_preferencias(b, preferencias(a))
        self.assertEqual(paradas(b), {1})
        self.assertNotIn("parada", b[0])
        job = Execucao(b, [{}])
        self.assertEqual(next(job.fluxo), 0)
        self.assertEqual(job.variaveis, {"x": "a"})
        self.assertFalse(job.pausado)

    def test_grupo_condicional_e_repeticao(self, entrada):
        escolha = dict(
            novo("if"),
            texto="{{Nome}}",
            valor="A",
            entao=[definir("1")],
            senao=[definir("2")],
        )
        a = [
            dict(
                novo("group"),
                recolhido=True,
                acoes=[dict(novo("each"), corpo=[escolha, definir("{{x}}!")])],
            )
        ]
        job = Execucao(a, [{"Nome": "A"}, {"Nome": "B"}])
        job.depurar({3, 6})
        pausas = []
        job.pausa.connect(lambda n, c, d: pausas.append((n, d)))
        for _ in range(40):
            if next(job.fluxo, None) is None:
                break
            if job.pausado:
                job.retomar(proximo=pausas[-1][0] == 3)
        else:
            self.fail("Fluxo não terminou")
        self.assertEqual([n for n, _ in pausas], [3, 4, 6, 3, 5, 6])
        self.assertEqual(pausas[2][1], ({"Nome": "A"}, {"x": "1"}, {"indice": "1"}))
        self.assertEqual(pausas[-1][1], ({"Nome": "B"}, {"x": "2"}, {"indice": "2"}))
        self.assertEqual(job.variaveis, {"x": "2!"})

    def test_pausa_antes_do_primeiro_e_foco_perdido(self, entrada):
        job = Execucao([novo("key")], [{}])
        job.depurar(set())
        next(job.fluxo)
        self.assertTrue(job.pausado)
        next(job.fluxo)
        job.retomar(guarda=Mock(side_effect=RuntimeError("Foco")))
        with self.assertRaisesRegex(RuntimeError, "Foco"):
            next(job.fluxo)
        entrada.return_value.tecla.assert_not_called()

    def test_origem_e_precedencia(self, entrada):
        self.assertEqual(
            valores(({"x": "a", "y": "a"}, {"x": "b", "y": "b"}, {"x": "c"})),
            {"x": ("c", "Laço"), "y": ("b", "Fluxo")},
        )

    def test_conferir_novamente_antes_do_enter(self, entrada):
        with TemporaryDirectory() as pasta:
            path = Path(pasta) / "teste.xlsx"
            copyfile(BASE, path)
            job = Execucao([bloco()], [], lote=Lote(path))
            job.depurar({2})

            def antiga(*args):
                yield 0
                return "sim"

            job.esperar_texto = Mock(side_effect=antiga)
            next(job.fluxo)
            self.assertTrue(job.pausado)
            job.esperar_texto.assert_not_called()
            job.retomar()
            next(job.fluxo)
            with self.assertRaisesRegex(ValueError, "já estava"):
                next(job.fluxo)
            entrada.return_value.tecla.assert_not_called()
            self.assertEqual(BASE.read_bytes(), path.read_bytes())
