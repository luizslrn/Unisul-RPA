"""Navegação, inserção e inspeção do fluxo no estúdio."""

import re
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QShortcut
from PySide6.QtWidgets import (
    QButtonGroup,
    QDialog,
    QInputDialog,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QVBoxLayout,
    QStackedWidget,
    QTreeWidget,
    QTreeWidgetItem,
    QSizePolicy,
)
from unisul.studio.edicao import editar, fechado, posicoes, recolher, titulo
from unisul.studio.estilo import botao, box, icone, label, linha
from unisul.motor.catalogo import ErroContexto
from unisul.motor.fluxo import NOMES, validar
from unisul.dados.celulas import conferir_colunas
from unisul.studio.janelas import tabela
from unisul.motor.logica import RAMOS, ROTULOS, iterar, por_linha
from unisul.sistema.tela import normal

GRUPOS = (
    (
        "Tela e janelas",
        ("app", "window", "wait_element", "until", "exists", "smart", "scroll"),
    ),
    ("Lógica", ("group", "if", "try", "each", "continue", "break", "nfe", "set")),
    ("Tabelas", ("filter_rows", "find_row", "sort_rows", "row_count", "add_row",
                 "remove_row", "unique_rows", "merge_rows")),
    ("Navegador", ("web_scroll", "web_cell", "web_tab", "web_back", "web_ready", "web_upload", "web_download")),
    ("Excel", ("read_range", "write_range", "new_book")),
    ("Células", ("read_cell", "write_cell")),
    ("Entrada e tempo", ("fill", "key", "select", "wait")),
    (
        "Elementos",
        (
            "element",
            "get_text",
            "attribute",
            "check_value",
            "choose",
            "hover",
            "drag",
            "table",
        ),
    ),
    ("Blocos", ("scope", "browser", "subflow", "invoke", "while", "do_until", "switch")),
    ("Dados e interação", ("declare", "expression", "log", "input", "message", "http")),
    (
        "Arquivos",
        (
            "file_exists",
            "list_files",
            "copy_file",
            "move_file",
            "rename_file",
            "xml",
            "pdf",
        ),
    ),
)
TERMOS = {
    "log": "log message logs histórico registrar",
    "input": "input dialog senha escolha",
    "message": "message box mensagem diálogo",
    "smart": "clique inteligente clicar em texto clicar no ponto fixo elemento seletor âncora imagem rdp firefox fuzzy estrito ocr automático windows uia",
    "scroll": "rolar rolagem roda scroll mouse para cima para baixo",
    "until": "ocr esperar",
    "wait_element": "aparecer desaparecer esperar controle imagem estado",
    "exists": "ocr",
    "app": "abrir programa",
    "nfe": "nota fiscal notas planilha xml",
    "each": "planilha repetir loop filtro filtrar registros",
    "continue": "continuar para o próximo item pular linha continue",
    "break": "sair parar laço break",
    "read_cell": "ler planilha excel xlsx csv coluna",
    "write_cell": "escrever atualizar planilha excel xlsx csv coluna gravar",
    "if": "if else condição",
    "try": "try catch tentar novamente repetir falha captura de tela tentativas retry",
    "group": "agrupar organizar grupo pasta sequência",
    "fill": "digitar colar texto",
}


def corresponde(tipo, termo):
    return normal(termo.strip()).replace("-", "") in normal(
        NOMES[tipo] + " " + TERMOS.get(tipo, "")
    ).replace("-", "")


def ferramenta(nome, dica, fn):
    b = botao("", None, fn, "tool", dica)
    b.setIcon(icone(nome))
    b.setFixedSize(30, 30)
    return b


