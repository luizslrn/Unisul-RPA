"""Fila de NF-e na primeira aba de um XLSX local. Nunca recalcula a pasta."""

import json
import os
from hashlib import sha256
from uuid import uuid4
from PySide6.QtCore import QLockFile
import re
import tempfile
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

from defusedxml.minidom import parseString
from openpyxl.utils import column_index_from_string, get_column_letter

from unisul.motor.fluxo import linhas
from unisul.dados.planilha import conferir_nome, primeira_aba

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
    with primeira_aba(BytesIO(conteudo)) as aba:
        caminho, valores = aba._worksheet_path, list(aba.values)
    return caminho, *selecionar(valores)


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
        if any(
            len(v) > 512 or len(v.splitlines()) != 1 or "\n" in v or "\r" in v
            for v in (row["ID"], row["NumNota"])
        ):
            raise ValueError(
                f"Confira o ID e o número da nota na linha {i}. Use uma única linha."
            )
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
                raise ValueError(f"{ref} contém fórmula. Escolha uma célula editável.")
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
            valor = texto.appendChild(elemento("t"))
            valor.setAttribute("xml:space", "preserve")
            valor.appendChild(doc.createTextNode(marca))
            alvo.insertBefore(texto, alvo.firstChild)
        if faltam:
            raise ValueError("A linha não foi encontrada no XLSX.")
        if marca is not None:
            return doc.toxml(encoding="utf-8")


def identidade(row):
    conteudo = {k: v for k, v in row.items() if k != "Registro"}
    return sha256(json.dumps(conteudo, sort_keys=True).encode()).hexdigest()


