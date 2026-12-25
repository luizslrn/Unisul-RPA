"""Inspeção somente leitura. O painel só ocupa a tela entre duas ações."""

from PySide6.QtGui import QColor, QIcon, QShortcut
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QDialog,
    QHeaderView,
    QSplitter,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
)
from unisul.sistema.controle import controle
from unisul.studio.edicao import titulo
from unisul.studio.estilo import botao, box, icone, label, linha
from unisul.sistema.inteligente import janela
from unisul.motor.logica import RAMOS, ROTULOS, CAMPOS_ERRO


def valores(escopos):
    # A mesma precedência de Execucao.bloco. Só mostrar o valor efetivamente usado.
    return {
        k: (
            str(v),
            "Erro"
            if origem == "Laço"
            and k in CAMPOS_ERRO
            and all(c in dados for c in CAMPOS_ERRO)
            else origem,
        )
        for origem, dados in zip(("Planilha", "Fluxo", "Laço"), escopos)
        for k, v in dados.items()
    }


def grade(colunas, larguras, flex):
    g = QTreeWidget()
    g.setRootIsDecorated(False)
    g.setHeaderLabels(colunas)
    g.setSelectionMode(QAbstractItemView.NoSelection)
    g.setUniformRowHeights(True)
    g.header().setStretchLastSection(False)
    for i, largura in enumerate(larguras):
        g.setColumnWidth(i, largura)
    g.header().setSectionResizeMode(flex, QHeaderView.Stretch)
    g.setStyleSheet(
        "QTreeWidget{background:white;border:0} QTreeWidget::item{height:31px;padding-left:7px} QTreeWidget::item:hover:!selected{background:transparent} QTreeWidget::item:selected{background:#FCE9EB;color:#B81321}"
    )
    return g


