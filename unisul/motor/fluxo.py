"""Leitura local, validação dos passos e substituição de colunas."""

import csv
from codecs import BOM_UTF8, BOM_UTF16_LE, BOM_UTF16_BE
from pathlib import Path

from unisul.motor.catalogo import OPCIONAIS, validar_campos, validar_contexto
from unisul.motor.contrato import desserializar
from unisul.sistema.aplicativo import executavel
from unisul.sistema.inteligente import novo_alvo, validar_alvo
from unisul.sistema.rolagem import nova_rolagem, validar_rolagem
from unisul.dados.planilha import conferir_nome, dados_xlsx
from unisul.motor.logica import (
    CELULAS,
    MAX_NIVEL,
    NOVOS,
    RAMOS,
    criar,
    iterar,
    sem_grupos,
    substituir_vars,
    validar_novo,
)

NOMES = {
    **NOVOS,
    "app": "Usar aplicativo",
    "scroll": "Rolar mouse",
    "click": "Clique",
    "smart": "Clique",
    "ocr": "Clique",
    "fill": "Preencher campo",
    "key": "Pressionar tecla",
    "select": "Selecionar tudo",
    "wait": "Aguardar",
}
TECLAS = [
    "Tab",
    "Enter",
    "Shift+Tab",
    "Espaço",
    "Baixo",
    "Cima",
    "Esquerda",
    "Direita",
    "Home",
    "End",
    "Backspace",
    "Delete",
    "Ctrl+Home",
    "Ctrl+End",
    "Ctrl+A",
    "Ctrl+C",
    "Ctrl+V",
]


def novo(tipo):
    if tipo == "scroll":
        return nova_rolagem()
    if tipo == "smart":
        return novo_alvo()
    if tipo in NOVOS:
        return criar(tipo)
    if tipo == "app":
        return dict(tipo="app", caminho="", segundos=2.0, uma_vez=True, pronto="")
    return dict(
        tipo=tipo,
        texto="",
        ponto=None,
        area=None,
        tecla="Tab",
        modo=0,
        substituir=True,
        segundos=1,
        dx=0,
        dy=0,
    )


def validar(passos, completo=True):
    passos = desserializar(passos)
    _validar(passos, completo, 0, "", [0])
    if completo:
        elementos = {}
        for a in iterar(passos):
            if a["tipo"] == "element":
                if a["nome"] in elementos:
                    raise ValueError("Elemento duplicado • " + a["nome"])
                elementos[a["nome"]] = a
        validar_contexto(passos, elementos)
        notas = [p for p in iterar(passos) if p["tipo"] == "nfe"]
        if notas:
            if any(p["tipo"] in CELULAS for p in iterar(passos)):
                raise ValueError(
                    "Mantenha as ações de célula em um fluxo separado de Para cada NF-e."
                )
            if (
                len(notas) != 1
                or not any(p is notas[0] for p in sem_grupos(passos))
                or any(
                    p["tipo"] == "each" and p["fonte"] == "planilha"
                    for p in iterar(passos)
                )
            ):
                raise ValueError(
                    "Use um único Para cada NF-e no fluxo principal, sem outro laço de planilha."
                )
            for p in iterar(passos):
                if any(
                    p.get(k)
                    in (
                        "ID",
                        "NumNota",
                        "DataValidade",
                        "Total",
                        "Registro",
                        "Valor01",
                        "Valor02",
                    )
                    for k in ("nome", "estado")
                ):
                    raise ValueError(
                        "Use um nome de variável diferente das colunas de NF-e."
                    )

    return passos


