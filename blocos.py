"""Manipulação visual da árvore. Apenas arrastes internos são aceitos."""

from PySide6.QtCore import QMimeData, QSize, Qt
from PySide6.QtGui import QDrag
from PySide6.QtWidgets import QApplication, QInputDialog, QPushButton

from estilo import box, icone, label
from fluxo import NOMES, novo
from logica import MAX_NIVEL, RAMOS, ROTULOS, altura, destino_valido, iterar, por_linha

MIME = "application/x-trilha-passo"


class Origem:
    def mousePressEvent(self, e):
        self.arrastando = False
        self.inicio = e.position().toPoint()
        if isinstance(self, QPushButton):
            super().mousePressEvent(e)
        else:
            e.accept()

    def mouseMoveEvent(self, e):
        if not (e.buttons() & Qt.LeftButton) or getattr(self, "arrastando", True):
            return
        if (
            e.position().toPoint() - self.inicio
        ).manhattanLength() < QApplication.startDragDistance():
            return
        self.arrastando = True
        if isinstance(self, QPushButton):
            self.setDown(False)
        d = QDrag(self)
        m = QMimeData()
        m.setData(MIME, b"trilha")
        d.setMimeData(m)
        d.setPixmap(
            self.grab().scaledToWidth(min(215, self.width()), Qt.SmoothTransformation)
        )
        d.setHotSpot(self.inicio * min(1, 215 / self.width()))
        d.exec(Qt.MoveAction)


class Acao(Origem, QPushButton):
    def __init__(self, editor, tipo):
        super().__init__("  " + NOMES[tipo])
        self.origem = tipo
        self.editor = editor
        self.setObjectName("item")
        self.setIcon(icone(tipo))
        self.setIconSize(QSize(18, 18))
        self.setCursor(Qt.PointingHandCursor)
        self.clicked.connect(lambda: editor.adicionar(tipo))
        self.setToolTip("Clique para inserir ou arraste para o fluxo.")


class Destino:
    def preparar_destino(self, editor, bloco, indice=None):
        self.editor = editor
        self.bloco = bloco
        self.indice = indice
        self.normal = self.styleSheet()
        self.setAcceptDrops(True)

    def dragEnterEvent(self, e):
        if (
            e.mimeData().hasFormat(MIME)
            and getattr(e.source(), "editor", None) is self.editor
        ):
            e.acceptProposedAction()

    def posicao(self, e):
        if self.indice is None:
            return len(self.bloco)
        return self.indice + int(e.position().y() >= self.height() / 2)

    def dragMoveEvent(self, e):
        if self.indice is None:
            self.setStyleSheet(
                "QPushButton {background:#d9e9ff;color:#184bbe;border:2px dashed #4276dc;border-radius:6px}"
            )
        else:
            borda = "top" if self.posicao(e) == self.indice else "bottom"
            self.setStyleSheet(
                self.normal + "QFrame#card{border-" + borda + ":3px solid #295cda}"
            )
        lista = self.editor.lista
        y = self.mapTo(lista.viewport(), e.position().toPoint()).y()
        barra = lista.verticalScrollBar()
        if y < 25:
            barra.setValue(barra.value() - 14)
        if y > lista.viewport().height() - 25:
            barra.setValue(barra.value() + 14)
        e.acceptProposedAction()

    def dragLeaveEvent(self, e):
        self.setStyleSheet(self.normal)
        e.accept()

    def dropEvent(self, e):
        self.setStyleSheet(self.normal)
        origem = e.source()
        if getattr(origem, "editor", None) is self.editor and self.editor.transferir(
            origem.origem, self.bloco, self.posicao(e)
        ):
            e.acceptProposedAction()


class Faixa(Destino, QPushButton):
    def __init__(self, editor, bloco, titulo, cor):
        super().__init__("＋   " + titulo)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip("Solte aqui ou clique e escolha uma ação à esquerda.")
        self.setFixedHeight(29)
        ativo = bloco is editor.bloco and editor.i < 0
        self.setStyleSheet(
            "QPushButton{text-align:left;padding:3px 10px;background:"
            + ("#dce9ff" if ativo else "#ffffff")
            + ";border:1px dashed "
            + cor
            + ";color:"
            + cor
            + ";font-size:12px;border-radius:6px}QPushButton:hover{background:#e9f0ff}"
        )
        self.preparar_destino(editor, bloco)
        self.clicked.connect(lambda: editor.escolher(-1, bloco))


