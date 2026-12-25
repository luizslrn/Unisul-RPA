"""Propriedades da roda do mouse e da busca opcional do Clique."""

from PySide6.QtWidgets import QDoubleSpinBox, QSpinBox

from unisul.studio.estilo import botao, label
from unisul.sistema.rolagem import ACOES, DIRECOES, POSICOES, nova_busca


def configurar_rolagem(editor, layout, passo, combo):
    busca = passo["tipo"] != "scroll"

    def atualizar(chave, valor, reabrir=False):
        if busca:
            editor.atualizar_campo("busca", dict(passo["busca"], **{chave: valor}))
        else:
            editor.atualizar_campo(chave, valor)
        if reabrir:
            editor.propriedades()

    def numero(titulo, chave, minimo, maximo, sufixo=""):
        w = QDoubleSpinBox() if sufixo else QSpinBox()
        w.setAccessibleName(titulo)
        w.setRange(minimo, maximo)
        if sufixo:
            w.setSingleStep(0.1)
            w.setSuffix(sufixo)
        w.setValue(c[chave])
        w.valueChanged.connect(lambda v: atualizar(chave, v))
        layout.addWidget(label(titulo, "title"))
        layout.addWidget(w)

    if busca:
        c = passo.get("busca")

        def acao(i):
            if i == 0:
                passo.pop("busca", None)
                editor.alterado()
                editor.atualizar()
            else:
                editor.atualizar_campo(
                    "busca", dict(passo.get("busca") or nova_busca(), acao=ACOES[i])
                )
                editor.propriedades()

        combo("Se não encontrar", ACOES, ACOES.index(c["acao"]) if c else 0, acao)
        if not c:
            return
        numero("Tempo limite", "limite", 1, 120, " s")
        numero("Pausa entre buscas", "intervalo", 0.1, 5, " s")
        if c["acao"] == ACOES[1]:
            return
    else:
        c = passo
        numero("Movimentos da roda", "quantidade", 1, 100)
        numero("Intervalo entre movimentos", "intervalo", 0.1, 5, " s")

    combo(
        "Direção",
        DIRECOES if busca else DIRECOES[:2],
        DIRECOES.index(c["direcao"]),
        lambda i: atualizar("direcao", DIRECOES[i], busca),
    )
    if c["direcao"] == DIRECOES[2]:
        layout.addWidget(
            label(
                "Procura para baixo e depois para cima. Se souber onde está o alvo, escolha a direção.",
                "hint",
                True,
            )
        )
    combo(
        "Onde rolar",
        POSICOES,
        POSICOES.index(c["onde"]),
        lambda i: atualizar("onde", POSICOES[i], True),
    )
    if c["onde"] == POSICOES[2]:
        if c["ponto"] is not None:
            layout.addWidget(label("X %d   ·   Y %d px" % tuple(c["ponto"]), "hint"))
        layout.addWidget(
            botao(
                "Indicar onde rolar",
                None,
                lambda: editor.selecionar("onde_rolar"),
                "accent",
            )
        )
        dica = "Você terá 3 segundos para abrir a lista. Marque um ponto dentro dela. O robô move o ponteiro até ali sem clicar."
    elif c["onde"] == POSICOES[1]:
        dica = "Usa a posição do ponteiro no início da rolagem. Deixe-o sobre a lista."
    else:
        dica = (
            "Usa o centro da área de busca ou da janela ativa."
            if busca
            else "Usa o centro da parte visível da janela ativa."
        )
    layout.addWidget(label(dica, "hint", True))
    if busca:
        layout.addWidget(
            label(
                "Testar sem clicar verifica só o que está visível. A rolagem ocorre ao executar.",
                "hint",
                True,
            )
        )


def registrar_ponto(editor, ponto):
    passo = editor.bloco[editor.i]
    if passo["tipo"] == "scroll":
        editor.atualizar_campo("ponto", ponto)
    else:
        editor.atualizar_campo("busca", dict(passo["busca"], ponto=ponto))
    editor.propriedades()
