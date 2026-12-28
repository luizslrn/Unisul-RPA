"""Esquema único das ações adicionadas na prévia."""

from copy import deepcopy
from unisul.dados.registros import NIVEIS
from unisul.motor.expressoes import TIPOS

# Valores possíveis ficam na ordem em que aparecem no inspetor.
COMPARACOES = ["Igual a", "Diferente de", "Contém", "Não contém", "Começa com",
               "Termina com", "Maior que", "Menor que", "Maior ou igual",
               "Menor ou igual", "Está vazio", "Não está vazio"]
ACOES = {
    "web_scroll": ("Rolar componente", dict(ref="lista", deslocamento=["Para baixo", "Para cima", "Até o início", "Até o fim"], pixels=360)),
    "web_cell": ("Ler célula web", dict(ref="grade", posicao=1, coluna="Total", nome="valor")),
    "web_tab": ("Selecionar aba ou pop-up", dict(buscar_aba=["Título", "URL"], texto="Relatório", limite=10000)),
    "web_back": ("Voltar à aba inicial", dict(fechar=False)),
    "web_upload": ("Enviar arquivo", dict(ref="arquivo", caminho="entrada.pdf", limite=10000)),
    "web_download": ("Baixar arquivo", dict(ref="baixar", caminho="saida.pdf", limite=30000)),
    "web_ready": ("Aguardar alvo web", dict(ref="campo", estado_web=["Visível e estável", "Habilitado", "Oculto ou ausente"], limite=10000)),
    "read_range": ("Ler intervalo", dict(caminho="dados.xlsx", aba="", intervalo="A1:D11", nome="tabela")),
    "write_range": ("Escrever intervalo", dict(tabela="tabela", caminho="saida.xlsx", modelo_xlsx="", aba="", inicio="A1", cabecalho=True)),
    "new_book": ("Criar planilha", dict(caminho="novo.xlsx", aba="")),
    "filter_rows": ("Filtrar tabela", dict(tabela="tabela", coluna="ID", comparacao=COMPARACOES, criterio="", nome="filtrada")),
    "find_row": ("Buscar linha", dict(tabela="tabela", coluna="ID", comparacao=COMPARACOES, criterio="", nome="linha")),
    "sort_rows": ("Ordenar tabela", dict(tabela="tabela", coluna="ID", numerico=False, decrescente=False, nome="ordenada")),
    "row_count": ("Contar linhas", dict(tabela="tabela", nome="quantidade")),
    "add_row": ("Adicionar linha", dict(tabela="tabela", linha_json='{"ID":1}', nome="tabela")),
    "remove_row": ("Remover linha", dict(tabela="tabela", posicao=1, nome="tabela")),
    "unique_rows": ("Remover duplicatas", dict(tabela="tabela", coluna="", nome="unicas")),
    "merge_rows": ("Combinar tabelas", dict(tabela="tabela", segunda="outra", coluna="", nome="combinada")),
    "element": (
        "Definir elemento",
        dict(nome="campo", origem=["Desktop", "Área OCR", "CSS", "XPath"], seletor=""),
    ),
    "get_text": (
        "Obter texto",
        dict(
            ref="",
            leitura=["Automática", "Valor", "Nome", "OCR"],
            aparar=True,
            formato=TIPOS,
            nome="texto_lido",
        ),
    ),
    "attribute": ("Obter atributo", dict(ref="", atributo="name", nome="atributo")),
    "check_value": ("Verificar valor", dict(ref="", texto="", limite=5000)),
    "choose": ("Selecionar opção", dict(ref="", texto="")),
    "hover": ("Passar o mouse", dict(ref="")),
    "drag": ("Arrastar e soltar", dict(ref="", destino_ref="")),
    "table": ("Extrair tabela web", dict(ref="", nome="tabela")),
    "scope": (
        "Usar janela",
        dict(texto="", caminho="", maximizar=False, fechar=False, limite=10000),
    ),
    "browser": (
        "Usar navegador",
        dict(url="", motor=["Chromium", "Firefox"], limite=15000),
    ),
    "declare": ("Declarar variável", dict(nome="valor", formato=TIPOS,
        formula="0", escopo=["Fluxo", "Bloco"])),
    "expression": (
        "Calcular expressão",
        dict(nome="resultado", formula="", formato=TIPOS),
    ),
    "while": ("Enquanto", dict(formula="", maximo=100)),
    "do_until": ("Repetir até", dict(formula="", maximo=100)),
    "switch": ("Escolher caso", dict(texto="", caso1="sim", caso2="não")),
    "invoke": ("Chamar fluxo", dict(caminho="Rotina.json", entradas="", saidas="")),
    "subflow": ("Subfluxo", dict(titulo="Rotina", isolado=False)),
    "log": ("Registrar mensagem", dict(nivel=NIVEIS, texto="", privado=False)),
    "message": ("Exibir mensagem", dict(texto="")),
    "input": ("Solicitar entrada", dict(texto="", nome="resposta")),
    "file_exists": ("Verificar arquivo", dict(caminho="", nome="existe")),
    "list_files": ("Listar arquivos", dict(caminho=".", sufixo="", nome="arquivos")),
    "copy_file": ("Copiar arquivo", dict(caminho="", destino="")),
    "move_file": ("Mover arquivo", dict(caminho="", destino="")),
    "rename_file": ("Renomear arquivo", dict(caminho="", destino="")),
    "xml": ("Ler XML", dict(caminho="", tag="", nome="valor_xml")),
    "pdf": ("Ler PDF", dict(caminho="", nome="texto_pdf")),
    "http": ("Consultar API", dict(url="", json=True, nome="resposta")),
}
BLOCOS = {k: ("passos",) for k in ("scope", "browser", "subflow", "while", "do_until")}
BLOCOS["switch"] = ("primeiro", "segundo", "padrao")
OPCIONAIS = {
    "element": dict(quadros="", recipiente="", rotulos="", ajustar_escala=False, segunda_ancora="", segundo_lado=["À esquerda","À direita","Acima","Abaixo"]),
    "subflow": dict(entradas="", saidas="", externo=False),
    "message": dict(
        titulo="Unisul RPA",
        botoes=["OK / Cancelar", "OK", "Sim / Não", "Sim / Não / Cancelar"],
        nome="",
        frente=False,
        fechar_s=0,
        cancelar=["Interromper", "Continuar"],
    ),
    "input": dict(
        titulo="Unisul RPA",
        entrada=["Texto", "Escolha", "Senha"],
        opcoes="",
        frente=False,
        cancelar=["Interromper", "Continuar"],
        estado="",
    ),
    "fill": dict(
        ref="",
        clicar=True,
        entrada=["Colar", "Digitar", "Definir valor web"],
        final=["Nenhuma", "Tab", "Enter"],
        conferir=False,
        limite=5000,
        tentativas=0,
    ),
    "smart": dict(ref="", ajustar_escala=False, segunda_ancora="", segundo_lado=["À esquerda","À direita","Acima","Abaixo"]),
}
for _t in ("smart", "ocr", "click", "fill"):
    OPCIONAIS.setdefault(_t, {}).update(
        depois=["Nenhuma", "Aparecer", "Desaparecer", "Valor igual", "Mudar valor"],
        verificar_ref="",
        esperado="",
        prazo=5000,
    )