class Lote:
    def __init__(self, caminho, *, revisao=False):
        if not caminho or Path(caminho).suffix.lower() != ".xlsx":
            raise ValueError("Importe a planilha de notas em formato XLSX.")
        conferir_nome(caminho)
        self.path = Path(caminho).resolve(strict=True)
        self.aviso = self.path.with_name(self.path.name + ".trilha-pendente.txt")
        self.revisao = revisao
        self.trava = QLockFile(str(self.aviso) + ".lock")
        self.trava.setStaleLockTime(0)
        self.sinal = None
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
        if self.sinal is not None:
            if not self.aviso.is_file() or self.aviso.read_bytes() != self.sinal:
                raise ValueError("O aviso mudou. Confira a situação da nota novamente.")
        elif self.aviso.exists() and not self.revisao:
            raise ValueError(
                f"Há uma execução pendente. Confira o ERP e abra Para cada NF-e → Revisar interrupção. Consulte {self.aviso.name}."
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

    def bloquear(self):
        if not self.trava.tryLock(0):
            raise ValueError("Outra execução ou revisão está ativa nesta planilha.")

    def liberar(self):
        if self.trava.isLocked():
            self.trava.unlock()

    def iniciar(self, row):
        if (
            self.revisao
            or self.atual is not None
            or not self.pendentes
            or self.pendentes[0] is not row
        ):
            raise ValueError("Nota fora de ordem ou pendente de conferência.")
        self.bloquear()
        try:
            self.conferir()
            self.copiar()
            metadata = {
                "id": row["ID"],
                "nota": row["NumNota"],
                "execucao": uuid4().hex,
                "linha": identidade(
                    next(r for r in self.dados if r["ID"] == row["ID"])
                ),
            }
            aviso = (
                f"ID {row['ID'].strip()}\nNota {row['NumNota'].strip()}\n"
                "Confira o ERP e abra Para cada NF-e → Revisar interrupção no Studio.\n"
                + json.dumps(metadata)
                + "\n"
            )
            with self.aviso.open("xb") as f:
                self.sinal = aviso.encode()
                f.write(self.sinal)
                f.flush()
                os.fsync(f.fileno())
            self.atual = row
            self.conferir()
        except BaseException:
            self.liberar()
            raise

    def copiar(self):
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
        if not self.trava.isLocked() or self.atual is not row or marca not in MARCAS:
            raise ValueError("Confirmação inválida ou ID fora de sequência.")
        self.gravar(row, marca)
        self.pendentes.pop(0)
        self.aviso.unlink()
        self.sinal = None
        self.atual = None
        self.liberar()

    def gravar(self, row, marca):
        if (
            not self.trava.isLocked()
            or self.sinal is None
            or marca not in MARCAS
            or row["Registro"] != ""
            or not any(r["ID"] == row["ID"] for r in self.pendentes)
        ):
            raise ValueError("Nota sem autorização de gravação.")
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
        finally:
            temp.unlink(missing_ok=True)


class Revisao:
    """Reabre o aviso sem executar ações. Toda decisão exige nova conferência."""

    def __init__(self, caminho):
        lote = self.lote = Lote(caminho, revisao=True)
        lote.bloquear()
        try:
            if not lote.aviso.exists():
                raise ValueError("Nenhuma interrupção pendente nesta planilha.")
            if (
                lote.aviso.is_symlink()
                or not lote.aviso.is_file()
                or lote.aviso.stat().st_size > 65536
            ):
                raise ValueError("Aviso inválido. Confira o arquivo manualmente.")
            lote.sinal = lote.aviso.read_bytes()
            self.identificador = lote.aviso.stat().st_mtime_ns
            linhas = lote.sinal.decode("utf-8").splitlines()
            if (
                len(linhas) == 3
                and linhas[2].startswith("Confira no ERP se houve lançamento.")
                and linhas[0].startswith("ID ")
                and linhas[1].startswith("Nota ")
            ):
                self.legado = True
                chave, numero = linhas[0][3:].strip(), linhas[1][5:].strip()
            elif len(linhas) == 4:
                self.legado = False
                meta = json.loads(linhas[3])
                if (
                    not isinstance(meta, dict)
                    or set(meta) != {"id", "nota", "linha", "execucao"}
                    or not all(isinstance(x, str) and x for x in meta.values())
                    or linhas[:2]
                    != ["ID " + meta["id"].strip(), "Nota " + meta["nota"].strip()]
                ):
                    raise ValueError("Dados do aviso inválidos.")
                chave, numero = meta["id"].strip(), meta["nota"].strip()
            else:
                raise ValueError(
                    "Aviso incompleto. Confira a planilha e o ERP manualmente."
                )
            self.row = next((r for r in lote.dados if r["ID"].strip() == chave), None)
            if (
                not chave
                or not numero
                or not self.row
                or self.row["NumNota"].strip() != numero
            ):
                raise ValueError(
                    "O ID e o número da nota não correspondem ao aviso. Confira a planilha original."
                )
            if not self.legado and meta["linha"] != identidade(self.row):
                raise ValueError(
                    "Os dados da nota mudaram desde a interrupção. Confira a planilha original."
                )
            lote.conferir()
        finally:
            lote.liberar()

    def resolver(self, decisao):
        lote = self.lote
        lote.bloquear()
        try:
            lote.conferir()
            if lote.aviso.stat().st_mtime_ns != self.identificador:
                raise ValueError("O aviso mudou. Reabra a revisão.")
            if self.row["Registro"] != "":
                if decisao != "preservar":
                    raise ValueError(
                        "O Registro já está preenchido. Preserve o valor existente."
                    )
            elif decisao in MARCAS:
                lote.copiar()
                lote.gravar(self.row, decisao)
            elif decisao != "pendente":
                raise ValueError("Escolha uma decisão após consultar o ERP.")
            lote.conferir()
            agora = datetime.now()
            arquivo = lote.path.with_name(
                f"{lote.path.name}.revisao-{agora:%Y%m%d-%H%M%S}-{uuid4().hex[:8]}.txt"
            )
            with arquivo.open("xb") as f:
                f.write(lote.sinal)
                f.write(
                    f"\nRevisão manual em {agora.isoformat(timespec='seconds')}\nDecisão • {decisao}\nRegistro • {self.row['Registro'] or '(vazio)'}\n".encode()
                )
                f.flush()
                os.fsync(f.fileno())
            lote.conferir()
            lote.aviso.unlink()
            return arquivo
        finally:
            lote.liberar()