class Inserir(QDialog):
    def __init__(self, editor):
        super().__init__(editor)
        self.setWindowTitle("Inserir ação")
        self.setMinimumWidth(344)
        self.setWindowFlags(Qt.Popup)
        self.setObjectName("popup")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        self.campo = QLineEdit()
        self.campo.setPlaceholderText("Buscar para inserir…")
        self.campo.setAccessibleName("Buscar para inserir")
        self.campo.addAction(icone("search"), QLineEdit.LeadingPosition)
        self.itens = QListWidget()
        self.itens.setFixedHeight(245)
        layout.addWidget(self.campo)
        layout.addWidget(self.itens)
        self.campo.textChanged.connect(self.filtrar)
        self.itens.itemClicked.connect(lambda _: self.confirmar())
        self.filtrar("")
        self.campo.setFocus()

    def filtrar(self, termo):
        self.itens.clear()
        for _, grupo in GRUPOS:
            for tipo in grupo:
                if corresponde(tipo, termo):
                    item = QListWidgetItem(NOMES[tipo], self.itens)
                    item.setData(Qt.UserRole, tipo)
        if self.itens.count():
            self.itens.setCurrentRow(0)
        else:
            vazio = QListWidgetItem("Nenhuma ação encontrada", self.itens)
            vazio.setFlags(Qt.NoItemFlags)

    def confirmar(self):
        if self.itens.currentItem() and self.itens.currentItem().data(Qt.UserRole):
            self.accept()

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Enter, Qt.Key_Return):
            self.confirmar()
        elif e.key() in (Qt.Key_Down, Qt.Key_Up):
            delta = 1 if e.key() == Qt.Key_Down else -1
            self.itens.setCurrentRow(
                max(0, min(self.itens.count() - 1, self.itens.currentRow() + delta))
            )
        else:
            super().keyPressEvent(e)


