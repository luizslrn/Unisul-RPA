"""Blocos, variáveis e condições. Não executa expressões Python."""

import re
from decimal import Decimal, InvalidOperation

from unisul.motor.catalogo import ACOES, BLOCOS, modelo

NOVOS = {
    **{k: v[0] for k, v in ACOES.items()},
    "read_cell": "Ler célula",
    "write_cell": "Escrever célula",
    "continue": "Próximo item",
    "break": "Interromper loop",
    "try": "Tratar erro",
    "group": "Atividades",
    "nfe": "Para cada NF-e",
    "until": "Aguardar texto (OCR)",
    "wait_element": "Aguardar Elemento",
    "exists": "Verificar elemento",
    "set": "Definir variável",
    "if": "Se / Senão",
    "each": "Para cada",
    "window": "Controlar janela",
}
RAMOS = {
    **BLOCOS,
    "try": ("tentar", "erro"),
    "wait_element": ("encontrado", "nao_encontrado"),
    "group": ("acoes",),
    "if": ("entao", "senao"),
    "each": ("corpo",),
    "nfe": ("corpo",),
}
ROTULOS = {
    "passos": "Executar",
    "primeiro": "Caso 1",
    "segundo": "Caso 2",
    "padrao": "Padrão",
    "tentar": "Tentar",
    "erro": "Em caso de erro",
    "encontrado": "Encontrado",
    "nao_encontrado": "Não Encontrado",
    "acoes": "Adicionar ao grupo",
    "entao": "Então",
    "senao": "Senão",
    "corpo": "Repetir",
}
OPERADORES = [
    "Igual a",
    "Diferente de",
    "Contém",
    "Não contém",
    "Começa com",
    "Termina com",
    "Maior que",
    "Menor que",
    "Maior ou igual",
    "Menor ou igual",
    "Está vazio",
    "Não está vazio",
]
JANELAS = ["Ativar", "Aguardar", "Maximizar", "Minimizar", "Restaurar", "Fechar"]
VAR = re.compile(r"{{([^{}]+)}}")
MAX_NIVEL = 8
CAMPOS_ERRO = ("erro", "passo_erro", "tentativa", "captura_erro")


CELULAS = ("read_cell", "write_cell")


class ControleLaco(Exception):
    """Desvio do fluxo consumido somente pelo Para cada mais próximo."""


def criar(tipo):
    if tipo in ACOES:
        return modelo(tipo)
    return {
        "read_cell": dict(tipo=tipo, modo="celula", alvo="", nome="valor_lido"),
        "write_cell": dict(tipo=tipo, modo="coluna", alvo="", texto="", limpar=False),
        "continue": dict(tipo=tipo),
        "break": dict(tipo=tipo),
        "try": dict(
            tipo=tipo,
            tentar=[],
            erro=[],
            repeticoes=0,
            intervalo_ms=1000,
            capturar=False,
            continuar=False,
        ),
        "group": dict(tipo=tipo, titulo="Atividades", recolhido=False, acoes=[]),
        "wait_element": dict(
            tipo=tipo,
            target={},
            options=dict(
                condition="appear",
                timeout_ms=10000,
                poll_interval_ms=200,
                require_visible=True,
                require_stable=True,
                on_timeout="branch_else",
            ),
            encontrado=[],
            nao_encontrado=[],
        ),
        "until": dict(
            tipo=tipo, texto="", area=None, segundos=20, nome="encontrado", parar=True
        ),
        "exists": dict(tipo=tipo, texto="", area=None, nome="existe"),
        "nfe": dict(tipo=tipo, texto="", area=None, segundos=30, marca="OK", corpo=[]),
        "set": dict(tipo=tipo, nome="minha_variavel", texto=""),
        "if": dict(
            tipo=tipo, texto="", operador=OPERADORES[0], valor="sim", entao=[], senao=[]
        ),
        "each": dict(tipo=tipo, fonte="planilha", nome="item", texto="", corpo=[]),
        "window": dict(tipo=tipo, texto="", acao="Ativar", segundos=10, exato=False),
    }[tipo]


def iterar(passos):
    for p in passos:
        yield p
        for k in RAMOS.get(p["tipo"], ()):
            yield from iterar(p[k])


