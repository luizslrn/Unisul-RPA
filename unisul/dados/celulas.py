"""Endereçamento de registros, simulação e atualização local de uma célula por vez."""

import csv
import os
import re
from codecs import BOM_UTF8, BOM_UTF16_BE, BOM_UTF16_LE
from io import BytesIO, StringIO
from pathlib import Path
from tempfile import NamedTemporaryFile
from zipfile import ZipFile

from openpyxl.utils import column_index_from_string, get_column_letter

from unisul.motor.fluxo import linhas, separador
from unisul.motor.logica import CELULAS, iterar, substituir_vars
from unisul.dados.notas import editar_aba
from unisul.dados.planilha import conferir_nome, primeira_aba
from unisul.motor.tratamento import Interrupcao


def conferir_colunas(passos, dados):
    for n, p in enumerate(iterar(passos), 1):
        coluna = p.get("filtro", {}).get("coluna")
        if p["tipo"] in CELULAS and p["modo"] == "coluna":
            coluna = p["alvo"]
        if coluna is not None and (not dados or coluna.strip() not in dados[0]):
            raise ValueError(f"Passo {n:02} • Coluna não encontrada • {coluna}")


def decodificar(raw):
    for bom, codec in (
        (BOM_UTF8, "utf-8"),
        (BOM_UTF16_BE, "utf-16-be"),
        (BOM_UTF16_LE, "utf-16-le"),
    ):
        if raw.startswith(bom):
            return bom, codec, raw[len(bom) :].decode(codec)
    try:
        return b"", "utf-8", raw.decode("utf-8")
    except UnicodeDecodeError:
        return b"", "cp1252", raw.decode("cp1252")


def ler_tabela(raw, xlsx):
    posicoes = []
    if xlsx:
        with primeira_aba(BytesIO(raw)) as aba:
            return linhas(aba.values, posicoes), posicoes, aba._worksheet_path
    _, _, texto = decodificar(raw)
    f = StringIO(texto, newline="")
    return (
        linhas(csv.reader(f, delimiter=separador(f), strict=True), posicoes),
        posicoes,
        None,
    )


def editar_csv(raw, numero, indice, valor):
    if valor.lstrip().startswith(("=", "+", "-", "@")) and not re.fullmatch(
        r"[+-]\d+(?:[.,]\d+)?", valor
    ):
        raise ValueError(
            "Texto semelhante a fórmula. Use um valor literal seguro no CSV."
        )
    bom, codec, texto = decodificar(raw)
    f = StringIO(texto, newline="")
    sep = separador(f)
    leitor = csv.reader(f, delimiter=sep, strict=True)
    for _ in range(numero - 1):
        next(leitor)
    inicio = f.tell()
    registro = next(leitor)
    fim = f.tell()
    final = re.search(r"(\r\n|\r|\n)\Z", texto[inicio:fim])
    registro[indice] = valor
    saida = StringIO(newline="")
    csv.writer(saida, delimiter=sep, lineterminator="\r\n").writerow(registro)
    trecho = saida.getvalue()[:-2] + (final[0] if final else "")
    return bom + (texto[:inicio] + trecho + texto[fim:]).encode(codec)


def editar_xlsx(raw, aba, numero, indice, valor):
    destino = BytesIO()
    with ZipFile(BytesIO(raw)) as original, ZipFile(destino, "w") as novo:
        novo.comment = original.comment
        for item in original.infolist():
            dados = original.read(item)
            if item.filename == aba:
                dados = editar_aba(
                    dados, get_column_letter(indice + 1), {numero}, valor
                )
            novo.writestr(item, dados)
    return destino.getvalue()


