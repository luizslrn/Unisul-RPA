"""Expressões do Studio. Os dados nunca viram código."""

import ast
import json
import operator
import re
from datetime import date, datetime, timedelta
from decimal import Decimal, localcontext

TIPOS = [
    "Automático",
    "Texto",
    "Inteiro",
    "Decimal",
    "Booleano",
    "Data",
    "Lista",
    "Tabela",
    "Dicionário",
    "Elemento",
]


def numero(v):
    s = str(v).strip().removeprefix("R$").strip()
    if "," in s:
        s = s.replace(".", "").replace(",", ".")
    n = Decimal(s)
    if not n.is_finite() or abs(n.adjusted()) > 100 or len(n.as_tuple().digits) > 128:
        raise ValueError("Número fora do limite.")
    return n


def data(v):
    if isinstance(v, date):
        return v
    s = str(v).strip()
    return (
        datetime.strptime(s, "%d/%m/%Y").date() if "/" in s else date.fromisoformat(s)
    )


def converter(v, tipo):
    if tipo == "Automático":
        return v
    if tipo == "Texto":
        return str(v)
    if tipo == "Elemento":
        if not isinstance(v, str) or not v.isidentifier():
            raise ValueError("Informe o nome de um elemento.")
        return v
    if tipo == "Data":
        return data(v)
    if tipo == "Decimal":
        return numero(v)
    if tipo == "Inteiro":
        n = numero(v)
        if n == int(n):
            return int(n)
    if tipo == "Booleano":
        s = str(v).lower().strip()
        if s in ("sim", "true", "verdadeiro", "1"):
            return True
        if s in ("não", "nao", "false", "falso", "0"):
            return False
    if tipo in ("Lista", "Tabela", "Dicionário"):
        if isinstance(v, str):
            v = json.loads(v)
        if tipo == "Dicionário" and isinstance(v, dict):
            return v
        if isinstance(v, list) and (
            tipo == "Lista"
            or (tipo == "Tabela" and all(isinstance(r, dict) for r in v))
        ):
            return v
    raise ValueError(f"Valor incompatível com {tipo}.")


FUNCOES = {
    "Contem": lambda valor, parte: str(parte) in str(valor),
    "ComecaCom": lambda valor, inicio: str(valor).startswith(str(inicio)),
    "TerminaCom": lambda valor, fim: str(valor).endswith(str(fim)),
    "Separar": lambda valor, sep: str(valor).split(str(sep)),
    "Quantidade": len,
    "Hoje": date.today,
    "Data": data,
    "Numero": numero,
    "Texto": str,
    "Tamanho": len,
    "Limpar": lambda x: str(x).strip(),
    "Maiusculas": lambda x: str(x).upper(),
    "Minusculas": lambda x: str(x).lower(),
    "Trocar": lambda s, a, b: (
        str(s).replace(a, b) if len(str(s)) * (len(b) + 1) < 100000 else limitado()
    ),
    "Dias": lambda n: timedelta(days=int(n)),
    "FormatarData": lambda d: data(d).strftime("%d/%m/%Y"),
    "Moeda": lambda n: f"{numero(n):.2f}".replace(".", ","),
    "Arredondar": lambda n: round(numero(n), 2),
    "Item": operator.getitem,
    "Concatenar": lambda *xs: "".join(map(str, xs)),
}
OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Eq: operator.eq,
    ast.NotEq: operator.ne,
    ast.Lt: operator.lt,
    ast.LtE: operator.le,
    ast.Gt: operator.gt,
    ast.GtE: operator.ge,
}


def limitado():
    raise ValueError("Expressão ou resultado grande demais.")