def sem_grupos(passos):
    """Percorre o nível lógico, preservando os limites de condições e laços."""
    for p in passos:
        if p["tipo"] == "group":
            yield from sem_grupos(p["acoes"])
        else:
            yield p


def titulo_grupo(p):
    return p["titulo"].strip() or NOVOS["group"]


def por_linha(passos):
    return any(
        p["tipo"] in ("nfe", *CELULAS)
        or (p["tipo"] == "each" and p["fonte"] == "planilha")
        for p in iterar(passos)
    )


def destino_valido(p, destino):
    return not any(
        x[k] is destino for x in iterar([p]) for k in RAMOS.get(x["tipo"], ())
    )


def altura(passos):
    return max(
        (1 + altura(p[k]) for p in passos for k in RAMOS.get(p["tipo"], ())), default=0
    )


def validar_espera(p, completo, erro):
    op = p["options"]
    if (
        set(op) != set(criar("wait_element")["options"])
        or op["condition"] not in ("appear", "vanish")
        or op["on_timeout"] not in ("branch_else", "fail")
        or any(type(op[k]) != bool for k in ("require_visible", "require_stable"))
        or any(
            type(op[k]) != int or not 1 <= op[k] <= 600000
            for k in ("timeout_ms", "poll_interval_ms")
        )
    ):
        erro("Opções de espera inválidas. Use tempos de 1 a 600000 ms.")
    alvo = p["target"]
    if (
        set(alvo) == {"ref"}
        and isinstance(alvo["ref"], str)
        and alvo["ref"].isidentifier()
    ):
        return
    img = alvo.get("fallback_image", "")
    if (
        set(alvo) - {"win", "linux", "fallback_image"}
        or not isinstance(img, str)
        or len(img) > 8 * 1024 * 1024
    ):
        erro("Alvo ou recorte inválido.")
    indicado = bool(img)
    for sistema, papel in (("win", "control_type"), ("linux", "role")):
        sel = alvo.get(sistema, {})
        if (
            not isinstance(sel, dict)
            or set(sel) - {"app", "name", "automation_id", papel}
            or any(not isinstance(v, str) or len(v) > 512 for v in sel.values())
        ):
            erro("Seletor inválido.")
        indicado |= bool(
            sel.get("name", "").strip() or sel.get("automation_id", "").strip()
        )
    if completo and not indicado:
        erro("Indique um elemento na tela ou informe o nome ou ID.")


