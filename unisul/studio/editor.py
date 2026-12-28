import copy
from hashlib import sha256
import json
import os
import sys
from pathlib import Path

from PySide6.QtCore import QPoint, Qt, QTimer, QRectF, QSaveFile, QIODevice
from PySide6.QtGui import QColor, QPainter, QPen, QPixmap, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QDoubleSpinBox,
    QFileDialog,
    QFrame,
    QLineEdit,
    QMainWindow,
    QMenu,
    QMessageBox,
    QScrollArea,
    QSpinBox,
    QSplitter,
    QToolButton,
    QVBoxLayout,
)

from unisul.studio.diagrama import base as base_cartao, limites, BORDA, ACENTO, mais
from unisul.studio.execucao import ControlesExecucao
from unisul.sistema.versoes import ATUAL
from unisul.caminhos import EXEMPLOS, LABORATORIO
from unisul.studio.edicao import (
    HistoricoEdicao,
    aplicar_preferencias,
    preferencias,
    paradas,
    titulo as titulo_passo,
    fechado,
)
from unisul.studio.estudio import Estudio, ferramenta, GRUPOS, corresponde
from unisul.sistema.aplicativo import abrir_programa, executavel
from unisul.studio.blocos import Acao, Arvore, Destino, Origem
from unisul.studio.estilo import (
    tema_claro,
    Alternador,
    botao,
    box,
    icone,
    label,
    linha as divisoria,
    menu,
)
from unisul.motor.executar import OCR, Execucao
from unisul.studio.depurador import Depurador
from unisul.motor.fluxo import NOMES, TECLAS, expandir, ler, novo, validar
from unisul.studio.janelas import Formulario, Seletor, tabela
from unisul.motor.contrato import serializar, desserializar
from unisul.dados.celulas import Tabela
from unisul.motor.logica import (
    CELULAS,
    NOVOS,
    RAMOS,
    altura,
    iterar,
    por_linha,
    titulo_grupo,
)
from unisul.studio.propriedades import Propriedades, detalhe_novo
from unisul.sistema.inteligente import recorte, PERFIS
from unisul.studio.painel_rolagem import configurar_rolagem, registrar_ponto
from unisul.studio.painel_inteligente import PainelInteligente, METODOS, metodo_atual
from unisul.sistema.tela import captura, confirmar_nota, detectar, reconhecer

EXEMPLO = EXEMPLOS / "contatos.csv"


def rolagem():
    a = QScrollArea()
    a.setWidgetResizable(True)
    a.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    a.viewport().setAutoFillBackground(False)
    a.setMinimumWidth(0)
    return a


def curto(s, n=34):
    return s if len(s) <= n else s[: n - 1] + "…"


def resumo(p):
    t = p["tipo"]
    if t in NOVOS:
        return detalhe_novo(p)
    if t == "app":
        if not p["caminho"]:
            return "Escolha um programa"
        arquivo = Path(p["caminho"]).name
        return (
            curto(arquivo, 21)
            + "   ·   "
            + ("1 vez" if p["uma_vez"] else "Por registro")
        )
    if t == "scroll":
        return f"{p['direcao']}   ·   {p['quantidade']}×   ·   {p['onde']}"
    if t in METODOS.values():
        metodo = metodo_atual(p)
        if t == "click":
            alvo = (
                ("X %d   Y %d" % tuple(p["ponto"]))
                if p["ponto"]
                else "Selecione um ponto"
            )
        else:
            alvo = (
                p["texto"]
                or (p.get("identificador") if metodo != PERFIS[2] else "")
                or (
                    "Imagem"
                    if p.get("imagem") and metodo != PERFIS[0]
                    else "Defina o alvo"
                )
            )
            if p.get("ancora"):
                alvo += f"   ·   Âncora {p['ancora']}"
        extra = "   ·   " + p["busca"]["acao"] if p.get("busca") else ""
        return f"{metodo}   ·   {alvo}{extra}"
    if t == "fill":
        return p["texto"] or "Defina o valor"
    if t == "select":
        return "Ctrl + A"
    if t == "key":
        return p["tecla"]
    return f"{p['segundos']:g} s"


def substituir(scroll, painel):
    # Preserva o emissor até o fim do evento atual de mouse/teclado.
    velho = scroll.takeWidget()
    if velho is not None:
        velho.hide()
        velho.deleteLater()
    scroll.setWidget(painel)