class Depurador(QDialog):
    def __init__(self, editor, job):
        super().__init__(editor)
        self.setWindowTitle("Depuração • Unisul RPA")
        self.job = job
        self.form = editor.form
        self.atual = None
        self.linhas = {}
        self.tipos = {}
        self.setMinimumSize(700, 360)
        tela = editor.screen().availableGeometry()
        self.resize(min(1100, tela.width() - 36), min(610, tela.height() - 80))
        layout = QVBoxLayout(self)
        layout.setSpacing(0)
        layout.setContentsMargins(0, 0, 0, 0)
        topo, b = box(True, (18, 12, 16, 12), 8, "top")
        b.addWidget(label("PAUSA", "step"))
        b.addWidget(linha(True))
        nome = label(editor.nome.text(), "heading")
        nome.setMinimumWidth(0)
        nome.setSizePolicy(
            nome.sizePolicy().Policy.Ignored, nome.sizePolicy().Policy.Preferred
        )
        b.addWidget(nome, 1)
        self.parar_btn = botao("Parar   Esc", None, self.reject, "flat")
        self.proximo = botao("Próximo   F10", None, lambda: self.retomar(True))
        self.continuar = botao(
            "Continuar   F5", "run", lambda: self.retomar(False), "primary"
        )
        for btn in (self.parar_btn, self.proximo, self.continuar):
            btn.setAutoDefault(False)
            b.addWidget(btn)
        for tecla, btn in (("F5", self.continuar), ("F10", self.proximo)):
            QShortcut(tecla, self, activated=btn.click).setAutoRepeat(False)
        layout.addWidget(topo)
        detalhe, l = box(False, (18, 12, 16, 12), 4)
        self.acao = label("", "title", True)
        self.caminho = label("", "hint", True)
        l.addWidget(self.acao)
        l.addWidget(self.caminho)
        layout.addWidget(detalhe)
        split = QSplitter()
        split.setHandleWidth(1)
        split.setChildrenCollapsible(False)
        self.fluxo = grade(["", "Passo", "Ação", "Parâmetros"], [35, 59, 232], 3)
        self.dados = grade(["Variável", "Valor", "Origem"], [130, 160, 96], 1)
        split.addWidget(self.fluxo)
        split.addWidget(self.dados)
        split.setSizes([610, 490])
        layout.addWidget(split, 1)
        rodape, r = box(True, (18, 10, 16, 10), 10, "foot")
        r.addWidget(
            label("Formulário de teste" if self.form else "Execução real", "title")
        )
        r.addWidget(linha(True))
        r.addWidget(
            label(
                "Próximo executa a ação destacada. Continuar segue até a próxima parada ou o fim.",
                "hint",
                True,
            ),
            1,
        )
        layout.addWidget(rodape)

        def montar(bloco, nivel):
            for p in bloco:
                n = len(self.linhas) + 1
                cols = [
                    "●" if n in job.paradas else "",
                    f"{n:02}",
                    "    " * nivel + titulo(p),
                    editor.detalhe(p),
                ]
                item = QTreeWidgetItem(self.fluxo, cols)
                self.linhas[n] = item
                self.tipos[n] = p["tipo"]
                for c in range(4):
                    item.setToolTip(c, cols[c])
                self.pintar(n, False)
                for k in RAMOS.get(p["tipo"], ()):
                    if p[k] and k != "acoes":
                        cab = QTreeWidgetItem(
                            self.fluxo, ["", "", "    " * (nivel + 1) + ROTULOS[k]]
                        )
                        cab.setForeground(2, QColor("#757882"))
                    montar(p[k], nivel + 1)

        montar(editor.passos, 0)
        job.pausa.connect(self.exibir)

    def pintar(self, n, ativo):
        item = self.linhas[n]
        item.setText(0, "●" if not ativo and n in self.job.paradas else "")
        item.setIcon(0, icone("run", "#C81422") if ativo else QIcon())
        item.setSelected(ativo)
        for c, cor in enumerate(("#CD1426", "#656974", "#18191E", "#565962")):
            item.setForeground(c, QColor("#B81321" if ativo else cor))
            item.setBackground(c, QColor("#FCE9EB" if ativo else "#FFFFFF"))
            fonte = item.font(c)
            fonte.setBold(ativo)
            item.setFont(c, fonte)

    def exibir(self, n, prefixo, escopos):
        try:
            self.destino = None if self.form else janela()[:2]
        except Exception:
            self.destino = None
        self.campo = QApplication.focusWidget() if self.form else None
        if self.atual:
            self.pintar(self.atual, False)
        self.atual = n
        self.pintar(n, True)
        item = self.linhas[n]
        self.acao.setText(f"Antes do passo {n:02}   /   {item.text(2).strip()}")
        partes = prefixo.removesuffix(" • ").split(" • ")
        self.caminho.setText(
            "   /   ".join(f"Passo {int(x):02}" if x.isdecimal() else x for x in partes)
            or "Fluxo principal"
        )
        self.dados.clear()
        for nome, (valor, origem) in valores(escopos).items():
            valor = str(valor)
            reg = QTreeWidgetItem(self.dados, [nome, valor, origem])
            reg.setToolTip(0, nome)
            reg.setToolTip(1, valor)
            reg.setForeground(2, QColor("#60636B"))
        if not self.dados.topLevelItemCount():
            QTreeWidgetItem(self.dados, ["", "Sem valores", ""])
        self.show()
        self.raise_()
        self.activateWindow()
        self.fluxo.scrollToItem(item, QAbstractItemView.EnsureVisible)

    def conferir_destino(self):
        if self.form:
            if not self.form.isActiveWindow() or (
                self.campo and QApplication.focusWidget() != self.campo
            ):
                raise RuntimeError("O formulário perdeu o foco ao retomar.")
        elif self.destino is None and self.tipos[self.atual] in ("app", "window"):
            # A própria ação abre ou seleciona o programa de destino.
            return
        elif self.destino is None or janela()[:2] != self.destino:
            raise RuntimeError(
                "Não foi possível recuperar a janela anterior à pausa. Execução interrompida."
            )

    def retomar(self, proximo):
        if not self.isVisible() or not self.job.pausado or self.job.cancelado:
            return
        self.hide()
        try:
            if self.form:
                self.form.raise_()
                self.form.activateWindow()
                if self.campo:
                    self.campo.setFocus()
            elif self.destino:
                controle(self.job.entrada).enviar(self.destino[0], "Ativar")
            self.job.retomar(proximo, self.conferir_destino)
        except Exception as exc:
            self.job.finalizar(False, f"Erro ao recuperar o foco • {exc}")

    def reject(self):
        self.job.cancelado = True
        self.hide()