def validar_novo(p, completo, erro):
    t = p["tipo"]
    for k, padrao in criar(t).items():
        v = p[k]
        if k == "imagem" and t == "element":
            continue
        if k == "area":
            if v is not None and (
                type(v) != list
                or len(v) != 4
                or any(type(x) != int or not 0 <= x < 100000 for x in v)
                or min(v[2:]) < 3
            ):
                erro("Área inválida.")
        elif k == "segundos":
            if type(v) not in (int, float) or not 0.1 <= v <= 600:
                erro("Limite de tempo inválido.")
        elif type(v) != type(padrao) or (isinstance(v, str) and len(v) > 4096):
            erro("Propriedade inválida.")
    if t in CELULAS:
        if p["modo"] not in ("celula", "coluna"):
            erro("Modo de endereço inválido.")
        if completo and t == "write_cell" and not p["limpar"] and not p["texto"]:
            erro("Informe o texto ou marque Limpar conteúdo.")
        if completo and not p["alvo"].strip():
            erro("Informe o endereço da célula ou o título da coluna.")
        if completo and p["modo"] == "celula" and "{{" not in p["alvo"]:
            if not re.fullmatch(r"[A-Za-z]{1,3}[1-9][0-9]{0,6}", p["alvo"].strip()):
                erro("Use um endereço de célula como B2.")
            if t == "write_cell" and re.fullmatch(r"[A-Za-z]{1,3}1", p["alvo"].strip()):
                erro("O cabeçalho é somente leitura.")
    if t == "each" and "filtro" in p:
        f = p["filtro"]
        if (
            not isinstance(f, dict)
            or set(f) != {"coluna", "operador", "valor"}
            or any(type(v) != str or len(v) > 4096 for v in f.values())
            or f["operador"] not in OPERADORES
            or p["fonte"] != "planilha"
        ):
            erro("Filtro de planilha inválido.")
        if completo and not f["coluna"].strip():
            erro("Escolha a coluna do filtro.")
    if t == "try":
        if not 0 <= p["repeticoes"] <= 5 or not 100 <= p["intervalo_ms"] <= 60000:
            erro("Use de 0 a 5 novas tentativas e um intervalo de 100 a 60000 ms.")
        if completo and not any(sem_grupos(p["tentar"])):
            erro("Adicione uma ação em Tentar.")
    if t == "wait_element":
        validar_espera(p, completo, erro)
    if t == "group" and (
        len(p["titulo"]) > 100 or any(c in p["titulo"] for c in "\r\n\x00")
    ):
        erro("Use até 100 caracteres em uma linha para o nome do grupo.")
    if t == "if" and p["operador"] not in OPERADORES:
        erro("Comparação inválida.")
    if t == "each" and p["fonte"] not in ("planilha", "lista"):
        erro("Fonte inválida.")
    if t == "window" and p["acao"] not in JANELAS:
        erro("Ação de janela inválida.")
    if t == "nfe" and "xml" in p:
        xml = p["xml"]
        if (
            not isinstance(xml, dict)
            or set(xml) != {"coluna", "pasta"}
            or any(
                type(v) != str or len(v) > 4096 or any(c in v for c in "\r\n\x00")
                for v in xml.values()
            )
            or (completo and not xml["coluna"].strip())
        ):
            erro("Informe a coluna com o arquivo XML e confira a pasta.")
    if t == "nfe" and p["marca"] not in ("OK", "LANÇADO"):
        erro("Selecione OK ou LANÇADO.")
    if not completo:
        return
    if (
        "nome" in p
        and not (t == "message" and not p["nome"])
        and (t != "each" or p["fonte"] == "lista")
    ):
        if not p["nome"].isidentifier() or len(p["nome"]) > 64 or p["nome"] == "indice":
            erro("Use um nome de variável sem espaços. O nome indice é reservado.")
    if t in ("until", "exists", "window", "if") and not p["texto"].strip():
        erro("Preencha o texto ou valor de referência.")
    if t == "nfe":
        if not p["texto"].strip() or not p["area"]:
            erro("Informe a mensagem de sucesso e delimite a área de confirmação.")
    if t == "each" and not p["corpo"]:
        erro("Adicione ações ao bloco Repetir.")
    if t == "if" and not (p["entao"] or p["senao"]):
        erro("Adicione ações em Então ou Senão.")
    if t == "each" and p["fonte"] == "lista" and not p["texto"].strip():
        erro("Informe os itens da lista.")


def substituir_vars(texto, contexto):
    def obter(match):
        chave = match[1].strip()
        if chave not in contexto:
            raise ValueError(
                f"Variável ou coluna ausente • {chave}. Confira a ordem dos passos e a planilha."
            )
        return str(contexto[chave])

    return VAR.sub(obter, texto)


def comparar(a, op, b):
    i = OPERADORES.index(op)
    if i in range(6, 10):
        try:
            x, y = (Decimal(v.strip().replace(",", ".")) for v in (a, b))
            if not x.is_finite() or not y.is_finite():
                raise InvalidOperation
        except InvalidOperation as exc:
            raise ValueError(
                "A comparação exige dois números sem separador de milhar."
            ) from exc
        return (x > y, x < y, x >= y, x <= y)[i - 6]
    a, b = a.strip().casefold(), b.strip().casefold()
    return {
        0: a == b,
        1: a != b,
        2: b in a,
        3: b not in a,
        4: a.startswith(b),
        5: a.endswith(b),
        10: not a,
        11: bool(a),
    }[i]


def filtrar_linhas(itens, filtro, contexto):
    coluna = filtro["coluna"].strip()
    if not itens or coluna not in itens[0]:
        raise ValueError("Selecione uma coluna da planilha importada.")
    op = filtro["operador"]
    direito = (
        "" if op in OPERADORES[-2:] else substituir_vars(filtro["valor"], contexto)
    )
    return [item for item in itens if comparar(item[coluna], op, direito)]
