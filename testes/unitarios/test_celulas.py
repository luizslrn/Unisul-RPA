"""Testes com planilhas temporárias, sem entrada no desktop."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from zipfile import ZipFile
from openpyxl import Workbook, load_workbook
from unisul.dados.celulas import Tabela
from unisul.motor.contrato import serializar
from unisul.motor.executar import Execucao
from unisul.motor.fluxo import novo, validar, ler
from unisul.motor.tratamento import Interrupcao


def acao(tipo, **args):
    return dict(novo(tipo), **args)


def definir(texto, nome="resultado"):
    return acao("set", nome=nome, texto=texto)


def executar(passos, base=None, dados=None):
    with patch("unisul.motor.executar.Entrada"):
        job = Execucao(passos, dados or [{}], tabela=base)
    list(job.fluxo)
    return job


class Dados(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.csv = Path(tmp.name) / "base.csv"
        self.csv.write_bytes(
            "ID;Nome;Registro\r\n1;Ana;Sim\r\n\r\n2;João;\r\n3;Luz;".encode()
        )
        self.xlsx = self.csv.with_suffix(".xlsx")

    def livro(self):
        w = Workbook()
        a = w.active
        a.append(["ID", "Cliente", "Total", "Registro"])
        a.append([1, "Lúcia", "=1+2", "OK"])
        a.append([])
        a.append([2, "Caio", 5, None])
        a["D4"].number_format = "@"
        w.create_sheet("Outra")["A1"] = "Intacta"
        w.save(self.xlsx)
        w.close()
        return Tabela(self.xlsx)

    def test_escrita_e_releitura_csv(self):
        antes = self.csv.read_bytes()
        base = Tabela(self.csv)
        filtro = dict(coluna="Registro", operador="Está vazio", valor="")
        passos = [
            acao("read_cell", alvo="B2"),
            acao(
                "each",
                filtro=filtro,
                corpo=[
                    acao(
                        "write_cell",
                        alvo="Registro",
                        texto="{{indice}} {{linha_planilha}} {{valor_lido}}",
                    ),
                    acao("read_cell", alvo="C{{linha_planilha}}", nome="atual"),
                    definir("{{atual}} / {{Registro}}"),
                ],
            ),
        ]
        job = executar(validar(serializar(passos)), base)
        self.assertEqual(job.variaveis["resultado"], "2 5 Ana / 2 5 Ana")
        self.assertEqual(
            [r["Registro"] for r in ler(self.csv)], ["Sim", "1 4 Ana", "2 5 Ana"]
        )
        self.assertEqual(base.backup.read_bytes(), antes)
        self.assertEqual(len(list(self.csv.parent.glob("*-antes-*"))), 1)
        self.assertEqual(base.gravacoes, 2)

    def test_csv_formatos(self):
        for codec in ("utf-8", "cp1252", "utf-8-sig", "utf-16", "utf-16-be"):
            for sep in (",", ";", "\t"):
                with self.subTest(codec=codec, sep=sep):
                    bom = b"\xfe\xff" if codec == "utf-16-be" else b""
                    inicio = 'ID|Nome|Registro\r\n1|"Ação"|ok\r\n'.replace("|", sep)
                    self.csv.write_bytes(
                        bom + (inicio + "2|Luz|".replace("|", sep)).encode(codec)
                    )
                    base = Tabela(self.csv)
                    base.escrever(3, 2, "Ação" + sep + "2")
                    self.assertEqual(ler(self.csv)[1]["Registro"], "Ação" + sep + "2")
                    self.assertTrue(
                        self.csv.read_bytes().startswith(bom + inicio.encode(codec))
                    )

    def test_csv_com_quebra_no_campo(self):
        self.csv.write_bytes(b'ID;Nome;Registro\n1;"A\nB";\n2;X;\n')
        base = Tabela(self.csv)
        base.escrever(3, 2, 'Um "teste"; fim')
        self.assertEqual(ler(self.csv)[0]["Nome"], "A\nB")
        self.assertEqual(ler(self.csv)[1]["Registro"], 'Um "teste"; fim')

    def test_simulacao_sem_arquivos(self):
        antes = self.csv.read_bytes()
        base = Tabela(self.csv, simular=True)
        executar([acao("write_cell", modo="celula", alvo="C4", texto="OK")], base)
        self.assertEqual(base.ler(4, 2), "OK")
        self.assertEqual(self.csv.read_bytes(), antes)
        self.assertEqual(list(self.csv.parent.iterdir()), [self.csv])

    def test_conflito_nao_pode_ser_ignorado(self):
        base = Tabela(self.csv)
        self.csv.write_bytes(b"outro arquivo")
        with self.assertRaises(Interrupcao):
            base.escrever(4, 2, "OK")
        self.assertEqual(self.csv.read_bytes(), b"outro arquivo")

    def test_bloqueio_e_pendencia(self):
        base = Tabela(self.csv)
        for nome in ["~$base.csv", ".~lock.base.csv#", "base.csv.trilha-pendente.txt"]:
            flag = self.csv.with_name(nome)
            flag.touch()
            with self.assertRaises(Interrupcao):
                base.escrever(4, 2, "OK")
            flag.unlink()
        self.assertFalse(base.backup)

    def test_falha_na_troca(self):
        base = Tabela(self.csv)
        with (
            patch("unisul.dados.celulas.os.replace", side_effect=PermissionError()),
            self.assertRaises(PermissionError),
        ):
            base.escrever(4, 2, "OK")
        self.assertEqual(base.ler(4, 2), "")
        self.assertEqual(base.original, self.csv.read_bytes())
        self.assertEqual(len(list(self.csv.parent.iterdir())), 2)

    def test_formula_csv_e_cabecalho(self):
        base = Tabela(self.csv)
        for texto in ("=2+3", "  @SOMA(A1)", "+CMD", "-A"):
            with self.assertRaises(ValueError):
                base.escrever(4, 2, texto)
        with self.assertRaises(ValueError):
            base.escrever(1, 2, "status")
        self.assertEqual(base.original, self.csv.read_bytes())

    def test_xlsx_preserva_formulas_aba_e_estilo(self):
        base = self.livro()
        with ZipFile(self.xlsx) as z:
            outras = {n: z.read(n) for n in z.namelist() if n != base.aba}
        base.escrever(4, 3, "=literal")
        self.assertEqual(base.posicoes, [2, 4])
        with ZipFile(self.xlsx) as z:
            self.assertTrue(all(z.read(n) == v for n, v in outras.items()))
        w = load_workbook(self.xlsx)
        self.assertEqual(w.active["D4"].value, "=literal")
        self.assertEqual(w.active["D4"].data_type, "s")
        self.assertEqual(w.active["D4"].number_format, "@")
        self.assertEqual(w.active["C2"].value, "=1+2")
        w.close()
        with self.assertRaisesRegex(ValueError, "fórmula"):
            base.escrever(2, 2, "0")
        base.escrever(2, 3, "")
        self.assertEqual(ler(self.xlsx)[0]["Registro"], "")

    def test_exemplo(self):
        pasta = Path(__file__).resolve().parents[2] / "exemplos"
        base = Tabela(pasta / "pendentes.csv", simular=True)
        job = executar(
            json.loads((pasta / "planilha.json").read_text(encoding="utf-8"))["passos"],
            base,
        )
        self.assertEqual(
            [r["Registro"] for r in base.dados], ["OK", "OK", "", "OK", "", ""]
        )
        self.assertEqual(job.registros, 2)

    def test_modo_teste_exige_simulacao(self):
        with self.assertRaisesRegex(ValueError, "simuladas"):
            Execucao(
                [acao("read_cell", alvo="B2")],
                [],
                lambda ponto: None,
                tabela=Tabela(self.csv),
            )

    def test_limpar_exige_opcao_explicita(self):
        base = Tabela(self.csv)
        escrever = acao("write_cell", modo="celula", alvo="C2", texto="{{vazio}}")
        with self.assertRaisesRegex(ValueError, "vazio"):
            executar([definir("", "vazio"), escrever], base)
        self.assertEqual(base.ler(2, 2), "Sim")
        executar([dict(escrever, limpar=True)], base)
        self.assertEqual(ler(self.csv)[0]["Registro"], "")

    def test_fonte_alterada_durante_execucao(self):
        base = Tabela(self.csv)
        base.escrever(4, 2, "OK")
        self.csv.write_bytes(self.csv.read_bytes() + b"\n4;Extra;")
        with self.assertRaises(Interrupcao):
            base.escrever(5, 2, "OK")
        self.assertEqual(ler(self.csv)[-1]["Nome"], "Extra")

    def test_apos_filtro_nao_regravar(self):
        a = [
            acao(
                "each",
                filtro={"coluna": "Registro", "operador": "Está vazio", "valor": ""},
                corpo=[acao("write_cell", alvo="Registro", texto="OK")],
            )
        ]
        executar(a, Tabela(self.csv))
        segunda = Tabela(self.csv)
        job = executar(a, segunda)
        self.assertEqual(job.registros, 0)
        self.assertIsNone(segunda.backup)

    def test_alvo_invalido(self):
        for ref in ("G4", "C3", "A1", "ZZZ0", "C-1", "A{{x}}"):
            with self.subTest(ref=ref), self.assertRaises(ValueError):
                executar(
                    [acao("write_cell", alvo=ref, modo="celula", texto="X")],
                    Tabela(self.csv),
                )


class Lacos(TestCase):
    def test_condicoes_e_variavel(self):
        for operador, valor, esperado in [
            ("Maior que", "1,5", "23"),
            ("Igual a", "2", "2"),
            ("Está vazio", "", ""),
            ("Não está vazio", "", "123"),
        ]:
            f = {"coluna": "N", "operador": operador, "valor": "{{limite}}"}
            job = executar(
                [
                    definir(valor, "limite"),
                    definir(""),
                    acao("each", filtro=f, corpo=[definir("{{resultado}}{{N}}")]),
                ],
                dados=[{"N": str(i)} for i in (1, 2, 3)],
            )
            self.assertEqual(job.variaveis["resultado"], esperado)

    def test_salto_em_tratamento_e_grupo(self):
        for t, esperado in [("break", "a!"), ("continue", "abc!")]:
            p = acao(
                "try",
                tentar=[
                    definir("{{resultado}}{{item}}"),
                    acao("group", acoes=[novo(t)]),
                ],
                erro=[definir("falha")],
                continuar=True,
            )
            job = executar(
                [
                    definir(""),
                    acao(
                        "each", fonte="lista", texto="a|b|c", corpo=[p, definir("erro")]
                    ),
                    definir("{{resultado}}!"),
                ]
            )
            self.assertEqual(job.variaveis["resultado"], esperado)
            self.assertEqual(job.tratados, 0)

    def test_interromper_apenas_interno(self):
        interno = acao(
            "each",
            fonte="lista",
            nome="sub",
            texto="1|2",
            corpo=[definir("{{resultado}}{{item}}{{sub}}"), novo("break")],
        )
        job = executar(
            [definir(""), acao("each", fonte="lista", texto="X|Y", corpo=[interno])]
        )
        self.assertEqual(job.variaveis["resultado"], "X1Y1")

    def test_validacao(self):
        for p in [
            novo("break"),
            novo("continue"),
            acao("read_cell", modo="coluna", alvo="Nome"),
            acao("each", corpo=[novo("key")], filtro={"campo": "ID"}),
        ]:
            with self.assertRaises(ValueError):
                validar([p])
        with self.assertRaisesRegex(ValueError, "Coluna"):
            executar(
                [
                    acao(
                        "each",
                        corpo=[novo("key")],
                        filtro=dict(coluna="ID", operador="Está vazio", valor=""),
                    )
                ],
                dados=[{"Nome": "X"}],
            )
