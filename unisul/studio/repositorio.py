"""Gerenciador do fluxo ativo. As definições continuam editáveis no Studio."""

from collections import defaultdict
from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap, QImage
from PySide6.QtWidgets import (
    QDialog,
    QLineEdit,
    QComboBox,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QHBoxLayout,
    QPushButton,
    QWidget,
    QListWidget,
    QHeaderView,
    QSizePolicy,
)
from unisul.motor.fluxo import novo
from unisul.motor.catalogo import campos
from unisul.studio.edicao import PassoVisual, titulo
from unisul.studio.elementos import (
    WEB,
    PAPEIS,
    definicoes,
    vinculos,
    organizar,
    disponivel,
    posicao,
    pode_excluir,
)
from unisul.studio.estilo import botao, label, linha, icone
from unisul.studio.inspetor import abrir, navegador_dono
from unisul.sistema.inteligente import decodificar, perfil_atual


def faixa(layout):
    l = QHBoxLayout()
    l.setSpacing(8)
    layout.addLayout(l)
    return l


def campo(texto):
    w = QLineEdit()
    w.setAccessibleName(texto)
    w.setClearButtonEnabled(True)
    return w


def pasta(p):
    return getattr(p, "aplicacao", ""), getattr(p, "tela", "")


def descricao(p):
    if p["origem"] in WEB:
        return p["seletor"] or "Seletor pendente"
    if p["origem"] == "Área OCR":
        return " × ".join(map(str, p["area"])) if p["area"] else "Área pendente"
    return "  ·  ".join(
        filter(None, [p["aplicativo"], p["papel"], p["texto"], p["identificador"]])
    ) or ("Recorte" if p["imagem"] else "Controle pendente")


def vincular(e, acao, el):
    """Vincula ao alvo principal sem mudar a seleção do editor."""
    web = el["origem"] in WEB
    if web != bool(navegador_dono(e.passos, acao)):
        e.aviso(
            "Use CSS ou XPath dentro de Usar navegador e Desktop ou Área OCR fora dele."
        )
        return False
    t = acao["tipo"]
    if el["origem"] == "Área OCR" and t not in ("get_text", "check_value"):
        e.aviso("Uma área OCR serve apenas para leitura ou conferência de valor.")
        return False
    if t in ("choose", "table") and not web:
        e.aviso("Esta ação exige um elemento web.")
        return False
    espera = t == "wait_element"
    atual = acao["target"] if espera else acao
    if atual.get("ref") == el["nome"]:
        return True
    if (
        atual.get("ref") or (espera and atual) or acao.get("busca")
    ) and not e.confirmar(
        "Vincular elemento",
        "Substituir o alvo atual e remover a rolagem específica deste passo, se houver?",
    ):
        return False
    if espera:
        acao["target"] = {"ref": el["nome"]}
    else:
        acao["ref"] = el["nome"]
        acao.pop("busca", None)
        if t == "fill" and web:
            acao["entrada"] = "Definir valor web"
    e.alterado()
    e.atualizar()
    return True


