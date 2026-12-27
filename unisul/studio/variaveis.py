"""Inventário de variáveis do fluxo, sem exibir valores de execução."""
from PySide6.QtWidgets import QDialog, QVBoxLayout, QTreeWidget, QTreeWidgetItem, QLineEdit
from unisul.motor.logica import RAMOS
from unisul.motor.expressoes import dependencias
from unisul.studio.estilo import botao, label


def validar_formula(texto, conhecidos):
    try:
        ausentes = dependencias(texto) - conhecidos
    except ValueError as exc:
        return str(exc)
    if ausentes:
        return "Confira variáveis ou colunas • " + ", ".join(sorted(ausentes))
    return "Sintaxe válida"


def mostrar_variaveis(editor):
    janela = QDialog(editor)
    janela.setWindowTitle("Variáveis e escopos")
    janela.resize(730, 430)
    layout = QVBoxLayout(janela)
    busca = QLineEdit()
    busca.setPlaceholderText("Buscar variável ou atividade")
    layout.addWidget(busca)
    arvore = QTreeWidget()
    arvore.setHeaderLabels(["Variável", "Tipo", "Escopo", "Atividade"])
    arvore.setRootIsDecorated(False)
    layout.addWidget(arvore)
    destinos = []
    from unisul.motor.fluxo import NOMES

    def percorrer(bloco, pai="Fluxo"):
        for i, p in enumerate(bloco):
            tipo = p["tipo"]
            nome = p.get("nome")
            if nome and tipo != "element":
                local = tipo == "each" or p.get("escopo") == "Bloco"
                item = QTreeWidgetItem(arvore, [nome, p.get("formato", "Automático"),
                    pai if local else "Fluxo", NOMES[tipo]])
                destinos.append((item, bloco, i))
            for chave in RAMOS.get(tipo, ()):
                percorrer(p[chave], NOMES[tipo] + " · " + chave)

    percorrer(editor.passos)
    for col in range(3):
        arvore.resizeColumnToContents(col)

    def filtrar(s):
        for item, _, _ in destinos:
            item.setHidden(s.casefold() not in (item.text(0) + " " + item.text(3)).casefold())

    def abrir(*_):
        for item, bloco, i in destinos:
            if item is arvore.currentItem():
                janela.accept()
                editor.escolher(i, bloco)
                return

    busca.textChanged.connect(filtrar)
    arvore.itemActivated.connect(abrir)
    layout.addWidget(label("Selecione uma variável para editar a ação que a define.", "hint"))
    layout.addWidget(botao("Abrir nas propriedades", None, abrir, "accent"))
    janela.exec()