def _validar(passos, completo, nivel, prefixo, total, laco=False, linha=False):
    if nivel > MAX_NIVEL:
        raise ValueError(f"Use no máximo {MAX_NIVEL} níveis de blocos.")
    if not isinstance(passos, list) or len(passos) > 500:
        raise ValueError("Use uma lista com até 500 passos.")
    total[0] += len(passos)
    if total[0] > 500:
        raise ValueError("Use no máximo 500 ações, incluindo os blocos.")
    if completo and not passos and nivel == 0:
        raise ValueError("Inclua pelo menos um passo.")
    for i, p in enumerate(passos, 1):

        def erro(msg, i=i):
            raise ValueError(f"Passo {prefixo}{i} • {msg}")

        if (
            not isinstance(p, dict)
            or not isinstance(p.get("tipo"), str)
            or p.get("tipo") not in NOMES
            or (
                set(p)
                - set(OPCIONAIS.get(p["tipo"], {}))
                - (
                    {"alternativas"}
                    if p["tipo"] == "element"
                    else {"busca"}
                    if p["tipo"] in ("smart", "ocr")
                    else {"filtro"}
                    if p["tipo"] == "each"
                    else {"xml"}
                    if p["tipo"] == "nfe"
                    else set()
                )
            )
            != set(novo(p["tipo"]))
        ):
            erro("Formato inválido.")
        try:
            validar_campos(p, completo, erro)
            if p["tipo"] == "scroll":
                validar_rolagem(p, completo)
                continue
            if "busca" in p:
                validar_rolagem(p["busca"], completo, busca=True)
        except ValueError as exc:
            erro(str(exc))
        if p["tipo"] == "smart":
            try:
                validar_alvo(p, completo and not p.get("ref"))
            except ValueError as exc:
                erro(str(exc))
            continue
        if p["tipo"] in NOVOS:
            validar_novo(p, completo, erro)
            if completo and p["tipo"] in ("break", "continue") and not laco:
                erro("Use este comando dentro de Para cada.")
            if (
                completo
                and p["tipo"] in CELULAS
                and p["modo"] == "coluna"
                and not linha
            ):
                erro("Use Linha atual dentro de Para cada com fonte de planilha.")
            for ramo in RAMOS.get(p["tipo"], ()):
                eh_laco = p["tipo"] in ("each", "while", "do_until")
                # Um salto não pode transformar um tratamento com parada em sucesso.
                bloqueado = ramo == "erro" and not p["continuar"]
                _validar(
                    p[ramo],
                    completo,
                    nivel + 1,
                    f"{prefixo}{i}.{ramo}.",
                    total,
                    eh_laco or (laco and not bloqueado),
                    linha or (eh_laco and p.get("fonte") == "planilha"),
                )
            if completo and p["tipo"] == "nfe":
                for interno in iterar(p["corpo"]):
                    if interno["tipo"] == "try" and interno["continuar"]:
                        erro(
                            "Em Para cada NF-e, escolha Interromper após tratar o erro. Uma falha não pode levar à confirmação."
                        )
                corpo = list(sem_grupos(p["corpo"]))
                if not corpo:
                    erro("Inclua os passos do lançamento e termine com a confirmação.")
                fim = corpo[-1]
                if fim["tipo"] not in ("ocr", "click") and not (
                    fim["tipo"] == "key" and fim["tecla"] == "Enter"
                ):
                    erro(
                        "O último passo do bloco deve clicar em confirmar ou pressionar Enter."
                    )
            continue
        if p["tipo"] == "app":
            if (
                type(p["uma_vez"]) is not bool
                or not isinstance(p["caminho"], str)
                or len(p["caminho"]) > 4096
                or not isinstance(p["pronto"], str)
                or len(p["pronto"]) > 200
                or type(p["segundos"]) not in (int, float)
                or not 0 <= p["segundos"] <= 600
            ):
                erro("Configuração de aplicativo inválida.")
            if completo:
                try:
                    executavel(p["caminho"])
                except (ValueError, OSError) as exc:
                    erro(str(exc))
            continue
        if (
            not isinstance(p["texto"], str)
            or len(p["texto"]) > 4096
            or p["tecla"] not in TECLAS
            or type(p["substituir"]) != bool
            or type(p["modo"]) != int
            or not 0 <= p["modo"] <= 2
            or any(type(p[k]) != int or abs(p[k]) > 4000 for k in ("dx", "dy"))
            or type(p["segundos"]) not in (int, float)
            or not 0.1 <= p["segundos"] <= 600
        ):
            erro("Configuração inválida.")
        for k, n in [("ponto", 2), ("area", 4)]:
            v = p[k]
            if v is not None and (
                not isinstance(v, list)
                or len(v) != n
                or any(type(x) != int or not 0 <= x < 100000 for x in v)
                or (n == 4 and min(v[2:]) < 3)
            ):
                erro("Coordenadas inválidas.")
        if completo:
            if p["tipo"] == "click" and p["ponto"] is None:
                erro("Marque um ponto na tela.")
            if p["tipo"] in ("fill", "ocr") and not p["texto"].strip():
                erro("Informe o texto.")


