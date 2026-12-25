"""Conferência local de NF-e. Não valida assinatura nem situação fiscal."""

from dataclasses import dataclass
from decimal import Decimal
from hashlib import sha256
from pathlib import Path
import re
from xml.etree.ElementTree import ParseError

from defusedxml.ElementTree import fromstring
from defusedxml.common import DefusedXmlException

LIMITE = 10 * 1024 * 1024
NS = "{http://www.portalfiscal.inf.br/nfe}"


@dataclass(frozen=True)
class Documento:
    caminho: Path
    resumo: bytes
    chave: str


def carregar(path):
    if not path.is_file() or path.stat().st_size > LIMITE:
        raise ValueError("Arquivo XML ausente ou maior que 10 MiB.")
    with path.open("rb") as f:
        dados = f.read(LIMITE + 1)
    if len(dados) > LIMITE:
        raise ValueError("XML maior que 10 MiB.")
    return dados


def unico(pai, tag):
    elementos = pai.findall(NS + tag)
    if len(elementos) != 1:
        raise ValueError(f"Esperado um único campo {tag} na NF-e.")
    return elementos[0]


def conferir(row, caminho):
    dados = carregar(caminho)
    try:
        raiz = fromstring(dados, forbid_dtd=True)
    except (ParseError, DefusedXmlException, LookupError, ValueError) as exc:
        raise ValueError("XML inválido ou com declaração proibida.") from exc
    if raiz.tag == NS + "nfeProc":
        raiz = unico(raiz, "NFe")
    if raiz.tag != NS + "NFe":
        raise ValueError("Use um XML de NF-e com raiz NFe ou nfeProc.")
    inf = unico(raiz, "infNFe")
    numero = (unico(unico(inf, "ide"), "nNF").text or "").strip()
    coluna = row["NumNota"].strip()
    if (
        not re.fullmatch(r"[0-9]{1,9}", numero)
        or not re.fullmatch(r"[0-9]{1,9}", coluna)
        or int(numero) != int(coluna)
    ):
        raise ValueError(f"Número divergente • planilha {coluna}, XML {numero[:12]}.")
    total = (unico(unico(unico(inf, "total"), "ICMSTot"), "vNF").text or "").strip()
    if not re.fullmatch(r"[0-9]{1,13}(?:\.[0-9]{1,2})?", total):
        raise ValueError("Total vNF inválido no XML.")
    if Decimal(total) != Decimal(row["Total"].replace(",", ".")):
        raise ValueError(
            f"Total divergente • planilha R$ {row['Total']}, XML R$ {total.replace('.', ',')}."
        )
    return Documento(caminho, sha256(dados).digest(), inf.get("Id", "").strip())


def localizar(base, nome):
    if not nome.strip() or Path(nome.strip()).suffix.lower() != ".xml":
        raise ValueError("Preencha o caminho de um arquivo .xml.")
    if any(s.strip().startswith(("//", "\\\\")) for s in (str(base), nome)):
        raise ValueError("Use um caminho local para o XML.")
    return (base / nome.strip()).resolve()


def verificar_lote(lote, op):
    coluna = op["coluna"].strip()
    if coluna not in lote.dados[0]:
        raise ValueError(f"Coluna de XML ausente • {coluna}.")
    if "CaminhoXMLValidado" in lote.dados[0]:
        raise ValueError("CaminhoXMLValidado é reservado. Renomeie essa coluna.")
    pasta = lote.path.parent / op["pasta"].strip()
    docs = {}
    vistos = {}
    erros = []
    for row in lote.pendentes:
        id_ = row["ID"]
        try:
            doc = conferir(row, localizar(pasta, row[coluna]))
            for chave in (doc.resumo, doc.chave):
                if chave and chave in vistos:
                    raise ValueError(
                        f"XML repetido • já associado ao ID {vistos[chave]}."
                    )
            docs[id_] = doc
            vistos[doc.resumo] = id_
            if doc.chave:
                vistos[doc.chave] = id_
        except (OSError, ValueError, RuntimeError) as exc:
            erros.append(f"ID {id_} • {exc}")
    if erros:
        raise ValueError(
            f"Confira os XMLs • {len(erros)} problema(s) no lote.\n"
            + "\n".join(erros[:6])
            + ("\n…" if len(erros) > 6 else "")
        )
    return docs


def verificar_atual(doc):
    if sha256(carregar(doc.caminho)).digest() != doc.resumo:
        raise ValueError(
            f"O XML {doc.caminho.name} mudou desde a conferência. Revise o lote."
        )