class Identidade(QDialog):
    def __init__(self, pai, editor, el=None, grupo=("", "")):
        super().__init__(pai)
        self.editor = editor
        self.el = el
        self.setWindowTitle("Organizar elemento" if el is not None else "Novo elemento")
        self.setMinimumWidth(410)
        l = QVBoxLayout(self)
        l.setContentsMargins(22, 20, 22, 20)
        l.setSpacing(9)
        lista = definicoes(editor.passos)
        self.nome = campo("Nome do elemento")
        self.nome.setMaxLength(max(64, len(el["nome"])) if el else 64)
        self.nome.setText(
            el["nome"] if el else disponivel("campo", {p["nome"] for p in lista})
        )
        l.addWidget(label("Nome do elemento", "title"))
        l.addWidget(self.nome)
        self.origem = QComboBox()
        if el is None:
            l.addWidget(label("Localizar por", "title"))
            self.origem.addItems(campos("element")["origem"])
            l.addWidget(self.origem)
        else:
            grupo = pasta(el)
        self.grupos = []
        for n, t in enumerate(("Aplicação", "Tela")):
            w = QComboBox()
            w.setEditable(True)
            w.addItems(sorted({pasta(x)[n] for x in lista if pasta(x)[n]}))
            w.setAccessibleName(t)
            w.lineEdit().setMaxLength(100)
            w.lineEdit().setPlaceholderText("Opcional")
            w.setCurrentText(grupo[n])
            self.grupos.append(w)
            l.addWidget(label(t, "title"))
            l.addWidget(w)
        self.aviso = label(
            "O nome é compartilhado por todas as ações deste fluxo."
            if el
            else "Configure o alvo nas propriedades após criar o elemento.",
            "hint",
            True,
        )
        l.addWidget(self.aviso)
        rodape = faixa(l)
        rodape.addStretch()
        rodape.addWidget(botao("Cancelar", None, self.reject, "flat"))
        salvar = botao(
            "Salvar" if el else "Criar elemento", None, self.salvar, "primary"
        )
        salvar.setDefault(True)
        rodape.addWidget(salvar)
        self.indicar = False
        if el is None:
            self.capturar = botao(
                "Criar e indicar", None, self.criar_indicando, "accent"
            )
            self.capturar.setAutoDefault(False)
            rodape.insertWidget(2, self.capturar)
        self.nome.selectAll()
        self.nome.setFocus()

    def criar_indicando(self):
        self.indicar = True
        self.salvar()
        if not self.result():
            self.indicar = False

    def salvar(self):
        e = self.editor
        nome = self.nome.text().strip()
        grupos = [w.currentText() for w in self.grupos]
        try:
            if self.el is None:
                p = PassoVisual(novo("element"))
                p.update(nome="", origem=self.origem.currentText())
                self.resultado = organizar([*e.passos, p], p, nome, *grupos)
                if not e.transferir(p, e.passos, len(e.passos)):
                    return
            else:
                if nome != self.el["nome"] and any(
                    "{{" in u.nome for u in vinculos(e.passos)
                ):
                    if not e.confirmar(
                        "Renomear elemento",
                        "As referências literais serão atualizadas. Há referências por variável que exigem revisão manual. Continuar?",
                    ):
                        return
                self.resultado = organizar(e.passos, self.el, nome, *grupos)
                e.alterado()
                e.atualizar()
        except ValueError as exc:
            self.aviso.setText(str(exc))
            return
        self.accept()


