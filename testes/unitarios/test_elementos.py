import json
from copy import deepcopy
from unittest import TestCase
from unittest.mock import Mock

from unisul.motor.fluxo import novo, validar
from unisul.motor.contrato import serializar
from unisul.studio.edicao import aplicar_preferencias, preferencias
from unisul.studio.elementos import organizar, ajustar_copias, vinculos, pode_excluir


class Elementos(TestCase):
    def setUp(self):
        self.campo = dict(novo("element"), nome="valor", texto="Valor")
        self.outro = dict(novo("element"), nome="origem", texto="Origem")
        self.destino = dict(novo("drag"), ref="origem", destino_ref="valor")
        self.preencher = dict(
            novo("fill"),
            ref="valor",
            texto="valor",
            depois="Aparecer",
            verificar_ref="valor",
        )
        self.esperar = dict(novo("wait_element"), target={"ref": "valor"})
        self.grupo = dict(
            novo("group"),
            acoes=[self.campo, self.destino, self.preencher, self.esperar],
        )
        self.passos = [self.outro, self.grupo]

    def test_renomeia_todos_os_vinculos_sem_mudar_texto(self):
        p = organizar(self.passos, self.campo, "novo_valor", "ERP", "Cadastro")
        self.assertEqual(p["nome"], "novo_valor")
        self.assertEqual(
            [u.nome for u in vinculos(self.passos)], ["origem"] + ["novo_valor"] * 4
        )
        self.assertEqual(self.preencher["texto"], "valor")
        validar(self.passos)

    def test_grupos_sao_metadados(self):
        antes = serializar(self.passos)
        organizar(self.passos, self.campo, "valor", "ERP", "Compras")
        dados = json.loads(
            json.dumps(
                dict(passos=serializar(self.passos), editor=preferencias(self.passos))
            )
        )
        self.assertEqual(dados["passos"], antes)
        fluxo = validar(dados["passos"])
        aplicar_preferencias(fluxo, dados["editor"])
        p = fluxo[1]["acoes"][0]
        self.assertEqual((p.aplicacao, p.tela), ("ERP", "Compras"))

    def test_duplicar_grupo_resolve_links_internos(self):
        itens = deepcopy([self.grupo])
        ajustar_copias(self.passos, itens)
        self.assertEqual(
            [u.nome for u in vinculos(itens)], ["origem"] + ["valor_2"] * 4
        )
        self.assertEqual(self.destino["destino_ref"], "valor")
        validar(self.passos + itens)

    def test_renomear_recusa_colisao_sem_mudar(self):
        antes = deepcopy(self.passos)
        for ruim in ("", "origem", "nome errado", "{{variavel}}", "indice", "a" * 65):
            with self.assertRaises(ValueError):
                organizar(self.passos, self.campo, ruim, "", "")
            self.assertEqual(self.passos, antes)

    def test_bloqueia_exclusao_individual_e_de_grupo(self):
        e = Mock(passos=self.passos)
        self.assertFalse(pode_excluir(e, [self.campo]))
        self.assertTrue(pode_excluir(e, [self.grupo]))
        e.passos.append(dict(novo("smart"), ref="valor"))
        self.assertFalse(pode_excluir(e, [self.grupo]))
        self.assertTrue(pode_excluir(e, [self.grupo, e.passos[-1]]))

    def test_referencia_dinamica_nao_e_reescrita(self):
        self.preencher["ref"] = "{{valor}}"
        organizar(self.passos, self.campo, "novo", "ERP", "Tela")
        self.assertEqual(self.preencher["ref"], "{{valor}}")
        e = Mock(passos=[self.outro, self.preencher])
        e.confirmar.return_value = False
        self.assertFalse(pode_excluir(e, [self.outro]))
        e.confirmar.assert_called_once()
