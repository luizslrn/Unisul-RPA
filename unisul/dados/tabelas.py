"""Operações imutáveis sobre tabelas e intervalos XLSX."""
from datetime import date
from decimal import Decimal
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from openpyxl import Workbook, load_workbook
from openpyxl.utils import range_boundaries

from unisul.dados.operacoes import resolver
from unisul.motor.expressoes import numero

PLANILHAS = {"read_range", "write_range", "new_book"}
TABELAS = {"filter_rows", "sort_rows", "add_row", "remove_row", "unique_rows",
           "find_row", "merge_rows", "row_count"}
MAX_CELULAS = 200000


def conferir(linhas):
    if not isinstance(linhas, list):
        raise ValueError("Informe o nome de uma variável do tipo Tabela.")
    if not linhas:
        return []
    if not isinstance(linhas[0], dict):
        raise ValueError("A tabela precisa de linhas com colunas nomeadas.")
    colunas = list(linhas[0])
    if not colunas or not all(isinstance(k, str) and k.strip() for k in colunas):
        raise ValueError("Use títulos não vazios.")
    if len(linhas) * len(colunas) > MAX_CELULAS:
        raise ValueError("A tabela ultrapassa 200 mil células.")
    for linha in linhas:
        if not isinstance(linha, dict) or linha.keys() != linhas[0].keys():
            raise ValueError("As colunas das linhas devem corresponder.")
    return colunas


def transformar(t, dados, p, outra=None):
    from unisul.motor.logica import comparar
    colunas = conferir(dados)
    chave = p.get("coluna", "").strip()
    if chave and dados and chave not in colunas:
        raise ValueError("Coluna não encontrada • " + chave)
    if t == "row_count":
        return len(dados)
    if t in ("filter_rows", "find_row"):
        def aceita(linha):
            valor = linha[chave]
            return comparar("" if valor is None else str(valor), p["comparacao"], p["criterio"])
        if t == "find_row":
            return next((dict(x) for x in dados if aceita(x)), {})
        return [dict(x) for x in dados if aceita(x)]
    if t == "sort_rows":
        def campo(x):
            valor = x[chave]
            return numero(valor) if p["numerico"] else str(valor).casefold()
        return sorted(dados, key=campo, reverse=p["decrescente"])
    if t == "add_row":
        linha = json.loads(p["linha_json"]) if isinstance(p["linha_json"], str) else p["linha_json"]
        resultado = [*dados, linha]
    elif t == "remove_row":
        n = int(p["posicao"])
        if not 1 <= n <= len(dados):
            raise ValueError("A posição começa em 1 e deve existir na tabela.")
        resultado = dados[:n-1] + dados[n:]
    elif t == "unique_rows":
        vistos = set()
        resultado = []
        for linha in dados:
            k = linha[chave] if chave else tuple(linha[c] for c in colunas)
            if k not in vistos:
                vistos.add(k)
                resultado.append(linha)
    elif t == "merge_rows":
        outras = conferir(outra)
        if not chave:
            resultado = dados + outra
        else:
            if chave not in outras:
                raise ValueError("Chave ausente na segunda tabela.")
            extras = [k for k in outras if k != chave]
            if set(extras).intersection(colunas):
                raise ValueError("Renomeie as colunas repetidas antes de cruzar tabelas.")
            indice = {x[chave]: x for x in outra}
            if len(indice) != len(outra) or None in indice or "" in indice:
                raise ValueError("A chave da segunda tabela deve ser única e preenchida.")
            if len(dados) * (len(colunas) + len(extras)) > MAX_CELULAS:
                raise ValueError("O cruzamento ultrapassa 200 mil células.")
            resultado = [{**x, **{k: indice.get(x[chave], {}).get(k, "") for k in extras}}
                         for x in dados]
    else:
        raise ValueError("Operação de tabela desconhecida.")
    conferir(resultado)
    return resultado


def retangulo(endereco):
    x, y, fim_x, fim_y = range_boundaries(endereco.strip())
    if (None in (x, y, fim_x, fim_y) or not 1 <= x <= fim_x <= 16384
            or not 1 <= y <= fim_y <= 1048576
            or (fim_x-x+1)*(fim_y-y+1) > MAX_CELULAS):
        raise ValueError("Use um intervalo de até 200 mil células, por exemplo A1:D21.")
    return x, y, fim_x, fim_y


def planilha(pasta, p, dados=None):
    t = p["tipo"]
    destino = resolver(pasta, p["caminho"])
    if destino.suffix.lower() != ".xlsx":
        raise ValueError("Use um arquivo .xlsx.")
    if t == "read_range":
        x, y, x2, y2 = retangulo(p["intervalo"])
        livro = load_workbook(destino, read_only=True, data_only=True)
        try:
            aba = livro[p["aba"]] if p["aba"] else livro.active
            linhas = aba.iter_rows(min_row=y, max_row=y2, min_col=x, max_col=x2, values_only=True)
            campos = [str(v).strip() if v is not None else "" for v in next(linhas, ())]
            if not campos or not all(campos) or len(set(campos)) != len(campos):
                raise ValueError("O intervalo precisa começar com títulos únicos e preenchidos.")
            return [dict(zip(campos, ("" if v is None else v for v in linha), strict=True))
                    for linha in linhas if any(v is not None for v in linha)]
        finally:
            livro.close()
    if destino.exists():
        raise FileExistsError("Escolha um arquivo novo. A planilha existente foi preservada.")
    origem = resolver(pasta, p["modelo_xlsx"]) if p.get("modelo_xlsx") else None
    if origem and origem.suffix.lower() != ".xlsx":
        raise ValueError("O modelo deve ser XLSX.")
    livro = load_workbook(origem) if origem else Workbook()
    tmp = None
    try:
        aba = livro.active
        if p["aba"]:
            if not origem:
                aba.title = p["aba"]
            else:
                aba = livro[p["aba"]]
        if t == "write_range":
            campos = conferir(dados)
            x, y, x2, y2 = retangulo(p["inicio"])
            if (not campos or x != x2 or y != y2 or x+len(campos)-1 > 16384
                    or y+len(dados)+int(p["cabecalho"])-1 > 1048576):
                raise ValueError("Confira a tabela e a célula inicial.")
            for i in range(-int(p["cabecalho"]), len(dados)):
                for j, nome in enumerate(campos):
                    valor = nome if i < 0 else dados[i][nome]
                    if not isinstance(valor, (str, float, int, Decimal, date, type(None))):
                        raise ValueError("A tabela contém uma célula incompatível.")
                    if isinstance(valor, str) and len(valor) > 32767:
                        raise ValueError("Texto longo demais para o Excel.")
                    celula = aba.cell(y + i + int(p["cabecalho"]), x + j)
                    celula.value = valor
                    if isinstance(valor, str):
                        celula.data_type = "s"
        with NamedTemporaryFile(dir=destino.parent, delete=False) as f:
            tmp = Path(f.name)
        livro.save(tmp)
        # Publicação exclusiva. Nunca substitui um arquivo criado em paralelo.
        os.link(tmp, destino)
    finally:
        livro.close()
        if tmp:
            tmp.unlink(missing_ok=True)