class Repositorio(QDialog):
    def __init__(self, editor):
        super().__init__(editor)
        self.editor = editor
        self.acao = (
            editor.bloco[editor.i]
            if editor.i >= 0 and len(editor.selecao) == 1
            else None
        )
        self.destino = None
        self.el = None
        self.setWindowTitle("Unisul RPA • Elementos e seletores")
        self.resize(946, 586)
        self.setMinimumSize(810, 490)
        l = QVBoxLayout(self)
        l.setContentsMargins(22, 16, 22, 16)
        l.setSpacing(12)
        cab = faixa(l)
        cab.addWidget(label("Elementos e seletores", "heading"))
        self.conta = label("", "sub")
        cab.addWidget(self.conta)
        cab.addStretch()
        cab.addWidget(botao("Novo elemento", None, self.criar, "primary"))
        l.addWidget(linha())
        corpo = faixa(l)
        corpo.setSpacing(20)
        esquerda = QVBoxLayout()
        corpo.addLayout(esquerda, 4)
        self.busca = campo("Pesquisar elementos")
        self.busca.setPlaceholderText("Buscar por nome, aplicação, tela ou seletor")
        self.busca.addAction(icone("search"), QLineEdit.LeadingPosition)
        esquerda.addWidget(self.busca)
        self.arvore = QTreeWidget()
        self.arvore.setAccessibleName("Elementos do fluxo")
        self.arvore.setColumnCount(2)
        self.arvore.setHeaderLabels(["Aplicação e tela", "Usos"])
        self.arvore.header().setStretchLastSection(False)
        self.arvore.header().setSectionResizeMode(0, QHeaderView.Stretch)
        self.arvore.setColumnWidth(1, 54)
        self.arvore.setIndentation(14)
        self.arvore.setStyleSheet(
            "QTreeWidget {border:1px solid #dedfe2} QHeaderView::section {background:#f5f5f6;border:0;padding:7px;color:#606067}"
        )
        esquerda.addWidget(self.arvore, 1)
        self.rodape = label("", "hint", True)
        esquerda.addWidget(self.rodape)
        self.ficha = QWidget()
        corpo.addWidget(self.ficha, 5)
        detalhe = QVBoxLayout(self.ficha)
        detalhe.setContentsMargins(0, 0, 0, 0)
        detalhe.setSpacing(9)
        top = faixa(detalhe)
        self.nome = label("", "heading")
        self.nome.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        top.addWidget(self.nome, 1)
        top.addWidget(
            botao(
                "Renomear e organizar",
                None,
                self.organizar,
                "flat",
                "Renomear ou alterar a aplicação e a tela",
            )
        )
        top.addWidget(botao("Excluir", None, self.excluir, "flat"))
        self.metodo = label("", "step")
        detalhe.addWidget(self.metodo)
        self.valor = campo("Descrição do seletor")
        self.valor.setClearButtonEnabled(False)
        self.valor.setReadOnly(True)
        detalhe.addWidget(self.valor)
        self.imagem = label("")
        self.imagem.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        detalhe.addWidget(self.imagem)
        botoes = faixa(detalhe)
        self.config = botao("Editar alvo", None, lambda: self.ir("editar"))
        self.teste = botao("Testar", None, lambda: self.ir("testar"), "accent")
        botoes.addWidget(self.config)
        botoes.addWidget(self.teste)
        botoes.addStretch()
        detalhe.addWidget(linha())
        detalhe.addWidget(label("USOS NO FLUXO", "section"))
        self.lista = QListWidget()
        self.lista.setAccessibleName("Ir para a ação vinculada")
        self.lista.setStyleSheet("QListWidget {border:1px solid #dedfe2}")
        self.lista.itemActivated.connect(self.visitar)
        detalhe.addWidget(self.lista, 1)
        self.dica = label("", "hint", True)
        detalhe.addWidget(self.dica)
        self.vazio = label("", "hint", True)
        self.vazio.setAlignment(Qt.AlignCenter)
        corpo.addWidget(self.vazio, 5)
        l.addWidget(linha())
        baixo = faixa(l)
        self.vincular = botao("Vincular à ação", None, self.associar, "accent")
        if self.acao and (
            "ref" in campos(self.acao["tipo"]) or self.acao["tipo"] == "wait_element"
        ):
            self.vincular.setText(
                f"Vincular ao passo {editor.posicoes[id(self.acao)] + 1:02}"
            )
            baixo.addWidget(self.vincular)
        baixo.addStretch()
        baixo.addWidget(botao("Fechar", None, self.reject))
        for w in self.findChildren(QPushButton):
            w.setAutoDefault(False)
        self.busca.textChanged.connect(self.atualizar)
        self.arvore.currentItemChanged.connect(self.selecionar)
        self.arvore.itemActivated.connect(lambda *_: self.ir("editar"))
        self.atualizar()
        self.busca.setFocus()

    def atualizar(self, *_, alvo=None):
        self.arvore.clear()
        self.elementos = definicoes(self.editor.passos)
        self.usos = defaultdict(list)
        dinamicos = 0
        for u in vinculos(self.editor.passos):
            self.usos[u.nome].append(u)
            dinamicos += int("{{" in u.nome)
        self.rodape.setText(
            f"{dinamicos} referência(s) por variável fora da contagem."
            if dinamicos
            else "A organização vale para o fluxo aberto."
        )
        busca = self.busca.text().strip().casefold()
        grupos = {}
        inicial = None
        total = 0
        atual = self.acao or {}
        preferido = atual.get("target", atual).get("ref")

        def grupo(chave, pai, texto):
            if chave not in grupos:
                g = QTreeWidgetItem(pai, [texto])
                g.setFlags(g.flags() & ~Qt.ItemIsSelectable)
                grupos[chave] = g
            return grupos[chave]

        for i, p in sorted(
            enumerate(self.elementos),
            key=lambda par: (*pasta(par[1]), par[1]["nome"].casefold()),
        ):
            app, tela = pasta(p)
            criterios = (
                app,
                tela,
                p["nome"],
                descricao(p),
                p["origem"],
                *(a["seletor"] for a in p.get("alternativas", [])),
            )
            if busca not in " ".join(criterios).casefold():
                continue
            a = grupo((app,), self.arvore, app or "Sem aplicação")
            b = grupo((app, tela), a, tela or "Sem tela")
            item = QTreeWidgetItem(
                b, [p["nome"] or "(sem nome)", str(len(self.usos[p["nome"]]))]
            )
            item.setTextAlignment(1, Qt.AlignCenter)
            item.setToolTip(0, p["nome"] + " • " + p["origem"])
            item.setData(0, Qt.UserRole, i)
            total += 1
            if (
                inicial is None
                or p is alvo
                or (alvo is None and (p is atual or p["nome"] == preferido))
            ):
                inicial = item
        self.conta.setText(f"{total} de {len(self.elementos)}")
        self.arvore.expandAll()
        self.arvore.setCurrentItem(inicial)
        if inicial is None:
            self.selecionar(None)

    def selecionar(self, item, *_):
        i = item.data(0, Qt.UserRole) if item else None
        self.el = p = self.elementos[i] if i is not None else None
        self.ficha.setVisible(p is not None)
        self.vincular.setEnabled(p is not None)
        self.vazio.setVisible(p is None)
        if p is None:
            self.vazio.setText(
                "Nenhum resultado para esta busca."
                if self.busca.text()
                else "Crie um elemento para reutilizá-lo nas ações do fluxo."
            )
            return
        self.nome.setText(p["nome"])
        self.nome.setToolTip(p["nome"])
        web = p["origem"] in WEB
        metodo = p["origem"]
        if web:
            n = len(p.get("alternativas", []))
            metodo += "  ·  " + ("1 alternativa" if n == 1 else f"{n} alternativas")
        elif metodo == "Desktop":
            metodo += "  ·  " + perfil_atual(p)
        self.metodo.setText(metodo)
        self.valor.setText(descricao(p))
        self.valor.setCursorPosition(0)
        self.imagem.clear()
        self.imagem.setVisible(bool(p["imagem"]))
        if p["imagem"]:
            w, h, dados = decodificar(p["imagem"])
            img = QImage(dados, w, h, QImage.Format_RGB32)
            self.imagem.setPixmap(
                QPixmap.fromImage(img).scaled(
                    min(w, 330), min(h, 76), Qt.KeepAspectRatio, Qt.SmoothTransformation
                )
            )
        self.teste.setText(
            "Inspetor web"
            if web
            else "Redefinir área"
            if p["origem"] == "Área OCR"
            else "Testar sem clicar"
        )
        self.lista.clear()
        self.links = self.usos[p["nome"]]
        for u in self.links:
            self.lista.addItem(
                f"{u.numero:02}    {titulo(u.passo)}    ·    {PAPEIS[u.campo]}"
            )
        self.dica.setText(
            "Dê dois cliques em um uso para ir ao passo."
            if self.links
            else "Nenhuma referência direta neste fluxo."
        )

    def visitar(self, item):
        self.destino = (self.links[self.lista.row(item)].passo, "editar")
        self.accept()

    def ir(self, modo):
        if self.el is not None:
            self.destino = (self.el, modo)
            self.accept()

    def criar(self):
        d = Identidade(self, self.editor, grupo=pasta(self.el))
        if d.exec():
            self.destino = (d.resultado, "indicar" if d.indicar else "editar")
            self.accept()

    def organizar(self):
        d = Identidade(self, self.editor, self.el)
        if d.exec():
            if self.acao is self.el:
                self.acao = d.resultado
            self.busca.clear()
            self.atualizar(alvo=d.resultado)

    def excluir(self):
        e = self.editor
        if not pode_excluir(e, [self.el]) or not e.confirmar(
            "Excluir elemento", "Excluir " + self.el["nome"] + " do fluxo?"
        ):
            return
        b, i = posicao(e.passos, self.el)
        b.pop(i)
        e.bloco, e.i = b, min(i, len(b) - 1)
        e.revelar_destino()
        e.alterado()
        e.atualizar()
        self.accept()

    def associar(self):
        if self.el and vincular(self.editor, self.acao, self.el):
            self.accept()


def gerenciar(editor):
    if editor.ocupado:
        return
    painel = Repositorio(editor)
    painel.exec()
    destino = painel.destino
    painel.deleteLater()
    if not destino:
        return
    p, modo = destino
    b, i = posicao(editor.passos, p)
    editor.escolher(i, b)
    if modo in ("testar", "indicar"):
        if p["origem"] in WEB:
            abrir(editor, b[i])
        elif p["origem"] == "Área OCR":
            editor.selecionar("area")
        elif modo == "indicar":
            editor.indicar_controle()
        else:
            editor.testar_inteligente()