def linhas(it, posicoes=None):
    cab = [str(x).strip() if x is not None else "" for x in next(it, ())]
    if (
        not cab
        or any(not c or "{" in c or "}" in c for c in cab)
        or len(set(cab)) != len(cab)
    ):
        raise ValueError(
            "Use títulos únicos na primeira linha, sem chaves nem colunas vazias."
        )
    dados = []
    for i, row in enumerate(it, 2):
        if all(v is None or v == "" for v in row):
            continue
        if len(row) != len(cab):
            raise ValueError(f"Linha {i} com número incorreto de colunas.")
        if posicoes is not None:
            posicoes.append(i)
        dados.append(dict(zip(cab, ("" if v is None else str(v) for v in row))))
    if not dados:
        raise ValueError("A planilha não contém registros.")
    return dados


def ler(caminho):
    path = Path(caminho)
    conferir_nome(path)
    if path.suffix.lower() == ".xlsx":
        with path.open("rb") as arquivo, dados_xlsx(arquivo) as (_, valores):
            return linhas(valores)
    if path.suffix.lower() != ".csv":
        raise ValueError("Selecione um CSV ou XLSX.")
    with path.open("rb") as arquivo:
        inicio = arquivo.read(4)
    if inicio.startswith(BOM_UTF8):
        formatos = ("utf-8-sig",)
    elif inicio.startswith((BOM_UTF16_LE, BOM_UTF16_BE)):
        formatos = ("utf-16",)
    else:
        formatos = ("utf-8", "cp1252")

    for formato in formatos:
        try:
            return _ler_csv(path, formato)
        except UnicodeDecodeError as erro:
            # Um acento pode aparecer só após a amostra. Reinicie a leitura inteira.
            if formato == formatos[-1]:
                raise ValueError(
                    "Não foi possível identificar a codificação do CSV. "
                    "Exporte novamente como CSV UTF-8 ou use XLSX."
                ) from erro


def _ler_csv(path, formato):
    with path.open(encoding=formato, newline="") as f:
        return linhas(csv.reader(f, delimiter=separador(f)))


def separador(f):
    amostra = f.read(8192)
    if "\x00" in amostra:
        raise ValueError(
            "O arquivo não parece um CSV de texto. Exporte como CSV UTF-8 ou use XLSX."
        )
    try:
        sep = csv.Sniffer().sniff(amostra, delimiters=",;\t").delimiter
    except csv.Error:
        f.seek(0)
        sep = max(",;\t", key=f.readline().count)
    f.seek(0)
    return sep


def expandir(p, row):
    if p["tipo"] in ("scroll", "wait_element"):
        return ""
    if p["tipo"] == "app":
        return p["caminho"]

    texto = substituir_vars(p["texto"], row)
    if p["tipo"] in ("ocr", "until", "exists", "window") and not texto.strip():
        raise ValueError("O alvo está vazio.")
    return texto


def ativos(passos):
    from copy import deepcopy

    def filtrar(bloco):
        for p in bloco:
            if getattr(p, "desativado", False):
                continue
            for k in RAMOS.get(p["tipo"], ()):
                p[k] = list(filtrar(p[k]))
            yield p

    if any(p["tipo"] == "nfe" for p in iterar(passos)) and any(
        getattr(p, "desativado", False) for p in iterar(passos)
    ):
        raise ValueError("Reative todas as ações antes de executar um lote de NF-e.")
    return list(filtrar(deepcopy(passos)))