class Arvore:
    def destinos(self):
        def visitar(bloco, prefixo, nivel):
            yield bloco, prefixo or "Fluxo principal", nivel
            for i, p in enumerate(bloco, 1):
                for k in RAMOS.get(p["tipo"], ()):
                    yield from visitar(
                        p[k], f"{prefixo} {i} · {ROTULOS[k]} /", nivel + 1
                    )

        yield from visitar(self.passos, "", 0)

    def transferir(self, origem, destino, pos):
        adicionando = isinstance(origem, str)
        p = novo(origem) if adicionando else origem[0][origem[1]]
        if not destino_valido(p, destino):
            self.estado.setText("Um bloco não pode ser inserido dentro de si mesmo.")
            return False
        nivel = next(n for b, _, n in self.destinos() if b is destino)
        if nivel + altura([p]) > MAX_NIVEL or (
            adicionando and sum(1 for _ in iterar(self.passos)) >= 500
        ):
            self.aviso("O fluxo aceita até 8 níveis de blocos e 500 ações.")
            return False
        if not adicionando:
            de, i = origem
            de.pop(i)
            if de is destino and i < pos:
                pos -= 1
        destino.insert(pos, p)
        self.bloco, self.i = destino, pos
        self.alterado()
        self.atualizar()
        return True

    def adicionar(self, t):
        self.transferir(t, self.bloco, self.i + 1 if self.i >= 0 else len(self.bloco))

    def mover(self, delta):
        if 0 <= self.i + delta < len(self.bloco):
            self.transferir(
                (self.bloco, self.i), self.bloco, self.i + delta + int(delta > 0)
            )

    def mudar_bloco(self):
        p = self.bloco[self.i]
        itens = {
            nome.rstrip(" /"): b
            for b, nome, n in self.destinos()
            if b is not self.bloco and destino_valido(p, b)
        }
        if not itens:
            self.aviso(
                "Crie um bloco Se / Senão ou Para cada para mover passos entre blocos."
            )
            return
        escolha, ok = QInputDialog.getItem(
            self, "Mover passo", "Adicionar ao fim de", list(itens), 0, False
        )
        if ok:
            dest = itens[escolha]
            self.transferir((self.bloco, self.i), dest, len(dest))

    def excluir(self):
        p = self.bloco[self.i]
        if any(p[k] for k in RAMOS.get(p["tipo"], ())) and not self.confirmar(
            "Excluir bloco", "Excluir também todas as ações dentro deste bloco?"
        ):
            return
        self.bloco.pop(self.i)
        self.i = min(self.i, len(self.bloco) - 1)
        self.alterado()
        self.atualizar()

    def escolher(self, i, bloco=None):
        self.bloco = self.passos if bloco is None else bloco
        self.i = i
        self.atualizar()

    def selecionar_ramo(self, k):
        self.escolher(-1, self.bloco[self.i][k])

    def atualizar(self):
        anterior = self.lista.verticalScrollBar().value()
        n = sum(1 for _ in iterar(self.passos))
        self.contagem.setText("1 passo" if n == 1 else f"{n} passos")
        area, l = box(False, (2, 5, 3, 12), 6, "central")
        self.cards = []
        self.titulos = {}
        self.marcado = None
        self.posicoes = {}

        def faixa(bloco, titulo, cor, nivel):
            f = Faixa(self, bloco, titulo, cor)
            self.titulos[id(bloco)] = titulo
            if self.bloco is bloco and self.i < 0:
                self.marcado = f
            inserir(f, nivel)

        def inserir(w, nivel):
            if not nivel:
                l.addWidget(w)
            else:
                a, r = box(True, (nivel * 15, 0, 0, 0), 0)
                r.addWidget(w, 1)
                l.addWidget(a)

        def montar(bloco, nivel):
            for i, p in enumerate(bloco):
                ativo = self.bloco is bloco and self.i == i
                numero = len(self.cards)
                card = self.tipo_cartao(
                    p, numero, ativo, lambda i=i: self.escolher(i, bloco)
                )
                card.origem = (bloco, i)
                card.preparar_destino(self, bloco, i)
                card.detalhe.setText(self.detalhe(p))
                self.cards.append(card)
                self.posicoes[id(p)] = numero
                if ativo:
                    self.marcado = card
                inserir(card, nivel)
                for k in RAMOS.get(p["tipo"], ()):
                    cor = {"entao": "#007661", "senao": "#a2521b", "corpo": "#6351b8"}[
                        k
                    ]
                    faixa(p[k], f"{ROTULOS[k]}   ·   {len(p[k])}", cor, nivel + 1)
                    montar(p[k], nivel + 1)

        montar(self.passos, 0)
        if not n:
            l.addSpacing(52)
            l.addWidget(label("Comece com uma ação", "heading"), 0, Qt.AlignCenter)
            l.addWidget(
                label(
                    "Clique à esquerda ou arraste um passo para a faixa.", "hint", True
                ),
                0,
                Qt.AlignCenter,
            )
        faixa(self.passos, "Fluxo principal", "#4c689b", 0)
        l.addStretch()
        self.substituir_lista(area)
        self.propriedades()
        if hasattr(self, "repetir") and self.arquivo:
            self.modo_repeticao()

        def ajustar():
            self.lista.verticalScrollBar().setValue(anterior)
            if self.marcado:
                self.lista.ensureWidgetVisible(self.marcado, 0, 5)

        from PySide6.QtCore import QTimer

        QTimer.singleShot(0, ajustar)

    def atualizar_campo(self, k, valor):
        p = self.bloco[self.i]
        p[k] = valor
        self.marcado.detalhe.setText(self.detalhe(p))
        self.alterado()

    def modo_repeticao(self):
        explicito = por_linha(self.passos)
        self.repetir.setChecked(self.todos and not explicito)
        self.repetir.setEnabled(not explicito)
        self.repetir.setText(
            "Usando Para cada" if explicito else "Repetir por registro"
        )
