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


def formatar(valor, mascara="dd/MM/yyyy"):
    if not isinstance(mascara, str) or len(mascara) > 80 or "%" in mascara:
        raise ValueError("Confira a máscara de data.")
    d = data(valor)
    partes = {"dd": d.day, "MM": d.month, "yyyy": d.year, "HH": getattr(d, "hour", 0),
              "mm": getattr(d, "minute", 0), "ss": getattr(d, "second", 0)}
    return re.sub("dd|MM|yyyy|HH|mm|ss", lambda m: str(partes[m[0]]).zfill(len(m[0])), mascara)


def juntar(itens, separador=", "):
    if not isinstance(itens, list) or not isinstance(separador, str):
        raise ValueError("Informe uma lista e um separador.")
    valores = []
    n = 0
    for item in itens:
        texto = str(item)
        n += len(texto) + len(separador)
        if n > 65536:
            limitado()
        valores.append(texto)
    return separador.join(valores)


def item(valor, chave):
    if type(valor) not in (dict, list, str) or type(chave) not in (int, str):
        raise ValueError("Use uma chave ou posição válida.")
    return valor[chave]


FUNCOES = {
    "Agora": datetime.now,
    "Formatar": formatar,
    "EstaVazio": lambda valor: valor is None or (not valor.strip() if isinstance(valor, str)
                                                else valor in ([], {})),
    "ParaDecimal": numero,
    "ParaInteiro": lambda v: converter(v, "Inteiro"),
    "Somar": lambda itens: sum((numero(v) for v in itens), Decimal(0)) if isinstance(itens, list) else limitado(),
    "Juntar": juntar,
    "Unicos": lambda itens: list(dict.fromkeys(itens)) if isinstance(itens, list) else limitado(),
    "Trecho": lambda s, inicio, tamanho: str(s)[inicio:inicio+tamanho],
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
    "Item": item,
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


METODOS = {"Formatar", "EstaVazio", "ParaDecimal", "ParaInteiro", "Maiusculas", "Minusculas",
           "Limpar", "Contem", "ComecaCom", "TerminaCom", "Separar", "Quantidade",
           "Juntar", "Unicos", "Somar", "Trecho", "Trocar", "Arredondar", "Moeda"}


def arquivo_existe(no):
    return (isinstance(no, ast.Call) and isinstance(no.func, ast.Attribute)
            and no.func.attr == "Existe" and isinstance(no.func.value, ast.Name)
            and no.func.value.id == "Arquivo")


def usa_arquivo(p):
    if "formula" not in p:
        return False
    texto = re.sub(r"{{([^{}]+)}}", "_campo", p["formula"].strip())
    return any(arquivo_existe(n) for n in ast.walk(analisar(texto)))


def analisar(texto):
    """Rejeitar nós não autorizados mesmo em trechos que o curto-circuito pularia."""
    if len(texto) > 4096:
        limitado()
    try:
        raiz = ast.parse(texto, mode="eval")
    except (SyntaxError, RecursionError) as exc:
        raise ValueError("Confira a sintaxe da expressão.") from exc
    # Somente a sintaxe de chamada é aceita. Nenhum atributo Python é consultado.
    chamadas = {n.func for n in ast.walk(raiz) if isinstance(n, ast.Call)}
    permitidos = (ast.List, ast.Subscript, ast.Attribute, ast.Expression, ast.Name, ast.Load, ast.Constant, ast.UnaryOp,
                  ast.USub, ast.Not, ast.BoolOp, ast.And, ast.Or, ast.Compare,
                  ast.BinOp, ast.Call, *OPS)
    for i, no in enumerate(ast.walk(raiz)):
        if i >= 100:
            limitado()
        if not isinstance(no, permitidos) or (
            isinstance(no, ast.Call) and (
                no.keywords or not (
                    isinstance(no.func, ast.Name) and no.func.id in FUNCOES
                    or isinstance(no.func, ast.Attribute) and no.func.attr in METODOS
                    or arquivo_existe(no) and len(no.args) == 1
                )
            )
        ) or (isinstance(no, ast.Attribute) and no not in chamadas) or (isinstance(no, ast.Compare) and len(no.ops) != 1):
            raise ValueError("Use apenas funções e operadores do Studio.")
    return raiz


def avaliar(fonte, contexto, tipo="Automático", pasta=None):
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
        if isinstance(n, ast.List):
            return [calcular(x) for x in n.elts]
        if isinstance(n, ast.Subscript):
            return item(calcular(n.value), calcular(n.slice))
        if arquivo_existe(n):
            from unisul.dados.operacoes import resolver
            nome = calcular(n.args[0])
            if not isinstance(nome, str):
                raise ValueError("Informe um caminho relativo.")
            return resolver(pasta, nome).is_file()
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute):
            return FUNCOES[n.func.attr](calcular(n.func.value), *(calcular(x) for x in n.args))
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
    reservados = {no.func.value for no in ast.walk(raiz) if arquivo_existe(no)}
    for no in ast.walk(raiz):
        if no not in reservados and isinstance(no, ast.Name) and no.id not in FUNCOES and no.id != "_campo":
            campos.add(no.id)
    return campos
