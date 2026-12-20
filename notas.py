"""Fila de NF-e na primeira aba de um XLSX local. Nunca recalcula a pasta."""

import os
import re
import tempfile
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

from defusedxml.minidom import parseString
from openpyxl import load_workbook
from openpyxl.utils import column_index_from_string, get_column_letter

from fluxo import linhas

CAMPOS = ("ID", "NumNota", "DataValidade", "Total", "Registro")
MARCAS = ("OK", "LANÇADO")


def data_br(valor):
    if isinstance(valor, date):
        return valor.strftime("%d/%m/%Y")
    return datetime.strptime(str(valor).strip(), "%d/%m/%Y").strftime("%d/%m/%Y")


def reais(valor):
    if isinstance(valor, str):
        valor = valor.strip().removeprefix("R$").strip()
        if not re.fullmatch(
            r"(?:\d{1,3}(?:\.\d{3})+|\d+)(?:,\d{1,2})?|\d+\.\d{1,2}", valor
        ):
            raise ValueError("Total inválido")
        if "," in valor or re.fullmatch(r"\d{1,3}(?:\.\d{3})+", valor):
            valor = valor.replace(".", "").replace(",", ".")
    n = Decimal(str(valor))
    if not n.is_finite():
        raise ValueError("Total inválido")
    return str(n.quantize(Decimal(".01"), rounding=ROUND_HALF_UP)).replace(".", ",")


def ler_lote(conteudo):
    wb = load_workbook(
        BytesIO(conteudo), read_only=True, data_only=True, keep_links=False
    )
    try:
        aba = wb.worksheets[0]
        valores = list(aba.values)
        return aba._worksheet_path, *selecionar(valores)
    finally:
        wb.close()


def selecionar(valores):
    dados = linhas(iter(valores))
    faltam = set(CAMPOS) - dados[0].keys()
    if faltam:
        raise ValueError("Colunas ausentes • " + ", ".join(sorted(faltam)))
    colunas = list(dados[0])
    ids = {}
    pendentes = []
    fisicas = [
        (i, v)
        for i, v in enumerate(valores[1:], 2)
        if any(x is not None and x != "" for x in v)
    ]
    for row, (i, v) in zip(dados, fisicas, strict=True):
        chave = row["ID"].strip()
        if chave:
            if chave in ids:
                raise ValueError(
                    f"ID duplicado • {chave}. Revise as linhas {ids[chave]} e {i}."
                )
            ids[chave] = i
        if row["Registro"] != "" or not row["NumNota"].strip():
            continue
        if not chave:
            raise ValueError(f"Nota sem ID na linha {i}.")
        if row["NumNota"].startswith("#"):
            raise ValueError(f"ID {chave} • NumNota inválido.")
        row = row.copy()
        try:
            row["DataValidade"] = data_br(v[colunas.index("DataValidade")])
            row["Total"] = reais(v[colunas.index("Total")])
        except (ValueError, InvalidOperation) as exc:
            raise ValueError(
                f"ID {chave} • Confira DataValidade e Total. Recalcule e salve a planilha antes de executar."
            ) from exc
        pendentes.append(row)
    return dados, ids, pendentes


def filhos(no, nome):
    return [
        n
        for n in no.childNodes
        if n.localName == nome and n.namespaceURI == no.namespaceURI
    ]


def editar_aba(xml, letra, linhas_alvo, marca=None):
    # Preserva os prefixos do Excel, inclusive os citados em mc:Ignorable.
    with parseString(xml, forbid_dtd=True) as doc:
        raiz = doc.documentElement
        if filhos(raiz, "sheetProtection") or filhos(raiz, "mergeCells"):
            raise ValueError("Use uma aba sem proteção e sem células mescladas.")

        def elemento(nome):
            return doc.createElementNS(
                raiz.namespaceURI, (raiz.prefix + ":" if raiz.prefix else "") + nome
            )

        faltam = set(linhas_alvo)
        for linha in filhos(filhos(raiz, "sheetData")[0], "row"):
            i = int(linha.getAttribute("r"))
            if i not in faltam:
                continue
            faltam.remove(i)
            ref = f"{letra}{i}"
            celulas = filhos(linha, "c")
            alvo = next((c for c in celulas if c.getAttribute("r") == ref), None)
            if alvo is not None and filhos(alvo, "f"):
                raise ValueError(
                    f"{ref} contém fórmula. A coluna Registro precisa ser editável."
                )
            if marca is None:
                continue
            if alvo is None:
                alvo = elemento("c")
                alvo.setAttribute("r", ref)
                seguinte = next(
                    (
                        c
                        for c in celulas
                        if column_index_from_string(
                            c.getAttribute("r").rstrip("0123456789")
                        )
                        > column_index_from_string(letra)
                    ),
                    None,
                )
                linha.insertBefore(
                    alvo, seguinte or next(iter(filhos(linha, "extLst")), None)
                )
            for nome in ("v", "is"):
                for antigo in filhos(alvo, nome):
                    alvo.removeChild(antigo)
            alvo.setAttribute("t", "inlineStr")
            texto = elemento("is")
            texto.appendChild(elemento("t")).appendChild(doc.createTextNode(marca))
            alvo.insertBefore(texto, alvo.firstChild)
        if faltam:
            raise ValueError("A linha da nota não foi encontrada no XLSX.")
        if marca is not None:
            return doc.toxml(encoding="utf-8")