class Tabela:
    def __init__(self, caminho, *, simular=False):
        if not caminho or Path(caminho).suffix.lower() not in (".xlsx", ".csv"):
            raise ValueError("Importe um CSV ou XLSX para usar as ações de planilha.")
        conferir_nome(caminho)
        self.path = Path(caminho).resolve(strict=True)
        self.simular = simular
        self.xlsx = self.path.suffix.lower() == ".xlsx"
        self.original = self.conteudo = self.path.read_bytes()
        self.dados, self.posicoes, self.aba = ler_tabela(self.conteudo, self.xlsx)
        self.colunas = list(self.dados[0])
        self.registros = dict(zip(self.posicoes, self.dados, strict=True))
        self.numeros = {id(row): n for n, row in self.registros.items()}
        self.backup = None
        self.gravacoes = 0

    def conferir(self):
        if self.simular:
            return
        nome = self.path.name
        for arquivo in (
            "~$" + nome,
            ".~lock." + nome + "#",
            nome + ".trilha-pendente.txt",
        ):
            if self.path.with_name(arquivo).exists():
                raise Interrupcao(
                    "Planilha aberta ou lote de NF-e pendente. Confira o arquivo antes de continuar."
                )
        if self.path.read_bytes() != self.conteudo:
            raise Interrupcao(
                "A planilha mudou fora do robô. Reimporte o arquivo antes de executar."
            )

    def preparar(self, passos):
        conferir_colunas(passos, self.dados)
        if "linha_planilha" in self.colunas or any(
            p.get("nome") == "linha_planilha" for p in iterar(passos)
        ):
            raise ValueError(
                "O nome linha_planilha é reservado nos fluxos com ações de célula."
            )
        if any(p["tipo"] == "write_cell" for p in iterar(passos)):
            self.conferir()
            if self.xlsx:
                with ZipFile(BytesIO(self.conteudo)) as pacote:
                    if any(
                        n.lower().startswith("_xmlsignatures/")
                        for n in pacote.namelist()
                    ):
                        raise ValueError("Não altere uma pasta assinada digitalmente.")
                    editar_aba(pacote.read(self.aba), "A", set())
        for p in iterar(passos):
            if p["tipo"] in CELULAS and p["modo"] == "celula" and "{{" not in p["alvo"]:
                self.endereco(p, {}, {})

    def endereco(self, p, row, contexto):
        if p["modo"] == "coluna":
            coluna = p["alvo"].strip()
            if id(row) not in self.numeros or coluna not in self.colunas:
                raise ValueError("Linha atual ou coluna indisponível.")
            return self.numeros[id(row)], self.colunas.index(coluna)
        ref = substituir_vars(p["alvo"], contexto).strip().upper()
        m = re.fullmatch(r"([A-Z]{1,3})([1-9][0-9]{0,6})", ref)
        if not m:
            raise ValueError("Endereço inválido. Use uma célula como G2.")
        i, n = column_index_from_string(m[1]) - 1, int(m[2])
        if n == 1 and p["tipo"] == "write_cell":
            raise ValueError("O cabeçalho é somente leitura.")
        if i >= len(self.colunas) or (n != 1 and n not in self.registros):
            raise ValueError(f"{ref} está fora dos registros importados.")
        return n, i

    def ler(self, n, i):
        nome = self.colunas[i]
        return nome if n == 1 else self.registros[n][nome]

    def escrever(self, n, i, valor):
        if n == 1 or n not in self.registros or not 0 <= i < len(self.colunas):
            raise ValueError("Escolha uma célula de dados existente.")
        if len(valor) > 32767 or re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", valor):
            raise ValueError("Texto inválido ou maior que 32767 caracteres.")
        self.conferir()
        if self.ler(n, i) == valor:
            return False
        if self.xlsx:
            novo = editar_xlsx(self.conteudo, self.aba, n, i, valor)
        else:
            novo = editar_csv(self.conteudo, n, i, valor)
        lidos, posicoes, _ = ler_tabela(novo, self.xlsx)
        esperado = [
            {**row, self.colunas[i]: valor} if row is self.registros[n] else row
            for row in self.dados
        ]
        if (
            posicoes != self.posicoes
            or lidos != esperado
            or list(lidos[0]) != self.colunas
        ):
            raise ValueError(
                "A mudança afetaria outros dados ou apagaria a linha inteira. Arquivo preservado."
            )
        if not self.simular:
            self.gravar(novo)
        self.conteudo = novo
        self.registros[n][self.colunas[i]] = valor
        self.gravacoes += 1
        return True

    def gravar(self, novo):
        if not self.backup:
            with NamedTemporaryFile(
                dir=self.path.parent,
                prefix=self.path.stem + "-antes-",
                suffix=self.path.suffix,
                delete=False,
            ) as f:
                f.write(self.original)
                f.flush()
                os.fsync(f.fileno())
                self.backup = Path(f.name)
        with NamedTemporaryFile(
            dir=self.path.parent, suffix=self.path.suffix, delete=False
        ) as f:
            temp = Path(f.name)
        try:
            with temp.open("wb") as f:
                f.write(novo)
                f.flush()
                os.fsync(f.fileno())
            self.conferir()
            os.replace(temp, self.path)
        finally:
            temp.unlink(missing_ok=True)