def padrao(v):
    return v[0] if isinstance(v, list) else deepcopy(v)


def modelo(t):
    p = dict(tipo=t)
    if t == "element":
        from unisul.sistema.inteligente import novo_alvo

        p.update(novo_alvo(), tipo=t)
    p.update({k: padrao(v) for k, v in ACOES[t][1].items()})
    p.update({k: [] for k in BLOCOS.get(t, ())})
    return p


def campos(t):
    return {**(ACOES[t][1] if t in ACOES else {}), **OPCIONAIS.get(t, {})}


def validar_campos(p, completo, erro):
    t = p["tipo"]
    for k, v in campos(t).items():
        if k not in p:
            continue
        x = p[k]
        if (
            type(x) != type(padrao(v))
            or (isinstance(v, list) and x not in v)
            or (isinstance(x, str) and len(x) > 4096)
        ):
            erro("Configuração inválida • " + k)
        if type(x) == int and not (
            0 <= x <= 3
            if k == "tentativas"
            else 0 <= x <= 86400
            if k == "fechar_s"
            else 1 <= x <= 600000
        ):
            erro("Número fora do limite • " + k)
        if (
            completo
            and t in ACOES
            and k not in OPCIONAIS.get(t, {})
            and k not in ("sufixo", "seletor", "aba", "modelo_xlsx", "criterio", "entradas", "saidas")
            and not (k == "coluna" and t in ("unique_rows", "merge_rows"))
            and isinstance(x, str)
            and not x.strip()
            and not (
                k == "caminho" and t == "scope" or k == "texto" and t == "check_value"
            )
        ):
            erro("Preencha • " + k)
    if t == "element":
        from unisul.sistema.inteligente import validar_alvo

        validar_alvo(p, completo and p["origem"] == "Desktop")
        alternativas = p.get("alternativas", [])
        if (
            not isinstance(alternativas, list)
            or len(alternativas) > 5
            or (alternativas and p["origem"] not in ("CSS", "XPath"))
        ):
            erro("Use até cinco alternativas para um elemento web.")
        for item in alternativas:
            if (
                not isinstance(item, dict)
                or set(item) != {"origem", "seletor"}
                or item["origem"] not in ("CSS", "XPath")
                or not isinstance(item["seletor"], str)
                or not item["seletor"].strip()
                or len(item["seletor"]) > 4096
            ):
                erro("Seletor alternativo inválido.")
        if completo and (
            (p["origem"] == "Área OCR" and not p["area"])
            or (p["origem"] in ("CSS", "XPath") and not p["seletor"].strip())
        ):
            erro("Indique a área ou o seletor do elemento.")
    if not completo:
        return
    if t == "invoke":
        from unisul.motor.projetos import vinculos
        vinculos(p["entradas"])
        vinculos(p["saidas"])
        if "{{" in p["caminho"] or not p["caminho"].lower().endswith(".json"):
            erro("Escolha um caminho fixo de rotina JSON.")
    if "formula" in p:
        from unisul.motor.expressoes import dependencias

        dependencias(p["formula"])
    if t == "input":
        if p.get("entrada") == "Escolha":
            itens = p.get("opcoes", "")
            if "{{" not in itens:
                from unisul.motor.interacao import opcoes

                opcoes(itens, {})
        estado = p.get("estado", "")
        if estado and (
            not estado.isidentifier()
            or len(estado) > 64
            or estado in ("indice", p["nome"])
        ):
            erro("Use uma variável de estado válida e diferente da resposta.")
    if t in BLOCOS and t != "switch" and not p["passos"]:
        erro("Adicione ações ao bloco.")
    if p.get("depois", "Nenhuma") != "Nenhuma" and not p.get("verificar_ref"):
        erro("Escolha um elemento para a conferência.")
    if t == "fill":
        if (p.get("conferir") or p.get("entrada") == "Definir valor web") and not p.get(
            "ref"
        ):
            erro("Escolha um elemento.")
        if p.get("tentativas") and not (p.get("conferir") and p["substituir"]):
            erro("Para repetir, habilite substituir e conferir.")
    if t == "smart" and p.get("ref") and p.get("busca"):
        erro("Desative a rolagem ao usar uma referência.")