class Lote:
    def __init__(self, caminho):
        if not caminho or Path(caminho).suffix.lower() != ".xlsx":
            raise ValueError("Importe a planilha de notas em formato XLSX.")
        self.path = Path(caminho).resolve(strict=True)
        self.aviso = self.path.with_name(self.path.name + ".trilha-pendente.txt")
        self.backup = None
        self.atual = None
        self.conteudo = self.path.read_bytes()
        self.aba, self.dados, self.ids, self.pendentes = ler_lote(self.conteudo)
        self.coluna = get_column_letter(list(self.dados[0]).index("Registro") + 1)
        self.conferir()
        with ZipFile(BytesIO(self.conteudo)) as z:
            if any(n.lower().startswith("_xmlsignatures/") for n in z.namelist()):
                raise ValueError("Não altere uma pasta assinada digitalmente.")
            editar_aba(
                z.read(self.aba),
                self.coluna,
                {self.ids[r["ID"].strip()] for r in self.pendentes},
            )

    def conferir(self):
        if self.aviso.exists() and self.atual is None:
            raise ValueError(
                f"Há uma execução pendente. Confira o ERP e a planilha antes de retomar. Consulte {self.aviso.name}."
            )
        if any(
            self.path.with_name(n).exists()
            for n in ("~$" + self.path.name, ".~lock." + self.path.name + "#")
        ):
            raise ValueError("Feche a planilha antes de executar.")
        if self.path.read_bytes() != self.conteudo:
            raise ValueError(
                "A planilha mudou durante o lote. Confira o ID no ERP antes de retomar."
            )

    def iniciar(self, row):
        if self.atual is not None or not self.pendentes or self.pendentes[0] is not row:
            raise ValueError("Nota fora de ordem ou pendente de conferência.")
        self.conferir()
        if not self.backup:
            with tempfile.NamedTemporaryFile(
                dir=self.path.parent,
                prefix=self.path.stem + "-antes-",
                suffix=".xlsx",
                delete=False,
            ) as copia:
                copia.write(self.conteudo)
                copia.flush()
                os.fsync(copia.fileno())
                self.backup = Path(copia.name)
        with self.aviso.open("x", encoding="utf-8") as f:
            f.write(
                f"ID {row['ID']} \nNota {row['NumNota']}\nConfira no ERP se houve lançamento. Se sim, marque a linha na planilha. Se não, deixe Registro vazio. Feche o Excel e renomeie este aviso só depois da conferência.\n"
            )
            f.flush()
            os.fsync(f.fileno())
        self.atual = row
        self.conferir()

    def simular(self, marca):
        if marca not in MARCAS or not self.pendentes:
            raise ValueError("Não há notas a simular ou a marca é inválida.")
        self.conferir()
        with tempfile.NamedTemporaryFile(
            dir=self.path.parent, prefix="SIMULACAO-", suffix=".xlsx", delete=False
        ) as f:
            destino = Path(f.name)
        try:
            self.preparar(destino, self.pendentes, marca)
            return destino
        except BaseException:
            destino.unlink(missing_ok=True)
            raise

    def preparar(self, temp, registros, marca):
        chaves = {r["ID"].strip() for r in registros}
        indices = {self.ids[chave] for chave in chaves}
        with ZipFile(BytesIO(self.conteudo)) as original, ZipFile(temp, "w") as novo:
            novo.comment = original.comment
            for entrada in original.infolist():
                dados = original.read(entrada)
                if entrada.filename == self.aba:
                    dados = editar_aba(dados, self.coluna, indices, marca)
                novo.writestr(entrada, dados)
        with temp.open("rb+") as f:
            os.fsync(f.fileno())
            atualizado = f.read()
        _, verificacao, ids, _ = ler_lote(atualizado)
        esperado = [
            dict(r, Registro=marca) if r["ID"].strip() in chaves else r
            for r in self.dados
        ]
        if ids != self.ids or verificacao != esperado:
            raise ValueError(
                "Falha ao conferir o Registro. O arquivo original foi mantido."
            )
        return atualizado, verificacao

    def concluir(self, row, marca):
        if self.atual is not row or marca not in MARCAS:
            raise ValueError("Confirmação inválida ou ID fora de sequência.")
        self.conferir()
        with tempfile.NamedTemporaryFile(
            dir=self.path.parent, suffix=".xlsx", delete=False
        ) as f:
            temp = Path(f.name)
        try:
            atualizado, verificacao = self.preparar(temp, [row], marca)
            self.conferir()
            os.replace(temp, self.path)
            self.conteudo = atualizado
            self.dados = verificacao
            row["Registro"] = marca
            self.pendentes.pop(0)
            self.aviso.unlink()
            self.atual = None
        finally:
            temp.unlink(missing_ok=True)