class Cartao(Origem, Destino, QFrame):
    def __init__(self, p, indice, atual, clicar):
        super().__init__()
        self.clicar = clicar
        self.setCursor(Qt.PointingHandCursor)
        self.passo = p
        self.compacto = fechado(p)
        self.altura = 0 if self.compacto else altura([p])
        self.setFixedHeight(36 if self.compacto else 65)
        simbolos = {
            "click": "cursor",
            "smart": "cursor",
            "ocr": "cursor",
            "set": "valor",
            "expression": "valor",
            "fill": "campo",
            "key": "teclado",
            "if": "decisao",
            "switch": "decisao",
            "each": "laco",
            "nfe": "laco",
            "while": "laco",
            "do_until": "laco",
            "wait": "tempo",
            "until": "tempo",
            "wait_element": "tempo",
        }
        self.simbolo = icone(simbolos.get(p["tipo"], "etapa"), "#525D69", 16)
        self.parada = getattr(p, "parada", False)
        self.executavel = p["tipo"] != "group"
        if self.executavel:
            self.setAccessibleDescription(
                "Ponto de parada ativo" if self.parada else "F9 para marcar uma parada"
            )
        self.setObjectName("card")
        self.ativo = atual
        self.numero = f"{indice + 1:02}"
        self.titulo = titulo_passo(p)
        self.detalhe = resumo(p)
        self.setAccessibleName(f"Passo {self.numero}, {self.titulo}")
        self.setAttribute(Qt.WA_Hover)
        self.setFocusPolicy(Qt.TabFocus)

    def atualizar_titulo(self, p):
        self.titulo = titulo_grupo(p)
        self.setAccessibleName(
            f"Passo {self.numero}, grupo {self.titulo}, {self.detalhe}"
        )
        self.setToolTip(
            f"{self.titulo} • {self.detalhe}\nSolte uma ação no centro para incluí-la neste grupo."
        )

    def configurar_cartao(self, p):
        if p["tipo"] == "group":
            self.atualizar_titulo(p)
        elif fechado(p) and p["tipo"] in RAMOS:
            self.detalhe += f"  ·  {sum(1 for _ in iterar([p])) - 1} dentro"
        self.seta = b = QToolButton(self)
        b.setFixedSize(24, 26)
        self.posicionar_seta()
        b.setStyleSheet(
            "QToolButton{background:transparent;border:0;border-radius:5px;color:#46464C;} QToolButton:hover{background:#F3D8DC;color:#B7101E;}"
        )
        b.setCursor(Qt.PointingHandCursor)
        b.setFocusPolicy(Qt.NoFocus)
        b.setIcon(icone("right" if fechado(p) else "down"))
        b.setToolTip("Expandir bloco" if fechado(p) else "Recolher bloco")
        b.setAccessibleName(b.toolTip())
        b.clicked.connect(lambda: self.editor.alternar_em(self.bloco, self.indice))

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space):
            self.clicar()
        else:
            super().keyPressEvent(event)

    def posicionar_seta(self):
        _, fim = limites(self.width(), self.trilhos, self.altura, self.editor.zoom)
        self.seta.move(fim - 27, (self.height()-26)//2 if self.compacto else max(0,round(14*self.editor.zoom)-13))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "seta"):
            self.posicionar_seta()

    def paintEvent(self, event):
        p = QPainter(self)
        h = self.height()
        inicio, fim = base_cartao(p, self, self.trilhos, self.altura)
        controles = self.editor.controles
        executando = controles.job is not None
        numero = int(self.numero)
        ativo = controles.passo == numero if executando else self.selecionado
        realce = self.underMouse() or self.hasFocus()
        z = self.editor.zoom
        cab = h - 2 if self.compacto else max(25, round(28*z))
        cor = "#FFF1F2" if ativo else "#E9EDF1" if realce else "#F4F5F7"
        p.fillRect(inicio, 0, fim - inicio, h, Qt.white)
        p.fillRect(inicio + 1, 1, fim - inicio - 1, cab, QColor(cor))
        p.setPen(ACENTO if ativo else BORDA)
        p.drawRect(inicio, 0, fim - inicio, h - 1)
        p.fillRect(
            inicio, 0, 3 if ativo else 2, h, ACENTO if ativo else QColor("#778391")
        )
        if inicio >= 40 or not (
            ativo and executando or self.editor.problema is self.passo
        ):
            self.simbolo.paint(p, inicio + 10, 1 + cab // 2 - 8, 16, 16)
        self.guias(p)
        self.desenhar_estado(p, numero, executando, ativo, inicio)
        self.x_inserir = fim - 42
        if self.underMouse() and not executando:
            mais(p, QPoint(self.x_inserir, 1 + cab // 2))
        x = inicio + 33
        livre = max(0, fim - x - (56 if self.underMouse() else 32))
        fonte = p.font()
        fonte.setPixelSize(round(13*z))
        fonte.setWeight(fonte.Weight.DemiBold)
        p.setFont(fonte)
        p.setPen(QColor("#20242B"))
        alinhamento = Qt.AlignLeft | Qt.AlignVCenter
        largura = livre
        resumo = self.resumo_visual().replace("\n", " ")
        if self.compacto and resumo:
            # Reserve espaço para o texto curto antes de abreviar o título.
            reserva = min(
                p.fontMetrics().horizontalAdvance(resumo) + 10, int(livre * 0.44)
            )
            largura = min(
                p.fontMetrics().horizontalAdvance(self.titulo) + 2, livre - reserva
            )
        titulo = p.fontMetrics().elidedText(self.titulo, Qt.ElideRight, largura)
        p.drawText(x, 1, largura + 1, cab, alinhamento, titulo)
        fonte.setPixelSize(round((12 if self.compacto else 13)*z))
        fonte.setWeight(fonte.Weight.Normal)
        p.setFont(fonte)
        if self.compacto:
            self.valor_rect = QRectF(
                x + largura + 8, 1, max(0, livre - largura - 8), cab
            )
            alinhamento = Qt.AlignRight | Qt.AlignVCenter
        else:
            p.setPen(QColor("#CDD3D9"))
            p.drawRect(inicio + 13, cab+4, fim - inicio - 26, h-cab-10)
            self.valor_rect = QRectF(inicio + 20, cab+4, max(0, fim - inicio - 40), h-cab-9)
        detalhe = p.fontMetrics().elidedText(
            resumo,
            Qt.ElideRight,
            int(self.valor_rect.width()),
        )
        p.setPen(QColor("#525D69" if self.compacto else "#303A49"))
        p.drawText(self.valor_rect, alinhamento, detalhe)
        p.end()

    def resumo_visual(self):
        # O painel e a dica mantêm o método e os parâmetros completos.
        passo = self.passo
        if getattr(passo, "desativado", False) or getattr(passo, "anotacao", ""):
            return self.detalhe
        if passo["tipo"] in ("click", "ocr", "smart"):
            if passo.get("ref"):
                return passo["ref"]
            if passo.get("texto"):
                return passo["texto"]
            if (
                passo["tipo"] == "click"
                and self.editor.demo.isChecked()
                and not passo["ponto"]
            ):
                return "Campo Nome"
        if passo["tipo"] == "until" and passo["texto"]:
            return passo["texto"]
        return self.detalhe

    def desenhar_estado(self, p, numero, executando, ativo, inicio):
        h = self.height()
        if self.parada or (self.underMouse() and self.executavel):
            p.setRenderHint(QPainter.Antialiasing)
            p.setPen(Qt.NoPen)
            p.setBrush(ACENTO if self.parada else QColor("#E9B4B8"))
            p.drawEllipse(QRectF(5, h / 2 - 5, 10, 10))
            p.setRenderHint(QPainter.Antialiasing, False)
            p.setBrush(Qt.NoBrush)
        problema = self.editor.posicoes.get(id(self.editor.problema)) == numero - 1
        if problema or (executando and ativo) or (self.underMouse() and inicio >= 40):
            fonte = p.font()
            fonte.setPixelSize(11)
            p.setFont(fonte)
            p.setPen(QColor("#535D68"))
            if problema or (executando and ativo):
                p.fillRect(17, h // 2 - 10, 23, 20, ACENTO)
                p.setPen(Qt.white)
            p.drawText(17, 0, 23, h, Qt.AlignCenter, self.numero)
        situacao = getattr(self.editor, "situacoes", {}).get(numero)
        if situacao is not None and not executando:
            p.fillRect(0, 3, 4, h - 6, QColor("#17734C" if situacao else "#BE1423"))

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton and not getattr(self, "arrastando", False):
            if e.modifiers() & (Qt.ControlModifier | Qt.ShiftModifier):
                self.editor.selecionar_cartoes(self, e.modifiers())
            elif (
                e.position().x() < 22
                and self.executavel
                and len(self.editor.selecao) <= 1
            ):
                self.editor.bloco, self.editor.i = self.bloco, self.indice
                self.editor.alternar_parada()
            elif abs(
                e.position().x() - getattr(self, "x_inserir", self.width() - 18)
            ) <= 11 and e.position().y() < (32 if self.compacto else 28):
                self.editor.inserir_rapido(self.bloco, self.indice + 1, self)
            else:
                editar_valor = (
                    len(self.editor.selecao) == 1
                    and self.ativo
                    and hasattr(self, "valor_rect")
                    and self.valor_rect.contains(e.position())
                )
                self.clicar()
                if editar_valor:
                    self.editor.focar_valor()


from unisul.studio.previa import Previa
from unisul.motor.catalogo import ACOES as EXTRAS, OPCIONAIS
from unisul.dados.operacoes import ARQUIVOS


from unisul.studio.oficina import Oficina


class Editor(Oficina, Previa, Estudio, Arvore, Propriedades, PainelInteligente, QMainWindow):
    tipo_cartao = Cartao

    def substituir_lista(self, area):
        substituir(self.lista, area)

    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"Unisul RPA {ATUAL.rotulo}[*]  •  Estúdio de automação")
        self.copia_passo = None
        self.setWindowIcon(icone("logo"))
        geo = QApplication.primaryScreen().availableGeometry()
        self.resize(min(geo.width() - 16, 1440), min(geo.height() - 44, 930))
        self.setMinimumSize(920, 590)
        self.ocupado = self.sujo = False
        self.arquivo = None
        self.eventos = []
        self.logs = []
        self.resultados = {}
        self.form = None
        raiz, layout = box(gap=0)
        self.setCentralWidget(raiz)
        topo, barra = box(True, (14, 8, 14, 8), 3, "top")
        brand = label("")
        brand.setPixmap(icone("logo").pixmap(30, 30))
        barra.addWidget(brand)
        barra.addSpacing(3)
        barra.addWidget(label("UNISUL", "brand"))
        barra.addWidget(label("RPA", "rpa"))
        barra.addSpacing(12)
        barra.addWidget(divisoria(True))
        barra.addSpacing(9)
        self.arquivo_menu = menu("Arquivo", [])
        barra.addWidget(self.arquivo_menu)
        opcoes = self.arquivo_menu.findChild(QMenu)
        opcoes.setLayoutDirection(Qt.LeftToRight)
        for texto, fn, atalho in [
            ("Novo", self.novo, "Ctrl+N"),
            ("Abrir…", self.abrir, "Ctrl+O"),
            ("Salvar", self.salvar, "Ctrl+S"),
            ("Salvar como…", self.salvar_como, "Ctrl+Shift+S"),
        ]:
            opcoes.addAction(texto + "\t" + atalho, fn)
            QShortcut(atalho, self, activated=fn).setAutoRepeat(False)
        exemplos = opcoes.addMenu("Exemplos")
        for texto, fn in [
            ("Exemplo simples", self.exemplo),
            ("RPA Challenge • Input Forms", self.exemplo_web),
            ("Mensagens e histórico", self.exemplo_dialogos),
            ("Exemplo com decisão", self.exemplo_logica),
            ("Planilha e filtros", self.exemplo_planilha),
            ("Tratamento de erros", self.exemplo_erros),
            ("Atividades", self.exemplo_atividades),
            ("Notas fiscais", self.exemplo_notas),
            ("Laboratório de NF-e", self.exemplo_laboratorio),
        ]:
            exemplos.addAction(texto, fn)
        opcoes.addSeparator()
        QShortcut("Ctrl+W", self, activated=self.fechar_atual).setAutoRepeat(False)
        barra.addSpacing(6)
        barra.addWidget(divisoria(True))
        self.configurar_edicao(barra)
        QShortcut("F11", self, activated=self.alternar_paineis).setAutoRepeat(False)
        barra.addStretch()
        self.demo = Alternador("Usar formulário de teste")
        self.demo.setToolTip("Abre o formulário local e limita a automação a ele.")
        self.demo.clicked.connect(self.trocar_demo)
        barra.addWidget(self.demo)
        barra.addSpacing(9)
        self.depurar = botao("Depurar", None, lambda: self.executar(True))
        barra.addWidget(self.depurar)
        barra.addSpacing(3)
        QShortcut("F5", self, activated=lambda: self.executar(True)).setAutoRepeat(
            False
        )
        QShortcut(
            "F10", self, activated=lambda: self.executar(True, True)
        ).setAutoRepeat(False)
        QShortcut("F9", self, activated=self.alternar_parada).setAutoRepeat(False)
        self.run = botao("Executar", "run", self.executar, "primary")
        self.run.setToolTip("Executar sem pausas")
        barra.addWidget(self.run)
        self.controles = ControlesExecucao(self, topo, barra)
        layout.addWidget(topo)
        self.vertical = QSplitter(Qt.Vertical)
        layout.addWidget(self.vertical, 1)
        self.divisor = main = QSplitter(Qt.Horizontal)
        self.vertical.addWidget(main)
        self.vertical.setCollapsible(0, False)
        main.setChildrenCollapsible(False)
        main.setHandleWidth(1)
        self.vertical.setHandleWidth(1)
        self.montar_navegacao(rolagem)
        main.addWidget(self.navegacao)
        centro, self.meio = box(False, 0, 0, "central")
        centro.setMinimumWidth(337)
        main.addWidget(centro)
        titulo, linha = box(True, (13, 8, 10, 8), gap=5)
        self.nome = QLineEdit()
        self.nome.setMaxLength(80)
        self.nome.setObjectName("name")
        self.nome.setPlaceholderText("Nome do fluxo")
        self.nome.textEdited.connect(lambda _: self.alterado(chave="nome"))
        self.nome.textEdited.connect(self.nome.setToolTip)
        self.nome.editingFinished.connect(lambda: self.nome.setCursorPosition(0))
        linha.addWidget(self.nome, 1)
        self.contagem = label("", "count")
        linha.addWidget(self.contagem)
        linha.addSpacing(6)
        self.compactar = ferramenta(
            "compactar",
            "Compactar ações simples",
            lambda: self.todos_blocos(simples=True),
        )
        linha.addWidget(self.compactar)
        self.dobrar = ferramenta("collapse", "Recolher tudo", self.todos_blocos)
        linha.addWidget(self.dobrar)
        self.layout_menu = menu(
            "",
            [
                (
                    "Mostrar ou ocultar ações",
                    lambda: self.alternar_lateral(self.navegacao),
                ),
                (
                    "Mostrar ou ocultar propriedades",
                    lambda: self.alternar_lateral(self.direita),
                ),
                ("Localizar passo    Ctrl+J", self.buscar_passo),
                (
                    "Inserir ação    Ctrl+Shift+T",
                    lambda: self.inserir_rapido(
                        self.bloco, self.i + 1 if self.i >= 0 else len(self.bloco)
                    ),
                ),
                ("Remover todos os pontos de parada", self.limpar_paradas),
                ("Restaurar painéis", self.restaurar_paineis),
            ],
            "Organizar painéis",
        )
        self.menu_compactar = self.layout_menu.findChild(QMenu).addAction(
            "Compactar ações simples", self.compactar.click
        )
        self.layout_menu.setIcon(icone("panels"))
        self.layout_menu.setObjectName("tool")
        linha.addWidget(self.layout_menu)
        self.montar_abas()
        self.meio.addWidget(titulo)
        self.instalar_oficina(opcoes, linha)
        opcoes.addAction("Fechar\tCtrl+W", self.fechar_atual)
        self.meio.addWidget(divisoria())
        self.lista = rolagem()
        self.meio.addWidget(self.lista, 1)
        self.direita = rolagem()
        self.direita.setMinimumWidth(286)
        self.direita.setMaximumWidth(540)
        main.addWidget(self.direita)
        main.setStretchFactor(1, 1)
        self.restaurar_paineis()
        self.montar_rodape(layout)
        self.secoes = {}
        self.categorias_fechadas = set()
        self.exemplo_logica()
        QShortcut("Ctrl+F", self, activated=self.buscar_acao)
        self.setFocus()

    def fechar_atual(self):
        self.fechar_aba(self.indice_doc)

    def sincronizar_paineis(self):
        self.reabrir_acoes.setVisible(self.navegacao.isHidden())
        self.reabrir_propriedades.setVisible(self.direita.isHidden())

    def alternar_lateral(self, painel):
        painel.setVisible(painel.isHidden())
        self.sincronizar_paineis()

    def alternar_paineis(self):
        if self.navegacao.isHidden() and self.direita.isHidden():
            self.navegacao.show()
            self.direita.show()
        else:
            self.navegacao.hide()
            self.direita.hide()
        self.sincronizar_paineis()

    def restaurar_paineis(self):
        self.navegacao.show()
        self.direita.show()
        self.sincronizar_paineis()
        self.divisor.setSizes([246, max(337, self.width() - 582), 328])

    def buscar_acao(self):
        self.navegacao.show()
        self.sincronizar_paineis()
        self.abas_navegacao.button(0).click()
        self.esquerda.ensureWidgetVisible(self.busca)
        self.busca.setFocus()
        self.busca.selectAll()

    def resizeEvent(self, evento):
        super().resizeEvent(evento)
        if not hasattr(self, "contagem"):
            return
        compacto = self.width() < 1170
        self.demo.setText("Teste" if compacto else "Usar formulário de teste")
        self.contagem.setVisible(not compacto)
        self.compactar.setVisible(not compacto)
        self.nome.setStyleSheet("QLineEdit#name {font-size:18px}" if compacto else "")

    def aviso(self, texto):
        m = QMessageBox(self)
        m.setTextFormat(Qt.PlainText)
        m.setWindowTitle("Unisul RPA")
        m.setText(str(texto))
        m.exec()

    def alterado(self, *_, chave=None):
        self.marcar_edicao()
        self.historico_edicao.registrar(chave)

    def continuar(self):
        return (
            not self.sujo
            or QMessageBox.question(
                self,
                "Alterações",
                "Descartar as alterações não salvas?",
                QMessageBox.Discard | QMessageBox.Cancel,
                QMessageBox.Cancel,
            )
            == QMessageBox.Discard
        )

    def closeEvent(self, e):
        if self.ocupado or not self.continuar():
            e.ignore()
        else:
            if any(
                doc and doc[2]["sujo"]
                for i, doc in enumerate(self.docs)
                if i != self.indice_doc
            ) and not self.confirmar(
                "Outras abas", "Descartar as alterações das outras abas?"
            ):
                e.ignore()
                return
            self.descartar_copias()
            QApplication.quit()

    def definir(self, nome, passos, demo=False, arquivo=None, todos=True):
        dados = ler(arquivo) if arquivo else []
        self.descartar_copias(False)
        self.caminho_fluxo = self.resumo_fluxo = None
        self.fonte_nao_carregada = None
        self.situacoes = {}
        self.resultados = {}
        self.eventos = []
        self.logs = []
        self.nome.setText(nome)
        self.nome.setCursorPosition(0)
        self.nome.setToolTip(nome)
        self.passos, self.arquivo, self.dados = passos, arquivo, dados
        self.todos = todos
        self.demo.setChecked(demo)
        self.bloco = passos
        self.i = len(passos) - 1
        self.sujo = False
        self.rotulo_aba()
        self.setWindowModified(False)
        self.historico_edicao = HistoricoEdicao(self)
        self.abrir_saida(None)
        self.abas_navegacao.button(0).click()
        self.procurar.clear()
        self.lateral()
        self.atualizar()
        self.estado.setText("Pronto")
        self.estado.setStyleSheet("")

    def novo(self):
        if self.continuar():
            self.definir("Meu fluxo", [])

    def exemplo(self):
        if not self.continuar():
            return
        passos = [
            novo("click"),
            dict(novo("fill"), texto="{{Nome}}"),
            novo("key"),
            dict(novo("fill"), texto="{{Cidade}}"),
            dict(novo("ocr"), texto="Cadastrar"),
        ]
        self.definir("Cadastro de contatos", passos, True, EXEMPLO)

    def trocar_demo(self):
        self.alterado()
        self.atualizar()

    def salvar(self):
        if not self.caminho_fluxo:
            return self.salvar_como()
        self.gravar_fluxo(self.caminho_fluxo)

    def salvar_como(self):
        nome, _ = QFileDialog.getSaveFileName(
            self,
            "Salvar fluxo como",
            str(self.caminho_fluxo or "fluxo.json"),
            "Fluxo (*.json)",
        )
        if not nome:
            return
        if not nome.lower().endswith(".json"):
            nome += ".json"
            if Path(nome).exists() and not self.confirmar(
                "Substituir fluxo", f"Substituir {nome}?"
            ):
                return
        self.gravar_fluxo(Path(nome))

    def gravar_fluxo(self, path):
        try:
            if path == self.caminho_fluxo and path.exists():
                if sha256(path.read_bytes()).digest() != self.resumo_fluxo:
                    if not self.confirmar(
                        "Arquivo modificado",
                        "O JSON mudou em outra aba ou programa. Substituir essas alterações?",
                    ):
                        return
            arq = None
            fonte = self.arquivo or self.fonte_nao_carregada
            if fonte:
                try:
                    arq = os.path.relpath(fonte, path.parent)
                except ValueError:
                    arq = str(fonte)
            data = dict(
                versao=3
                if any(getattr(x, "desativado", False) for x in iterar(self.passos))
                else 2,
                nome=self.nome.text(),
                passos=serializar(self.passos),
                teste=self.demo.isChecked(),
                planilha=arq,
                todos=self.todos,
            )
            detalhes = preferencias(self.passos)
            if detalhes:
                data["editor"] = detalhes
            conteudo = json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")
            destino = QSaveFile(str(path))
            if not destino.open(QIODevice.WriteOnly):
                raise OSError(destino.errorString())
            if destino.write(conteudo) != len(conteudo) or not destino.commit():
                raise OSError(destino.errorString())
            self.descartar_copias(False)
            self.caminho_fluxo = path
            self.resumo_fluxo = sha256(conteudo).digest()
            self.sujo = False
            self.rotulo_aba()
            self.historico_edicao.grupo = None
            self.setWindowModified(False)
            from unisul.robot.local import precisa_revisao

            if precisa_revisao(path, self.resumo_fluxo):
                self.estado.setText("Salvo • Revise em Robot → Editar → Salvar")
            else:
                self.estado.setText("Fluxo salvo")
        except Exception as exc:
            self.aviso(exc)

    def abrir(self):
        if not self.continuar():
            return
        path, _ = QFileDialog.getOpenFileName(self, "Abrir fluxo", "", "Fluxo (*.json)")
        if not path:
            return
        try:
            conteudo = Path(path).read_bytes()
            d = json.loads(conteudo.decode("utf-8-sig"))
            if (
                d["versao"] not in (1, 2, 3)
                or type(d["teste"]) != bool
                or type(d["todos"]) != bool
                or not isinstance(d["nome"], str)
            ):
                raise ValueError("Formato incompatível.")
            d["passos"] = desserializar(d["passos"], Path(path).parent)
            validar(d["passos"], False)
            aplicar_preferencias(d["passos"], d.get("editor"))
            arq = None
            if d["planilha"]:
                p = Path(path).parent / d["planilha"]
                if (
                    p.is_file()
                    and QMessageBox.question(
                        self, "Fonte de dados", f"Carregar esta planilha?\n{p}"
                    )
                    == QMessageBox.Yes
                ):
                    arq = p.resolve()
            self.definir(d["nome"], d["passos"], d["teste"], arq, d["todos"])
            self.caminho_fluxo = Path(path)
            self.resumo_fluxo = sha256(conteudo).digest()
            self.rotulo_aba()
            if d["planilha"] and not arq:
                self.fonte_nao_carregada = p
                self.aviso(
                    "Fluxo aberto sem dados. Importe a planilha antes de executar."
                )
        except Exception as exc:
            self.aviso(f"Falha ao abrir o fluxo. {exc}")

    def importar(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Escolher planilha", "", "Dados (*.csv *.xlsx *.CSV *.XLSX)"
        )
        if path:
            try:
                self.dados = ler(path)
                self.arquivo = Path(path)
                self.fonte_nao_carregada = None
                self.todos = False
                self.marcar_edicao()
                self.historico_edicao = HistoricoEdicao(self)
                self.lateral()
                self.propriedades()
            except Exception as exc:
                aviso = f"Não foi possível importar {Path(path).name}.\n\n{exc}"
                if self.arquivo:
                    aviso += f"\n\nA planilha anterior continua selecionada • {self.arquivo.name}"
                self.aviso(aviso)

    def remover_dados(self):
        self.fonte_nao_carregada = None
        self.dados, self.arquivo = [], None
        self.marcar_edicao()
        self.historico_edicao = HistoricoEdicao(self)
        self.lateral()
        self.propriedades()

    def exemplo_laboratorio(self):
        import shutil
        import tempfile
        import subprocess

        if not self.continuar():
            return
        tela = QApplication.primaryScreen()
        if (
            tela.size().width() < 1200
            or tela.size().height() < 700
            or tela.devicePixelRatio() != 1
        ):
            self.aviso(
                "Este laboratório exige pelo menos 1200 × 700 e escala de 100% no monitor principal."
            )
            return
        raiz = QFileDialog.getExistingDirectory(
            self, "Onde criar a pasta do laboratório de NF-e?"
        )
        if not raiz:
            return
        try:
            origem = LABORATORIO
            d = json.loads((origem / "fluxo.json").read_text(encoding="utf-8"))
            base = Path(tempfile.mkdtemp(prefix="Laboratorio-NFe-", dir=raiz))
            (base / "xml").mkdir()
            for numero in (101023, 101025, 101026, 101027, 101028):
                shutil.copyfile(
                    origem / "xml" / f"{numero}.xml", base / "xml" / f"{numero}.xml"
                )
            planilha = base / "notas.xlsx"
            shutil.copyfile(origem / "notas.xlsx", planilha)
            d["passos"][0]["texto"] += " - " + base.name
            validar(d["passos"])
            (base / "fluxo.json").write_text(
                json.dumps(d, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
            )
            self.definir(d["nome"], d["passos"], False, planilha, False)
            if self.confirmar(
                "Laboratório de NF-e",
                f"Abrir o simulador em tela cheia? Use Alt+Tab para voltar ao Studio e clique em Executar.\n\nA planilha e os XMLs fictícios desta sessão estão em {base}.",
            ):
                self.simulador = subprocess.Popen(
                    [sys.executable, "-I", str(origem / "simulador.py"), str(base)],
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
        except Exception as exc:
            self.aviso(str(exc))

    def exemplo_notas(self):
        if self.continuar():
            d = json.loads((EXEMPLO.parent / "notas.json").read_text(encoding="utf-8"))
            self.definir(
                d["nome"], d["passos"], False, EXEMPLO.parent / "notas.xlsx", False
            )

    def lateral(self):
        painel, l = box(False, (14, 8, 14, 16), 0, "white")

        def secao(texto, estilo="section"):
            w = label(texto, estilo)
            w.setContentsMargins(9, 0, 0, 0)
            l.addWidget(w)
            return w

        self.busca = busca = QLineEdit()
        busca.setToolTip("Buscar ação (Ctrl+F)")
        busca.setPlaceholderText("Buscar ação")
        busca.setObjectName("search")
        busca.setClearButtonEnabled(True)
        busca.addAction(icone("search", "#77777E"), QLineEdit.LeadingPosition)
        busca.setAccessibleName("Buscar ação")
        l.addWidget(busca)
        grupos = []
        for titulo, grupo in GRUPOS:
            l.addSpacing(10)
            titulo_widget = botao(titulo, None, None, "cat")
            titulo_widget.setCheckable(True)
            titulo_widget.setChecked(titulo in self.categorias_fechadas)
            titulo_widget.setIcon(
                icone("right" if titulo_widget.isChecked() else "down")
            )
            l.addWidget(titulo_widget)
            botoes = []
            for k in grupo:
                b = Acao(self, k)
                botoes.append(b)
                l.addWidget(b)

            def abrir(fechou, btn=titulo_widget):
                if fechou:
                    self.categorias_fechadas.add(btn.text())
                else:
                    self.categorias_fechadas.discard(btn.text())
                btn.setIcon(icone("right" if fechou else "down"))
                filtrar(busca.text())

            titulo_widget.clicked.connect(abrir)
            grupos.append((titulo_widget, botoes))
        vazio = secao("Nenhuma ação encontrada", "hint")
        vazio.setContentsMargins(9, 14, 0, 12)
        vazio.hide()

        def filtrar(texto):
            tem_resultado = False
            for titulo, botoes in grupos:
                encontrado = False
                for bot in botoes:
                    mostrar = corresponde(bot.origem, texto)
                    bot.setVisible(mostrar and (bool(texto) or not titulo.isChecked()))
                    encontrado |= mostrar
                titulo.setVisible(encontrado)
                tem_resultado |= encontrado
            vazio.setVisible(not tem_resultado)

        busca.textChanged.connect(filtrar)
        filtrar("")

        def inserir():
            for _, botoes in grupos:
                for bot in botoes:
                    if not bot.isHidden():
                        bot.click()
                        return

        busca.returnPressed.connect(inserir)
        l.addSpacing(13)
        l.addWidget(divisoria())
        l.addSpacing(11)
        secao("Planilha", "title")
        l.addSpacing(6)
        if self.arquivo:
            a, r = box(True, (9, 0, 2, 0), 2)
            r.addWidget(
                botao(
                    " " + curto(self.arquivo.name, 20),
                    "table",
                    self.amostra,
                    "file",
                    self.arquivo.name,
                )
            )
            r.addStretch()
            r.addWidget(
                botao("", "close", self.remover_dados, "flat", "Remover planilha")
            )
            l.addWidget(a)
            secao(
                f"{len(self.dados)} registros  ·  {len(self.dados[0])} colunas", "sub"
            )
            c = QCheckBox("Repetir por registro")
            self.repetir = c
            self.modo_repeticao()

            def repetir(ativo):
                self.todos = ativo
                self.alterado()

            c.clicked.connect(repetir)
            l.addSpacing(5)
            l.addWidget(c)
            l.addSpacing(8)
        l.addWidget(
            botao(
                "Trocar planilha" if self.arquivo else "Importar planilha",
                "open",
                self.importar,
            )
        )
        l.addStretch()
        substituir(self.esquerda, painel)

    def simular_notas(self, marca):
        from unisul.dados.notas import Lote

        try:
            lote = Lote(self.arquivo)
            if not lote.pendentes:
                self.aviso("Nenhuma nota pendente.")
                return
            if self.confirmar(
                "Simular em cópia",
                f"Criar um novo XLSX com {marca} em {len(lote.pendentes)} nota(s) na pasta de {lote.path.name}?\n\nA simulação não executa as ações do ERP e preserva o arquivo original.",
            ):
                destino = lote.simular(marca)
                QMessageBox.information(
                    self,
                    "Simulação concluída",
                    f"{len(lote.pendentes)} nota(s) simulada(s). Nenhum lançamento real.\n\n{destino}",
                )
        except Exception as exc:
            self.aviso(str(exc))

    def prever_notas(self):
        from unisul.dados.notas import Lote

        try:
            lote = Lote(self.arquivo)
            if not lote.pendentes:
                self.aviso("Nenhuma nota pendente.")
                return
            from unisul.studio.painel_notas import previa

            p = next((x for x in iterar(self.passos) if x["tipo"] == "nfe"), {})
            linhas = previa(lote, p)
            self.dialogo(
                f"{len(lote.pendentes)} pendente(s) • até 100 na prévia",
                tabela(linhas),
            )
        except Exception as exc:
            self.aviso(str(exc))

    def amostra(self):
        self.dialogo("Primeiros registros", tabela(self.dados[:100]))

    def dialogo(self, titulo, conteudo):
        d = QDialog(self)
        d.setWindowTitle("Unisul RPA")
        d.resize(600, 380)
        l = QVBoxLayout(d)
        l.setContentsMargins(20, 20, 20, 20)
        l.setSpacing(14)
        l.addWidget(label(titulo, "heading", True))
        l.addWidget(conteudo, 1)
        l.addWidget(botao("Fechar", None, d.accept), 0, Qt.AlignRight)
        d.exec()

    def exemplo_atividades(self):
        if self.continuar():
            d = json.loads(
                (EXEMPLO.parent / "atividades.json").read_text(encoding="utf-8")
            )
            self.definir(d["nome"], d["passos"], True, EXEMPLO, False)
            self.escolher(0, self.passos[1]["corpo"])

    def exemplo_planilha(self):
        if self.continuar():
            d = json.loads(
                (EXEMPLO.parent / "planilha.json").read_text(encoding="utf-8")
            )
            self.definir(
                d["nome"], d["passos"], True, EXEMPLO.parent / "pendentes.csv", False
            )
            self.escolher(1)

    def exemplo_erros(self):
        if self.continuar():
            d = json.loads(
                (EXEMPLO.parent / "tratamento.json").read_text(encoding="utf-8")
            )
            self.definir(d["nome"], d["passos"], True)
            self.escolher(0)

    def exemplo_web(self):
        if not self.continuar():
            return
        pasta = EXEMPLOS / "input-forms"
        try:
            d = json.loads((pasta / "Input-Forms.json").read_text(encoding="utf-8"))
            passos = validar(desserializar(d["passos"], pasta))
            aplicar_preferencias(passos, d.get("editor"))
            self.definir(d["nome"], passos, False, pasta / "challenge.xlsx", False)
            self.escolher(1)
            self.estado.setText(
                "Exemplo web • Executar envia os 10 registros ao RPA Challenge. Use somente a base de teste."
            )
        except Exception as exc:
            self.aviso(exc)

    def exemplo_dialogos(self):
        if not self.continuar():
            return
        d = json.loads((EXEMPLOS / "dialogos.json").read_text(encoding="utf-8"))
        self.definir(d["nome"], validar(d["passos"]), False, None, False)
        self.escolher(0)
        self.abrir_saida(1)

    def exemplo_logica(self):
        if not self.continuar():
            return
        d = json.loads((EXEMPLO.parent / "decisao.json").read_text(encoding="utf-8"))
        self.definir(d["nome"], d["passos"], True, EXEMPLO, False)
        self.escolher(0)

    def detalhe(self, p):
        if getattr(p, "desativado", False):
            return "Desativado  ·  " + resumo(p)
        if getattr(p, "anotacao", ""):
            return p.anotacao + "  ·  " + resumo(p)
        if p.get("ref") and p["tipo"] == "fill":
            return p["ref"] + "   ←   " + resumo(p)
        if p.get("ref") and p["tipo"] == "smart":
            return "Elemento  ·  " + p["ref"]
        if self.demo.isChecked():
            if p["tipo"] == "click" and not p["ponto"]:
                return "Ponto fixo   ·   Campo Nome (teste)"
            if p["tipo"] == "ocr" and not p["area"]:
                return "Texto (OCR)   ·   " + curto(p["texto"], 22)
        return resumo(p)

    def escolher_programa(self):
        windows = sys.platform == "win32"
        inicio = os.getenv("ProgramFiles", "") if windows else "/usr/bin"
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Escolher aplicativo",
            inicio,
            "Aplicativos (*.exe *.EXE)" if windows else "Todos os arquivos (*)",
            options=QFileDialog.DontResolveSymlinks,
        )
        if path:
            self.caminho.setText(str(Path(path)))

    def testar_programa(self):
        if self.demo.isChecked():
            self.aviso("Desmarque Usar formulário de teste para abrir outro programa.")
            return
        try:
            path = executavel(self.bloco[self.i]["caminho"])
            if not self.confirmar(
                "Testar abertura",
                f"Abrir este programa agora?\n\n{path}\n\nOs demais passos não serão executados.",
            ):
                return
            nome = abrir_programa(str(path))
            self.estado.setText("Abertura solicitada • " + nome)
            self.estado.setStyleSheet("")
        except (OSError, RuntimeError, ValueError) as exc:
            self.aviso(exc)

    def confirmar(self, titulo, texto):
        m = QMessageBox(self)
        m.setWindowTitle(titulo)
        m.setTextFormat(Qt.PlainText)
        m.setText(texto)
        m.setStandardButtons(QMessageBox.Yes | QMessageBox.Cancel)
        m.button(QMessageBox.Yes).setText("Continuar")
        m.button(QMessageBox.Cancel).setText("Cancelar")
        m.setDefaultButton(QMessageBox.Cancel)
        return m.exec() == QMessageBox.Yes

    def propriedades_app(self, l, p):
        l.addWidget(label("Caminho do programa", "title"))
        self.caminho = QLineEdit(p["caminho"])
        self.caminho.setMaxLength(4096)
        self.caminho.setPlaceholderText(
            r"C:\Windows\System32\notepad.exe"
            if sys.platform == "win32"
            else "/usr/bin/mousepad"
        )
        self.caminho.setToolTip(p["caminho"])

        def alterar_caminho(s):
            self.atualizar_campo("caminho", s)
            self.caminho.setToolTip(s)

        self.caminho.textChanged.connect(alterar_caminho)
        l.addWidget(self.caminho)
        l.addWidget(
            botao(" Escolher programa", "open", self.escolher_programa, "accent")
        )
        l.addWidget(label("Espera após abrir", "title"))
        tempo = QDoubleSpinBox()
        tempo.setDecimals(1)
        tempo.setRange(0, 600)
        tempo.setSingleStep(0.5)
        tempo.setSuffix(" s")
        tempo.setValue(p["segundos"])
        tempo.valueChanged.connect(lambda v: self.atualizar_campo("segundos", v))
        l.addWidget(tempo)
        uma = QCheckBox("Abrir só no primeiro registro")
        uma.setChecked(p["uma_vez"])
        uma.clicked.connect(lambda b: self.atualizar_campo("uma_vez", b))
        l.addWidget(uma)
        l.addSpacing(4)
        l.addWidget(label("Aguardar texto na tela", "title"))
        alvo = QLineEdit(p["pronto"])
        alvo.setMaxLength(200)
        alvo.setPlaceholderText("Opcional • Ex. Novo cadastro")
        alvo.textChanged.connect(lambda s: self.atualizar_campo("pronto", s))
        l.addWidget(alvo)
        l.addWidget(
            label(
                "Após a espera, o OCR procura o texto por até 20 s no monitor principal. Deixe em branco para pular a busca.",
                "hint",
                True,
            )
        )
        teste = botao(" Testar abertura", "run", self.testar_programa)
        teste.setEnabled(not self.demo.isChecked())
        l.addWidget(teste)
        info, il = box(False, 12, 4, "info")
        if self.demo.isChecked():
            il.addWidget(label("Modo de teste", "title"))
            il.addWidget(
                label(
                    "Escolha Novo ou desmarque Usar formulário de teste para abrir outro programa.",
                    "hint",
                    True,
                )
            )
        else:
            il.addWidget(label("Antes de executar", "title"))
            il.addWidget(
                label(
                    "Confira se o programa abre em primeiro plano. O teclado atua na janela em foco.",
                    "hint",
                    True,
                )
            )
        l.addWidget(info)

    def propriedades(self):
        painel, l = box(False, (18, 14, 18, 18), 9, "right")
        cabecalho, barra = box(True, gap=6)
        self.recolher_propriedades = self.seta_painel("right", "Recolher propriedades", True)
        barra.addWidget(self.recolher_propriedades)
        barra.addWidget(label("PROPRIEDADES", "section"))
        barra.addStretch()
        l.addWidget(cabecalho)
        if len(self.selecao) > 1:
            self.painel_selecao(painel, l)
            substituir(self.direita, painel)
            return
        if self.i < 0:
            self.menu_passo = self.criar_menu_passo(painel)
            l.addWidget(label(self.titulos[id(self.bloco)], "heading", True))
            l.addWidget(
                label(
                    "Escolha uma ação à esquerda para incluí-la aqui. Você também pode arrastar uma ação ou um bloco inteiro para a faixa desejada.",
                    "hint",
                    True,
                )
            )
            l.addStretch()
            substituir(self.direita, painel)
            return
        p = self.bloco[self.i]
        t = p["tipo"]
        l.addWidget(label(titulo_passo(p), "heading", True))
        if getattr(p, "apelido", ""):
            l.addWidget(label(NOMES[t], "sub"))
        barra.addWidget(label(f"Passo {self.posicoes[id(p)] + 1:02}", "step"))
        opcoes = botao("", "more", None, "flat", "Opções do passo")
        self.menu_passo = self.criar_menu_passo(opcoes)
        opcoes.clicked.connect(
            lambda: self.menu_passo.popup(
                opcoes.mapToGlobal(opcoes.rect().bottomLeft())
            )
        )
        barra.addWidget(opcoes)
        l.addWidget(divisoria())
        principal = l

        def combo(titulo, itens, idx, fn, layout=None):
            destino = layout if layout is not None else l
            destino.addWidget(label(titulo, "title"))
            w = QComboBox()
            w.setAccessibleName(titulo)
            w.addItems(itens)
            w.setCurrentIndex(idx)
            w.currentIndexChanged.connect(fn)
            destino.addWidget(w)

        from unisul.studio.inspetor import abrir as inspecionar, navegador_dono

        dono = navegador_dono(self.passos, p)
        if t in ("browser", "element") or (
            dono
            and t
            in (
                "smart",
                "fill",
                "choose",
                "check_value",
                "attribute",
                "get_text",
                "hover",
                "drag",
                "table",
                "wait_element",
            )
        ):
            l.addWidget(
                botao(
                    "Indicar elemento na página",
                    None,
                    lambda: inspecionar(self, p),
                    "accent",
                )
            )
            if t == "element" and p.get("alternativas"):
                l.addWidget(
                    label(
                        f"{len(p['alternativas'])} alternativa(s) • abra o inspetor para testar ou editar.",
                        "hint",
                        True,
                    )
                )
        if t in METODOS.values() and not (dono and t == "smart"):
            self.configurar_clique(l, p, combo)
        if dono and t == "smart":
            combo(
                "Tipo de clique",
                ["Simples", "Duplo", "Botão direito"],
                p["modo"],
                lambda i: self.atualizar_campo("modo", i),
            )
        if t == "scroll":
            configurar_rolagem(self, l, p, combo)
        if t == "app":
            self.propriedades_app(l, p)
        if t in ("ocr", "fill", "until", "exists", "nfe"):
            l.addWidget(
                label(
                    "Mensagem de sucesso do ERP"
                    if t == "nfe"
                    else "Texto a localizar"
                    if t != "fill"
                    else "Conteúdo do campo",
                    "title",
                )
            )
            self.valor = QLineEdit(p["texto"])
            self.valor.setMaxLength(4096)
            self.valor.setPlaceholderText(
                "Ex. Nota confirmada com sucesso"
                if t == "nfe"
                else "Ex. Salvar"
                if t != "fill"
                else "Texto ou {{Coluna}}"
            )
            self.valor.textChanged.connect(lambda s: self.atualizar_campo("texto", s))
            l.addWidget(self.valor)
            self.inserir_variavel(l, self.valor)
        if t in ("ocr", "until", "exists", "nfe"):
            l.addWidget(
                botao(
                    "Indicar texto na tela",
                    "target",
                    lambda: self.selecionar("texto"),
                    "accent",
                )
            )
            l.addWidget(botao("Testar sem clicar", "target", self.testar))
        if t in ("until", "exists"):
            l = self.secao_propriedade(
                principal, "Espera e resultado" if t == "until" else "Resultado"
            )
        if t in EXTRAS or t in OPCIONAIS:
            self.painel_extra(principal, p, combo, web=dono is not None)
        elif t in NOVOS:
            self.novas_propriedades(l, p, combo)
        if t in ("ocr", "until", "exists", "nfe"):
            l = self.secao_propriedade(
                principal, "Área de busca", bool(p["area"]) or t == "nfe"
            )
            l.addWidget(
                label(
                    ("%d, %d   ·   %d × %d px" % tuple(p["area"]))
                    if p["area"]
                    else (
                        "Botão do formulário de teste"
                        if self.demo.isChecked()
                        else "Delimite a mensagem completa"
                        if t == "nfe"
                        else "Monitor principal"
                    ),
                    "hint",
                    True,
                )
            )
            a, r = box(True)
            r.addWidget(
                botao(" Delimitar área", "ocr", lambda: self.selecionar("area")), 1
            )
            if p["area"]:
                r.addWidget(
                    botao(
                        "", "close", lambda: self.limpar("area"), "flat", "Limpar área"
                    )
                )
            l.addWidget(a)
            if t == "ocr":
                l.addWidget(label("Ajuste do clique em pixels", "title"))
                a, r = box(True)
                for k in ["dx", "dy"]:
                    w = QSpinBox()
                    w.setRange(-4000, 4000)
                    w.setValue(p[k])
                    w.setPrefix(k[-1].upper() + "   ")
                    w.valueChanged.connect(lambda v, k=k: self.atualizar_campo(k, v))
                    r.addWidget(w)
                l.addWidget(a)

        elif t == "smart" and not p.get("ref") and not dono:
            self.configurar_inteligente(l, p, combo)
        elif t == "click":
            l.addWidget(label(self.detalhe(p), "hint"))
            l.addWidget(
                botao(
                    " Marcar ponto na tela",
                    "target",
                    lambda: self.selecionar("ponto"),
                    "accent",
                )
            )
            if p["ponto"]:
                l.addWidget(
                    botao("Limpar ponto", None, lambda: self.limpar("ponto"), "flat")
                )
        elif t == "fill":
            check = QCheckBox("Substituir texto existente")
            check.setChecked(p["substituir"])
            check.clicked.connect(lambda b: self.atualizar_campo("substituir", b))
            l.addWidget(check)
            l.addWidget(
                label(
                    "Escolha o elemento em Alvo e preenchimento. O próprio preenchimento pode clicar no campo."
                    if dono
                    else "Sem elemento, use um clique ou Tab antes de preencher.",
                    "hint",
                    True,
                )
            )
        elif t == "key":
            combo(
                "Tecla ou atalho",
                TECLAS,
                TECLAS.index(p["tecla"]),
                lambda i: self.atualizar_campo("tecla", TECLAS[i]),
            )
        elif t == "select":
            l.addWidget(
                label("Envia Ctrl+A ao campo ou documento em foco.", "hint", True)
            )
        elif t == "wait":
            w = QDoubleSpinBox()
            w.setDecimals(1)
            w.setRange(0.1, 600)
            w.setSingleStep(0.1)
            w.setValue(p["segundos"])
            w.setSuffix(" s")
            w.valueChanged.connect(lambda v: self.atualizar_campo("segundos", v))
            l.addWidget(w)
        if not dono and t in ("smart", "ocr") and (not p.get("ref") or p.get("busca")):
            l = self.secao_propriedade(principal, "Espera e rolagem")
            configurar_rolagem(self, l, p, combo)
        principal.addStretch()
        substituir(self.direita, painel)

    def limpar(self, k):
        self.atualizar_campo(k, None)
        self.propriedades()

    def voltar(self):
        self.ocupado = False
        self.show()
        self.raise_()
        self.activateWindow()

    def selecionar(self, k):
        self.ocupado = True
        self.hide()

        def iniciar():
            try:
                img = captura()
                self.seletor = Seletor(img, k in ("ponto", "onde_rolar"))
                self.seletor.pronto.connect(lambda v: self.receber(k, v, img))
                self.seletor.show()
                self.seletor.raise_()
                self.seletor.activateWindow()
            except Exception as erro:
                self.voltar()
                self.aviso(erro)

        QTimer.singleShot(3000 if k == "onde_rolar" else 420, iniciar)

    def receber(self, k, v, img):
        self.seletor.deleteLater()
        self.voltar()
        if v is None:
            return
        if k == "onde_rolar":
            registrar_ponto(self, v)
            return
        if k == "imagem":
            try:
                v = recorte(img.copy(*v))
            except ValueError as exc:
                self.aviso(exc)
                return
        if k != "texto":
            self.atualizar_campo(k, v)
            self.propriedades()
            return
        self.estado.setText("Reconhecendo texto…")
        self.ocupado = True
        self.setEnabled(False)

        def feito(grupos):
            texto = " ".join(word for grupo in grupos for word, _, _ in grupo)
            if not texto:
                raise ValueError(
                    "Nada reconhecido. Selecione somente as palavras ou digite o texto."
                )
            self.valor.setText(texto)
            self.estado.setText("Texto lido • confira o resultado")

        self.aguardar(OCR.submit(reconhecer, img.copy(*v), True), feito)

    def aguardar(self, futuro, callback):
        if not futuro.done():
            QTimer.singleShot(50, lambda: self.aguardar(futuro, callback))
            return
        self.ocupado = False
        self.setEnabled(True)
        if self.form:
            self.form.close()
            self.form = None
        if not self.isVisible():
            self.voltar()
        try:
            callback(futuro.result())
        except Exception as exc:
            self.estado.setText("Verifique o alvo")
            self.aviso(exc)

    def preparar(self, fn, origem=None, *, fluxo=False):
        self.ocupado = True
        if fluxo:
            self.controles.preparar()
        else:
            self.hide()
        if self.demo.isChecked():
            self.form = Formulario()
            self.form.move(
                QApplication.primaryScreen().availableGeometry().center()
                - self.form.rect().center()
            )
            self.form.show()
            self.form.raise_()
            self.form.activateWindow()
            self.form.campos[0].setFocus()

        def executar():
            try:
                passos = copy.deepcopy(self.passos if origem is None else origem)
                if self.form:
                    for p in iterar(passos):
                        if p["tipo"] == "click" and p["ponto"] is None:
                            x, y, w, h = self.form.local(self.form.campos[0])
                            p["ponto"] = [x + w // 2, y + h // 2]
                        if (
                            p["tipo"] in ("ocr", "until", "exists")
                            and p["area"] is None
                        ):
                            x, y, w, h = self.form.local(self.form.btn)
                            p["area"] = [x + 8, y + 6, w - 16, h - 12]
                fn(passos)
            except Exception as exc:
                if self.form:
                    self.form.close()
                    self.form = None
                if fluxo:
                    self.trava_execucao.unlock()
                    self.controles.liberar()
                    self.estado.setText("Falha ao iniciar")
                self.voltar()
                self.aviso(exc)

        QTimer.singleShot(510, executar)

    def testar(self):
        def iniciar(passos):
            p = list(iterar(passos))[self.posicoes[id(self.bloco[self.i])]]
            alvo = expandir(
                p, {**(self.dados[0] if self.dados else {}), **self.resultados}
            )
            img = captura(p["area"])

            def mostrar(resultado):
                ret, conf = resultado
                pos = ret.center() + QPoint(p.get("dx", 0), p.get("dy", 0))
                origem = QPoint(*p["area"][:2]) if p["area"] else QPoint(0, 0)
                centro = origem + pos
                if not captura().rect().contains(centro):
                    raise ValueError("Ajuste fora da tela.")
                pin = QPainter(img)
                pin.setPen(QPen(QColor("#D71928"), 2))
                pin.drawRect(ret.adjusted(-3, -3, 3, 3))
                pin.setPen(QPen(QColor("#dc3030"), 3))
                pin.drawEllipse(pos, 5, 5)
                pin.end()
                w = label("")
                w.setAlignment(Qt.AlignCenter)
                w.setPixmap(
                    QPixmap.fromImage(img).scaled(
                        540, 280, Qt.KeepAspectRatio, Qt.SmoothTransformation
                    )
                )
                self.dialogo(
                    f"OCR {conf}%   •   X {centro.x()}   Y {centro.y()}   •   Sem clique",
                    w,
                )

            self.aguardar(
                OCR.submit(
                    confirmar_nota if p["tipo"] == "nfe" else detectar, img, alvo
                ),
                mostrar,
            )

        self.preparar(iniciar)

    def executar(self, depurar=False, primeiro=False, modo=None):
        if self.ocupado:
            return
        try:
            origem = self.selecao_execucao(modo)
            from unisul.motor.projetos import projeto
            if any(item["tipo"] == "invoke" for item in iterar(origem)):
                origem = validar(projeto(origem, self.caminho_fluxo)[0])
        except (ValueError, OSError, KeyError, TypeError, RecursionError) as exc:
            self.aviso(exc)
            return
        pasta = None
        dados = self.dados if self.todos or por_linha(origem) else self.dados[:1]
        dados = dados or [{}]
        plano = list(iterar(origem))
        from unisul.motor.expressoes import usa_arquivo
        try:
            verificar_disco = any(usa_arquivo(x) for x in plano)
        except ValueError as exc:
            self.aviso(exc)
            return
        especiais = [
            p for p in plano if p["tipo"] in (*ARQUIVOS, "browser", "http", "scope")
        ]
        if verificar_disco:
            especiais.append(dict(tipo="file_exists", caminho="Caminhos relativos usados em expressões"))
        if especiais and self.demo.isChecked():
            self.aviso(
                "Desmarque o formulário de teste para acessar arquivos, janelas ou a rede."
            )
            return
        if any(x["tipo"] in ARQUIVOS for x in especiais):
            pasta = QFileDialog.getExistingDirectory(self, "Pasta de trabalho do fluxo")
            if not pasta:
                return
        apps = [
            (i, p) for i, p in enumerate(plano, 1) if p["tipo"] in ("app", "window")
        ]
        if por_linha(origem) and not self.dados:
            self.aviso("Importe um CSV ou XLSX para acessar a planilha.")
            return
        lote = None
        nfe = next((p for p in plano if p["tipo"] == "nfe"), None)
        if nfe:
            if self.demo.isChecked():
                self.aviso(
                    "O formulário de teste não altera planilhas. Use Ver notas pendentes para simular a seleção."
                )
                return
            try:
                from unisul.dados.notas import Lote

                lote = Lote(self.arquivo)
                if not lote.pendentes:
                    self.aviso("Nenhuma nota pendente. O fluxo não será iniciado.")
                    return
                dados = lote.dados
            except Exception as exc:
                self.aviso(str(exc))
                return
        if apps and self.demo.isChecked():
            self.aviso(
                "O formulário de teste não controla janelas externas. Crie um fluxo em Novo ou desmarque Usar formulário de teste."
            )
            return
        base = None
        escritas = [p for p in plano if p["tipo"] == "write_cell"]
        if any(p["tipo"] in CELULAS for p in plano):
            try:
                base = Tabela(self.arquivo, simular=self.demo.isChecked())
                if base.dados != self.dados or base.colunas != list(self.dados[0]):
                    raise ValueError(
                        "A planilha mudou. Reimporte o arquivo antes de executar."
                    )
                base.preparar(origem)
            except Exception as exc:
                self.aviso(str(exc))
                return
        capturar = any(p["tipo"] == "try" and p["capturar"] for p in plano)
        if capturar and not self.confirmar(
            "Salvar imagens locais em caso de falha",
            "Este fluxo pode salvar até 10 imagens da área visível da janela ativa neste computador. Elas podem incluir dados sensíveis e permanecem no disco. O Histórico mostrará os caminhos.\n\nPermitir nesta execução? Cancele para voltar ao editor sem executar.",
        ):
            return
        if not self.demo.isChecked():
            try:
                validar(origem)
            except Exception as exc:
                self.aviso(exc)
                return
            janela = (
                "O Studio permanecerá aberto."
                if self.controles.manter.isChecked()
                else "O Studio ficará oculto."
            )
            msg = (
                f"Executar {len(plano)} passo(s) para {len(dados)} registro(s)?\n\n"
                f"{janela} Você terá 3 segundos para focar a janela de destino. "
                "O fluxo controla o mouse e o teclado e pode substituir a área de transferência.\n\n"
                "Segure Esc para interromper."
            )
            if lote:
                msg = (
                    f"{len(lote.pendentes)} nota(s) pendente(s) em {len(dados)} registro(s).\n\n"
                    f"Este fluxo pode confirmar documentos no ERP e gravar {nfe['marca']} na coluna Registro de\n{lote.path}\n\n"
                    f"Mensagem esperada • {nfe['texto']}\nConfira a região OCR e feche o Excel. Uma cópia será criada antes da primeira nota.\n\n"
                    "O fluxo controla mouse e teclado após 3 segundos. Segure Esc para interromper."
                )
                if "xml" in nfe:
                    msg += f"\n\nAntes de começar, o Unisul lerá os arquivos da coluna {nfe['xml']['coluna']} e comparará o número e o total de cada XML com a planilha."
            if escritas:
                alvos = ", ".join(
                    dict.fromkeys(
                        ("Limpar " if p["limpar"] else "Escrever em ") + p["alvo"]
                        for p in escritas
                    )
                )
                msg = (
                    "Este fluxo pode gravar texto ou limpar células no arquivo abaixo.\n"
                    f"{base.path}\n\nDestinos • {alvos}\n"
                    "Feche o arquivo. Cada mudança é salva imediatamente, inclusive se o fluxo for interrompido. Uma cópia será criada antes da primeira alteração.\n\n"
                    + msg
                )
            if apps:
                msg += "\n\nConfira os programas e as ações de janela possíveis.\n"
                for indice, passo in apps:
                    if passo["tipo"] == "window":
                        msg += (
                            f"\nPasso {indice} • {passo['acao']} • {passo['texto']}\n"
                        )
                    else:
                        vezes = "1×" if passo["uma_vez"] else "a cada passagem"
                        msg += f"\nPasso {indice} • {vezes} • {passo['caminho']}\n"
            if especiais:
                msg += (
                    "\n\nConfira as operações externas, inclusive os valores das variáveis.\n"
                    + str(pasta or "")
                )
                for x in especiais:
                    msg += (
                        "\n"
                        + NOMES[x["tipo"]]
                        + " • "
                        + " ".join(
                            str(x.get(k, ""))
                            for k in ("url", "caminho", "destino", "texto")
                        )
                    )
                    if x.get("fechar"):
                        msg += " • fechar janela"
            if modo:
                msg = "Execução parcial, sem variáveis anteriores.\n" + msg
            if depurar:
                msg = (
                    "A depuração executa ações reais e mostra os dados da linha nas pausas.\n\n"
                    + msg
                )
            if not self.confirmar(
                "Depurar na área de trabalho"
                if depurar
                else "Executar na área de trabalho",
                msg,
            ):
                return

        def iniciar(passos):
            self.indicar_resultados = not modo and not any(
                getattr(p, "desativado", False) for p in iterar(self.passos)
            )
            self.job = Execucao(
                passos,
                dados,
                self.form.proteger if self.form else None,
                lote=lote,
                tabela=base,
                pasta=pasta,
            )
            self.painel_debug = None
            if depurar:
                self.job.depurar(paradas(origem), primeiro)
                self.painel_debug = Depurador(self, self.job)
            self.controles.acompanhar(self.job)
            self.job.fim.connect(self.terminar)
            self.job.iniciar(0.45 if self.form else 3)

        from unisul.robot.local import bloquear

        try:
            self.trava_execucao = bloquear("executor")
        except OSError as exc:
            self.aviso(exc)
            return
        self.preparar(iniciar, origem, fluxo=True)

    def terminar(self, ok, msg):
        self.trava_execucao.unlock()
        self.controles.liberar()
        if getattr(self, "painel_debug", None):
            self.painel_debug.hide()
            self.painel_debug.deleteLater()
            self.painel_debug = None
        registros = None
        if self.form:
            registros = self.form.registros
            self.form.close()
            self.form = None
        base = getattr(self.job, "tabela", None)
        if self.job.lote or (base and base.gravacoes and not base.simular):
            try:
                self.dados = ler(self.arquivo)
                self.lateral()
            except Exception as exc:
                msg += f" • Reimporte a planilha. {exc}"
                ok = False
        from unisul.studio.historico import concluir

        msg = concluir(self, ok, msg)
        self.situacoes = (
            getattr(self.job, "situacoes", {})
            if getattr(self, "indicar_resultados", False)
            else {}
        )
        for card in self.cards:
            card.update()
        self.resultados = dict(self.job.variaveis)
        self.voltar()
        if self.aba_saida is not None:
            self.exibir_saida(self.aba_saida)
        self.estado.setText(("" if ok else "⚠   ") + msg)
        self.estado.setStyleSheet("color:" + ("#252528" if ok else "#BE1320"))
        if not ok:
            if not (self.controles.cancelado and msg == self.job.motivo_parada):
                self.aviso(msg)
        elif registros is not None:
            if base:
                self.dialogo(
                    "Simulação da planilha • arquivo original preservado",
                    tabela(base.dados),
                )
                if not registros:
                    return
            if registros:
                self.dialogo(
                    (
                        "1 cadastro"
                        if len(registros) == 1
                        else f"{len(registros)} cadastros"
                    )
                    + " no formulário de teste",
                    tabela(registros),
                )
            else:
                self.aviso(
                    "O fluxo terminou sem cadastrar registros no formulário de teste."
                )


def criar_app():
    from unisul.sistema.identidade import configurar_janela, identificar_janela

    identificar_janela("Studio")
    app = QApplication(sys.argv)
    configurar_janela(app, "Studio")
    tema_claro(app)
    app.setQuitOnLastWindowClosed(False)
    return app


def main():
    app = criar_app()
    if sys.platform.startswith("linux") and (
        os.getenv("XDG_SESSION_TYPE") == "wayland" or app.platformName() != "xcb"
    ):
        QMessageBox.warning(
            None,
            "Unisul RPA",
            "Use uma sessão Linux X11/Xorg para permitir captura e automação da tela.",
        )
        sys.exit(1)
    from atualizar import PASTA, reiniciar, sessao
    from unisul.caminhos import RAIZ

    try:
        trava = sessao(RAIZ)
    except (OSError, RuntimeError, ValueError) as erro:
        QMessageBox.warning(None, "Unisul RPA", str(erro))
        sys.exit(1)
    try:
        editor = Editor()
        editor.show()
        nome = os.environ.pop("UNISUL_REINICIO", "")
        if nome.startswith("versao-") and Path(nome).name == nome:
            pasta = RAIZ / PASTA / nome
            if pasta.is_dir() and not pasta.is_symlink():

                def pronto():
                    (pasta / "pronto").touch()
                    editor.estado.setText(
                        f"Atualizado para {ATUAL.rotulo} • Backup em {pasta / 'backup'}"
                    )

                QTimer.singleShot(0, pronto)
        from unisul.studio.preparacao import preparar_studio

        QTimer.singleShot(0, lambda: preparar_studio(editor))
        codigo = app.exec()
    finally:
        if trava:
            trava.unlock()
    if getattr(editor, "atualizacao", None):
        reiniciar(editor.atualizacao)
    sys.exit(codigo)
