"""Exploração local da página e dos controles visíveis da janela ativa."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QLineEdit,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QHeaderView,
)
from unisul.studio.estilo import label


class Explorador(QDialog):
    def __init__(self, pai, itens, desktop=False):
        super().__init__(pai)
        self.setWindowTitle("Explorador de elementos")
        self.resize(800, 540)
        self.itens = itens
        self.selecionado = None
        l = QVBoxLayout(self)
        l.addWidget(
            label("Controles por tipo" if desktop else "Estrutura da página", "heading")
        )
        self.busca = QLineEdit()
        self.busca.setPlaceholderText("Filtrar por nome, tipo ou identificador")
        l.addWidget(self.busca)
        self.arvore = QTreeWidget()
        self.arvore.setHeaderLabels(
            ["Componente", "Nome", "ID" if desktop else "Contexto"]
        )
        self.arvore.header().setSectionResizeMode(1, QHeaderView.Stretch)
        self.arvore.setColumnWidth(0, 265)
        self.arvore.setColumnWidth(2, 155)
        self.arvore.setUniformRowHeights(True)
        l.addWidget(self.arvore)
        self.dica = label(
            "Selecione um controle e teste o resultado antes de executar.", "hint", True
        )
        self.dica.setTextFormat(Qt.PlainText)
        l.addWidget(self.dica)
        botoes = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        self.aplicar = botoes.button(QDialogButtonBox.Ok)
        self.aplicar.setText("Usar elemento")
        self.aplicar.setEnabled(False)
        botoes.button(QDialogButtonBox.Cancel).setText("Cancelar")
        botoes.rejected.connect(self.reject)
        botoes.accepted.connect(self.accept)
        l.addWidget(botoes)
        nos, grupos = [], {}
        for i, item in enumerate(itens):
            if desktop:
                tipo = item["papel"]
                if tipo not in grupos:
                    grupos[tipo] = QTreeWidgetItem(self.arvore, [tipo])
                pai = grupos[tipo]
                campos = [tipo, item["texto"], item["identificador"]]
                ok = item["ativo"] and any(campos[1:])
            else:
                pai = nos[item["pai"]] if item["pai"] >= 0 else self.arvore
                contexto = (
                    "Shadow DOM"
                    if item["sombra"]
                    else "iframe"
                    if item["quadros"]
                    else ""
                )
                campos = [item["tag"], item["nome"], contexto]
                ok = len(item["css"]) <= 4096 and len(item["quadros"]) <= 4096
            no = QTreeWidgetItem(pai, campos)
            nos.append(no)
            no.setData(0, Qt.UserRole, i)
            if not ok:
                no.setDisabled(True)

        def selecionar(no, *_):
            i = no.data(0, Qt.UserRole) if no else None
            self.selecionado = itens[i] if i is not None else None
            self.aplicar.setEnabled(i is not None)
            if i is None:
                return
            x = itens[i]
            if desktop:
                self.dica.setText("Posição e tamanho • " + str(x["caixa"]))
            else:
                alerta = (
                    "Depende da posição. Prefira um identificador estável. "
                    if x["posicional"]
                    else ""
                )
                self.dica.setText(
                    alerta
                    + (x["quadros"] + "  ›  " if x["quadros"] else "")
                    + x["css"][:230]
                )

        def filtrar(termo):
            self.arvore.setCurrentItem(None)
            for no in reversed(nos):
                visivel = (
                    termo.casefold()
                    in " ".join(no.text(k) for k in range(3)).casefold()
                )
                no.setHidden(
                    not visivel
                    and all(no.child(i).isHidden() for i in range(no.childCount()))
                )
            if termo:
                self.arvore.expandAll()
            else:
                self.arvore.expandToDepth(2)

        self.arvore.currentItemChanged.connect(selecionar)
        self.busca.textChanged.connect(filtrar)
        self.arvore.expandToDepth(2)