class Estudio:
    def inserir_rapido(self, bloco, i, origem=None):
        popup = Inserir(self)
        popup.adjustSize()
        origem = origem or self.marcado
        ponto = origem.mapToGlobal(origem.rect().bottomRight())
        geo = self.screen().availableGeometry()
        popup.move(
            max(
                geo.left(), min(ponto.x() - popup.width(), geo.right() - popup.width())
            ),
            max(geo.top(), min(ponto.y(), geo.bottom() - popup.height())),
        )
        if popup.exec():
            self.transferir(popup.itens.currentItem().data(Qt.UserRole), bloco, i)
        popup.deleteLater()

    def focar_valor(self):
        from PySide6.QtWidgets import QComboBox

        self.direita.show()
        self.sincronizar_paineis()
        w = self.direita.widget()
        if w is None:
            return
        candidatos = w.findChildren(QLineEdit)
        candidatos.extend(w.findChildren(QComboBox))
        for campo in candidatos:
            if (
                campo.isVisible()
                and campo.isEnabled()
                and not (isinstance(campo, QLineEdit) and campo.isReadOnly())
            ):
                self.direita.ensureWidgetVisible(campo)
                campo.setFocus()
                if isinstance(campo, QLineEdit):
                    campo.selectAll()
                break

    def renomear_passo(self):
        self.direita.show()
        self.sincronizar_paineis()
        p = self.bloco[self.i]
        if p["tipo"] == "group":
            self.renomear_grupo()
            return
        nome, ok = QInputDialog.getText(
            self,
            "Renomear passo",
            "Nome no fluxo (vazio para restaurar)",
            text=titulo(p),
        )
        if ok:
            nome = nome.strip()
            if len(nome) > 100 or not nome.isprintable():
                self.aviso("Use até 100 caracteres em uma linha.")
                return
            if nome == NOMES[p["tipo"]]:
                nome = ""
            if nome != getattr(p, "apelido", ""):
                editar(self.bloco, self.i).apelido = nome
                self.alterado()
                self.atualizar()
                self.marcado.setFocus()

    def todos_blocos(self, *, simples=False):
        blocos = [
            (b, i)
            for b, i in posicoes(self.passos)
            if not simples or b[i]["tipo"] not in RAMOS
        ]
        if not blocos:
            return
        fechar = not all(fechado(b[i]) for b, i in blocos)
        if fechar and not simples and self.bloco is not self.passos:
            from unisul.motor.logica import destino_valido

            self.i = next(
                i
                for i, p in enumerate(self.passos)
                if not destino_valido(p, self.bloco)
            )
            self.bloco = self.passos
        for b, i in blocos:
            recolher(b, i, fechar)
        self.alterado()
        self.atualizar()

    def seta_painel(self, icone, dica, direita=False):
        def alternar():
            self.alternar_lateral(self.direita if direita else self.navegacao)

        seta = ferramenta(icone, dica, alternar)
        seta.setFixedSize(22, 24)
        return seta

    def montar_navegacao(self, rolagem):
        self.navegacao, l = box(False, (0, 0, 0, 0), 0, "side")
        self.navegacao.setMinimumWidth(217)
        self.navegacao.setMaximumWidth(440)
        abas, a = box(True, (8, 10, 6, 5), 2)
        self.abas_navegacao = QButtonGroup(self)
        for i, t in enumerate(("Ações", "Estrutura", "Projeto")):
            b = botao(t, None, None, "nav")
            b.setCheckable(True)
            self.abas_navegacao.addButton(b, i)
            b.setChecked(i == 0)
            a.addWidget(b, 1)
        self.recolher_acoes = self.seta_painel("left", "Recolher navegação")
        a.addWidget(self.recolher_acoes)
        l.addWidget(abas)
        self.paginas = QStackedWidget()
        l.addWidget(self.paginas, 1)
        self.esquerda = rolagem()
        self.paginas.addWidget(self.esquerda)
        painel, col = box(False, (12, 8, 12, 10), 9)
        self.procurar = QLineEdit()
        self.procurar.setPlaceholderText("Buscar ação, variável ou texto")
        self.procurar.setAccessibleName("Localizar passo")
        self.procurar.setClearButtonEnabled(True)
        self.procurar.addAction(icone("search"), QLineEdit.LeadingPosition)
        col.addWidget(self.procurar)
        self.arvore = QTreeWidget()
        self.arvore.setHeaderHidden(True)
        self.arvore.setIndentation(12)
        self.arvore.setRootIsDecorated(True)
        self.arvore.setExpandsOnDoubleClick(False)
        self.arvore.setUniformRowHeights(True)
        self.arvore.itemClicked.connect(self.ir_ao_item)
        self.arvore.itemActivated.connect(self.ir_ao_item)
        self.procurar.returnPressed.connect(self.ir_ao_item)
        self.procurar.textChanged.connect(self.atualizar_estrutura)
        col.addWidget(self.arvore)
        self.paginas.addWidget(painel)
        self.montar_projeto()
        self.abas_navegacao.idClicked.connect(self.paginas.setCurrentIndex)
        self.paginas.currentChanged.connect(self.atualizar_estrutura)
        QShortcut("Ctrl+J", self, activated=self.buscar_passo)
        QShortcut(
            "Ctrl+Shift+T",
            self,
            activated=lambda: self.inserir_rapido(
                self.bloco, self.i + 1 if self.i >= 0 else len(self.bloco)
            ),
        )

    def buscar_passo(self):
        self.navegacao.show()
        self.sincronizar_paineis()
        self.abas_navegacao.button(1).click()
        self.procurar.setFocus()
        self.procurar.selectAll()

    def ir_ao_item(self, item=None, *_):
        item = item or self.arvore.currentItem()
        if item and item.data(0, Qt.UserRole) is not None:
            b, i = self.destinos_busca[item.data(0, Qt.UserRole)]
            self.escolher(i, b)

    def atualizar_estrutura(self, *_):
        if not hasattr(self, "passos"):
            return
        self.mostrar_projeto()
        simples = [fechado(p) for p in iterar(self.passos) if p["tipo"] not in RAMOS]
        self.compactar.setEnabled(bool(simples))
        self.compactar.setToolTip(
            "Expandir ações simples" if all(simples) else "Compactar ações simples"
        )
        self.compactar.setAccessibleName(self.compactar.toolTip())
        self.menu_compactar.setText(self.compactar.toolTip())
        self.menu_compactar.setEnabled(bool(simples))
        blocos = [fechado(p) for p in iterar(self.passos)]
        self.dobrar.setEnabled(bool(blocos))
        self.dobrar.setIcon(icone("expand" if all(blocos) else "collapse"))
        self.dobrar.setToolTip("Expandir tudo" if all(blocos) else "Recolher tudo")
        self.dobrar.setAccessibleName(self.dobrar.toolTip())
        if self.paginas.currentIndex() != 1:
            return
        self.arvore.clear()
        self.destinos_busca = []
        from unisul.studio.oficina import indice
        termo = normal(self.procurar.text().strip())

        def montar(bloco, pai):
            for i, p in enumerate(bloco):
                num = self.posicoes[id(p)] + 1
                descricao = f"{num:02}   {titulo(p)}"
                legenda = f"{descricao} · {self.detalhe(p)}"
                if termo and termo not in normal(legenda + " " + NOMES[p["tipo"]] + " " + indice(p)):
                    item = pai
                else:
                    item = QTreeWidgetItem(pai, [descricao])
                    item.setToolTip(0, legenda)
                    item.setData(0, Qt.UserRole, len(self.destinos_busca))
                    self.destinos_busca.append((bloco, i))
                    if (not termo and bloco is self.bloco and i == self.i) or (
                        termo and len(self.destinos_busca) == 1
                    ):
                        self.arvore.setCurrentItem(item)
                for k in RAMOS.get(p["tipo"], ()):
                    ramo = (
                        QTreeWidgetItem(item, [ROTULOS[k]])
                        if not termo and k != "acoes" and p[k]
                        else item
                    )
                    montar(p[k], self.arvore if termo else ramo)

        montar(self.passos, self.arvore)
        if not self.destinos_busca:
            QTreeWidgetItem(self.arvore, ["Nenhum passo encontrado"])
        self.arvore.expandAll()
        if self.arvore.currentItem():
            self.arvore.scrollToItem(self.arvore.currentItem())

    def montar_rodape(self, layout):
        barra, b = box(True, (15, 0, 14, 0), 5, "foot")
        self.botoes_saida = []
        for i, nome in enumerate(("Variáveis", "Histórico", "Validação")):
            btn = botao(nome, None, lambda i=i: self.abrir_saida(i), "tab")
            btn.setCheckable(True)
            b.addWidget(btn)
            self.botoes_saida.append(btn)
        b.addSpacing(10)
        b.addWidget(linha(True))
        b.addSpacing(8)
        self.estado = label("Pronto", "green")
        self.estado.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        b.addWidget(self.estado, 1)
        b.addWidget(label("Segure Esc para parar", "sub"))
        b.addSpacing(8)
        b.addWidget(self.controles.manter)
        b.addWidget(linha(True))

        def abrir_robot():
            from PySide6.QtCore import QProcess
            from unisul.caminhos import RAIZ
            from unisul.sistema.identidade import comando_robot

            programa, *args = comando_robot()
            ok, _ = QProcess.startDetached(programa, args, str(RAIZ))
            if not ok:
                self.aviso("Não foi possível abrir o Unisul Robot.")

        self.abrir_robot = botao("Robot", None, abrir_robot, "tab", "Abrir Unisul Robot")
        b.addWidget(self.abrir_robot)
        b.addWidget(self.controles.atualizar)
        self.saida, self.conteudo = box(False, (17, 10, 17, 10), 4, "white")
        self.saida.setMinimumHeight(94)
        self.saida.setMaximumHeight(360)
        self.vertical.addWidget(self.saida)
        self.saida.hide()
        self.vertical.setCollapsible(1, False)
        layout.addWidget(barra)
        self.aba_saida = None
        self.problema = None
        self.validacao = QTimer(self)
        self.validacao.setSingleShot(True)
        self.validacao.timeout.connect(
            lambda: self.exibir_saida(2) if self.aba_saida == 2 else None
        )

    def abrir_saida(self, i):
        if self.aba_saida == i:
            i = None
        self.aba_saida = i
        for n, btn in enumerate(self.botoes_saida):
            btn.setChecked(i == n)
        if i != 2:
            self.marcar_problema(None)
        if i is None:
            self.saida.hide()
            return
        abrir = self.saida.isHidden()
        self.saida.show()
        if abrir:
            h = self.vertical.height()
            altura = min(95 if i == 2 else 188, h // 4)
            self.vertical.setSizes([h - altura, altura])
        self.exibir_saida(i)

    def exibir_saida(self, i):
        while self.conteudo.count():
            w = self.conteudo.takeAt(0).widget()
            w.hide()
            w.deleteLater()
        if i == 0:
            w = (
                tabela(
                    [
                        {
                            "Variável": k,
                            "Tipo": type(v).__name__,
                            "Valor": str(v),
                            "Escopo": "Registro atual"
                            if not por_linha(self.passos) and self.dados
                            else "Fluxo",
                        }
                        for k, v in self.resultados.items()
                    ]
                )
                if self.resultados
                else label("As variáveis aparecem aqui após a execução.", "hint")
            )
        elif i == 1:
            from unisul.studio.historico import PainelHistorico

            w = PainelHistorico(self)
        else:
            w = self.verificar_fluxo()
        self.conteudo.addWidget(w)

    def marcar_problema(self, passo):
        self.problema = passo
        for card in getattr(self, "cards", []):
            card.update()

    def ir_ao_problema(self):
        for b, i in posicoes(self.passos):
            if b[i] is self.problema:
                self.escolher(i, b)
                return

    def verificar_fluxo(self):
        # Valida a configuração sem acessar o aplicativo nem enviar entradas.
        self.marcar_problema(None)
        try:
            filtrado = any(getattr(x, "desativado", False) for x in iterar(self.passos))
            passos = self.selecao_execucao(None)
            if self.demo.isChecked():
                from unisul.dados.operacoes import ARQUIVOS
                from unisul.sistema.rolagem import ACOES

                for n, p in enumerate(iterar(passos), 1):
                    if p["tipo"] == "click" and p["ponto"] is None:
                        p["ponto"] = [1, 1]
                    if (
                        p["tipo"]
                        in (
                            "app",
                            "window",
                            "nfe",
                            "scroll",
                            "scope",
                            "browser",
                            "drag",
                            "http",
                            *ARQUIVOS,
                        )
                        or p.get("busca", {}).get("acao") == ACOES[2]
                    ):
                        if not filtrado:
                            self.marcar_problema(list(iterar(self.passos))[n - 1])
                        raise ValueError(
                            f"Passo {n:02} • O formulário de teste não permite esta ação. Desative o modo de teste."
                        )
            validar(passos)
            conferir_colunas(passos, self.dados)
            if por_linha(passos) and not self.dados:
                raise ValueError("Importe uma planilha para acessar os dados.")
            return label(
                "Configuração válida. A presença dos elementos será verificada na execução.",
                "hint",
                True,
            )
        except ValueError as exc:
            msg = str(exc)
            if isinstance(exc, ErroContexto) and not filtrado:
                self.marcar_problema(list(iterar(self.passos))[exc.numero - 1])
        area, l = box(True, (6, 0, 6, 0), 12)
        m = re.match(r"Passo ([0-9a-z_.]+) •", msg)
        if m and self.problema is None and not filtrado:
            caminho = m[1].split(".")
            b = self.passos
            for n in range(0, len(caminho) - 1, 2):
                b = b[int(caminho[n]) - 1][caminho[n + 1]]
            self.marcar_problema(b[int(caminho[-1]) - 1])
        if self.problema is not None:
            numero = self.posicoes[id(self.problema)] + 1
            l.addWidget(label(f"Passo {numero:02}", "step"), 0, Qt.AlignVCenter)
            msg = msg.partition(" • ")[-1]
        l.addWidget(label(msg, "title", True), 1)
        if self.problema is not None:
            l.addWidget(botao("Ir ao passo", None, self.ir_ao_problema, "accent"))
        return area

    def marcar_edicao(self):
        self.situacoes = {}
        self.sujo = True
        self.pendencia.start(1800)
        self.rotulo_aba()
        self.setWindowModified(True)
        self.estado.setStyleSheet("")
        self.estado.setText("Alterações não salvas")
        if self.aba_saida == 2:
            self.problema = None
            self.validacao.start(150)

    def configurar_edicao(self, barra):
        self.voltar_edicao = ferramenta(
            "undo", "Desfazer (Ctrl+Z)", lambda: self.historico_edicao.navegar()
        )
        self.refazer = ferramenta(
            "redo", "Refazer (Ctrl+Y)", lambda: self.historico_edicao.navegar(True)
        )
        barra.addWidget(self.voltar_edicao)
        barra.addWidget(self.refazer)
        QShortcut("Ctrl+Z", self, activated=self.voltar_edicao.click)
        QShortcut("Ctrl+Y", self, activated=self.refazer.click)
        QShortcut("Ctrl+Shift+Z", self, activated=self.refazer.click)