def analisar(texto):
    """Rejeitar nós não autorizados mesmo em trechos que o curto-circuito pularia."""
    if len(texto) > 4096:
        limitado()
    try:
        raiz = ast.parse(texto, mode="eval")
    except (SyntaxError, RecursionError) as exc:
        raise ValueError("Confira a sintaxe da expressão.") from exc
    permitidos = (ast.Expression, ast.Name, ast.Load, ast.Constant, ast.UnaryOp,
                  ast.USub, ast.Not, ast.BoolOp, ast.And, ast.Or, ast.Compare,
                  ast.BinOp, ast.Call, *OPS)
    for i, no in enumerate(ast.walk(raiz)):
        if i >= 100:
            limitado()
        if not isinstance(no, permitidos) or (
            isinstance(no, ast.Call) and (
                not isinstance(no.func, ast.Name) or no.func.id not in FUNCOES or no.keywords
            )
        ) or (isinstance(no, ast.Compare) and len(no.ops) != 1):
            raise ValueError("Use apenas funções e operadores do Studio.")
    return raiz


def avaliar(fonte, contexto, tipo="Automático"):
    if len(fonte) > 4096:
        limitado()
    nomes = {}

    def token(m):
        k = f"_campo_{len(nomes)}"
        nomes[k] = m[1].strip()
        return k

    texto = re.sub(r"{{([^{}]+)}}", token, fonte.strip())

    def calcular(n):
        v = visitar(n)
        if isinstance(v, str) and len(v) > 65536:
            limitado()
        if type(v) in (Decimal, int):
            numero(v)
        return v

    def visitar(n):
        if isinstance(n, ast.Name):
            k = nomes.get(n.id, n.id)
            if k not in contexto:
                raise ValueError(f"Variável ausente • {k}")
            return contexto[k]
        if isinstance(n, ast.Constant):
            if type(n.value) is float:
                return numero(ast.get_source_segment(texto, n))
            if type(n.value) in (str, bool, int):
                return n.value
        if (
            isinstance(n, ast.Call)
            and isinstance(n.func, ast.Name)
            and n.func.id in FUNCOES
            and not n.keywords
        ):
            return FUNCOES[n.func.id](*(calcular(x) for x in n.args))
        if isinstance(n, ast.BoolOp):
            for parte in n.values:
                condicao = converter(calcular(parte), "Booleano")
                if condicao == isinstance(n.op, ast.Or):
                    return condicao
            return condicao
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.Not):
            return not converter(calcular(n.operand), "Booleano")
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub):
            return -numero(calcular(n.operand))
        if isinstance(n, ast.Compare) and len(n.ops) == 1 and type(n.ops[0]) in OPS:
            return OPS[type(n.ops[0])](calcular(n.left), calcular(n.comparators[0]))
        if isinstance(n, ast.BinOp) and type(n.op) in OPS:
            a, b = calcular(n.left), calcular(n.right)
            if isinstance(n.op, (ast.Add, ast.Sub)) and isinstance(
                a, (date, timedelta)
            ):
                return OPS[type(n.op)](a, b)
            if type(a) is not int or type(b) is not int or isinstance(n.op, ast.Div):
                a, b = numero(a), numero(b)
            return OPS[type(n.op)](a, b)
        raise ValueError("Use apenas funções e operadores do Studio.")

    try:
        raiz = analisar(texto)
        with localcontext() as ctx:
            ctx.prec = 38
            return converter(calcular(raiz.body), tipo)
    except (
        TypeError,
        KeyError,
        IndexError,
        ArithmeticError,
        SyntaxError,
        RecursionError,
    ) as exc:
        raise ValueError("Confira os tipos, a fórmula e os argumentos.") from exc


def dependencias(fonte):
    """Lista entradas que uma fórmula parcial precisa ter antes de rodar."""
    campos = set()

    def token(m):
        campos.add(m[1].strip())
        return "_campo"

    try:
        raiz = analisar(re.sub(r"{{([^{}]+)}}", token, fonte.strip()))
    except (SyntaxError, RecursionError) as exc:
        raise ValueError("Confira a sintaxe da expressão.") from exc
    for no in ast.walk(raiz):
        if isinstance(no, ast.Name) and no.id not in FUNCOES and no.id != "_campo":
            campos.add(no.id)
    return campos