class ErroContexto(ValueError):
    def __init__(self, numero, tipo, mensagem):
        from unisul.motor.fluxo import NOMES

        self.numero = numero
        super().__init__(f"Passo {numero:02} • {NOMES[tipo]} • {mensagem}")


def validar_contexto(passos, elementos, ambiente=None, indice=None):
    """Bloqueia combinações inválidas antes de abrir aplicativos ou escrever."""
    from unisul.motor.logica import RAMOS
    from unisul.sistema.aplicativo import executavel

    if indice is None:
        from itertools import count

        indice = count(1)
    for p in passos:
        numero = next(indice)
        tipo = p["tipo"]
        if tipo.startswith("web_") and ambiente != "browser":
            raise ErroContexto(numero, tipo, "Coloque a ação dentro de Usar navegador.")
        if ambiente and tipo in ("scope", "browser", "window", "app"):
            raise ValueError(
                "Não troque de janela ou navegador dentro de outro bloco de aplicativo."
            )
        if tipo == "scope" and p["caminho"]:
            executavel(p["caminho"])
        if ambiente == "browser" and (
            tipo in ("click", "ocr", "scroll", "key", "select", "exists", "until")
            or (tipo in ("fill", "smart") and not p.get("ref"))
            or (tipo == "wait_element" and not p["target"].get("ref"))
        ):
            dica = (
                "Abra Alvo e preenchimento → Elemento e escolha o campo CSS ou XPath."
                if tipo == "fill"
                else "Dentro de Usar navegador, use alvos CSS ou XPath."
            )
            raise ErroContexto(numero, tipo, dica)
        for k in ("ref", "verificar_ref", "destino_ref"):
            if k == "verificar_ref" and p.get("depois", "Nenhuma") == "Nenhuma":
                continue
            ref = p.get("target", p).get(k)
            if not ref or "{{" in ref:
                continue
            if ref not in elementos:
                raise ErroContexto(numero, tipo, "Elemento não definido • " + ref)
            origem = elementos[ref]["origem"]
            if (origem in ("CSS", "XPath")) != (ambiente == "browser"):
                raise ErroContexto(
                    numero,
                    tipo,
                    f"Confira o ambiente de {ref}. Use CSS ou XPath dentro de Usar navegador e Desktop fora dele.",
                )
            if tipo in ("choose", "table") and origem not in ("CSS", "XPath"):
                raise ValueError("Escolha um elemento web.")
            if (
                origem == "Área OCR"
                and tipo not in ("get_text", "check_value")
                and not (
                    k == "verificar_ref"
                    and p.get("depois") in ("Valor igual", "Mudar valor")
                )
            ):
                raise ValueError("Use uma área OCR apenas para leitura.")
        for ramo in RAMOS.get(tipo, ()):
            validar_contexto(
                p[ramo],
                elementos,
                tipo if tipo in ("scope", "browser") else ambiente,
                indice,
            )
