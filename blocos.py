"""Manipulação visual da árvore. Apenas arrastes internos são aceitos."""

from copy import deepcopy

from PySide6.QtCore import QMimeData, QPoint, Qt
from PySide6.QtGui import QColor, QContextMenuEvent, QDrag, QPainter, QPen
from PySide6.QtWidgets import QApplication, QInputDialog, QMenu, QPushButton

from estilo import box, label
from fluxo import NOMES, novo
from logica import (
    MAX_NIVEL,
    RAMOS,
    ROTULOS,
    altura,
    destino_valido,
    iterar,
    por_linha,
    sem_grupos,
    titulo_grupo,
)

MIME = "application/x-unisul-passo"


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
        m.setData(MIME, b"unisul")
        d.setMimeData(m)
        d.setPixmap(
            self.grab().scaledToWidth(min(215, self.width()), Qt.SmoothTransformation)
        )
        d.setHotSpot(self.inicio * min(1, 215 / self.width()))
        d.exec(Qt.MoveAction)


class Acao(Origem, QPushButton):
    def __init__(self, editor, tipo):
        super().__init__(NOMES[tipo])
        self.origem = tipo
        self.editor = editor
        self.setObjectName("item")
        self.setCursor(Qt.PointingHandCursor)
        self.clicked.connect(lambda: editor.adicionar(tipo))
        self.setToolTip("Clique para inserir ou arraste para o fluxo.")


class Destino:
    def preparar_destino(self, editor, bloco, indice=None):
        self.editor = editor
        self.bloco = bloco
        self.indice = indice
        self.soltar = None
        self.setAcceptDrops(True)

    def grupo(self):
        if self.indice is not None and self.bloco[self.indice]["tipo"] == "group":
            return self.bloco[self.indice]

    def selecionar_destino(self):
        editor = self.editor
        if editor.marcado is not self:
            editor.escolher(-1 if self.indice is None else self.indice, self.bloco)
        editor.marcado.setFocus()
        return editor

    def contextMenuEvent(self, evento):
        pos = evento.globalPos()
        if evento.reason() == QContextMenuEvent.Keyboard:
            pos = self.mapToGlobal(self.rect().center())
        evento.accept()
        editor = self.selecionar_destino()
        editor.menu_passo.popup(pos)

    def keyPressEvent(self, evento):
        # Os atalhos só valem quando uma linha do fluxo está em foco.
        tecla = evento.key()
        ctrl = evento.modifiers() == Qt.ControlModifier
        comando = None
        if ctrl and tecla == Qt.Key_V:
            comando = self.editor.colar
        elif self.indice is not None:
            if (
                self.grupo()
                and evento.modifiers() == Qt.NoModifier
                and tecla == Qt.Key_F2
            ):
                comando = self.editor.renomear_grupo
            elif (
                self.grupo()
                and evento.modifiers() == Qt.NoModifier
                and tecla in (Qt.Key_Left, Qt.Key_Right)
            ):
                if self.grupo()["recolhido"] == (tecla == Qt.Key_Right):
                    comando = self.editor.alternar_grupo
            elif ctrl and tecla == Qt.Key_D:
                comando = self.editor.duplicar
            elif ctrl and tecla == Qt.Key_C:
                comando = self.editor.copiar
            elif tecla == Qt.Key_Delete and evento.modifiers() == Qt.NoModifier:
                comando = self.editor.excluir
        if comando is None:
            return super().keyPressEvent(evento)
        evento.accept()
        if not evento.isAutoRepeat():
            self.selecionar_destino()
            comando()

    def dragEnterEvent(self, e):
        if (
            e.mimeData().hasFormat(MIME)
            and getattr(e.source(), "editor", None) is self.editor
        ):
            e.acceptProposedAction()

    def posicao(self, e):
        if self.indice is None:
            return len(self.bloco)
        if self.grupo() and 0.25 <= e.position().y() / self.height() <= 0.75:
            return "dentro"
        return self.indice + int(e.position().y() >= self.height() / 2)

    def dragMoveEvent(self, e):
        self.soltar = self.posicao(e)
        self.update()
        lista = self.editor.lista
        y = self.mapTo(lista.viewport(), e.position().toPoint()).y()
        barra = lista.verticalScrollBar()
        if y < 25:
            barra.setValue(barra.value() - 14)
        if y > lista.viewport().height() - 25:
            barra.setValue(barra.value() + 14)
        e.acceptProposedAction()

    def dragLeaveEvent(self, e):
        self.soltar = None
        self.update()
        e.accept()

    def dropEvent(self, e):
        self.soltar = None
        self.update()
        origem = e.source()
        if getattr(origem, "editor", None) is not self.editor:
            return
        destino, pos = self.bloco, self.posicao(e)
        if pos == "dentro":
            destino = self.grupo()["acoes"]
            pos = len(destino)
        if self.editor.transferir(origem.origem, destino, pos):
            e.acceptProposedAction()

    def guias(self, p):
        p.setPen(QPen(QColor("#DADADD"), 1))
        for x in self.trilhos:
            p.drawLine(x, 0, x, self.height())
        if self.soltar is not None:
            p.setPen(QPen(QColor("#DB1726"), 3))
            if self.soltar == "dentro":
                p.drawRect(self.rect().adjusted(2, 2, -2, -2))
                return
            y = 1 if self.soltar == self.indice else self.height() - 2
            p.drawLine(0, y, self.width(), y)


class Faixa(Destino, QPushButton):
    def __init__(self, editor, bloco, titulo, trilhos):
        super().__init__()
        self.titulo = titulo
        self.trilhos = trilhos
        self.setAccessibleName(titulo)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip("Solte aqui ou clique e escolha uma ação à esquerda.")
        self.setFixedHeight(39 if not trilhos else 32)
        self.ativo = bloco is editor.bloco and editor.i < 0
        self.preparar_destino(editor, bloco)
        self.clicked.connect(lambda: editor.escolher(-1, bloco))

    def paintEvent(self, event):
        p = QPainter(self)
        h = self.height()
        destaque = (
            self.ativo
            or self.underMouse()
            or self.hasFocus()
            or self.soltar is not None
        )
        p.fillRect(
            self.rect(),
            QColor("#FFF0F1" if destaque else "#F9F9FA" if self.trilhos else "#FFFFFF"),
        )
        p.setPen(QColor("#EBEBED"))
        if self.trilhos:
            p.drawLine(0, h - 1, self.width(), h - 1)
        cor = QColor("#C31322" if destaque else "#55555C")
        if self.trilhos:
            x = self.trilhos[-1] + 15
            p.setPen(QPen(QColor("#CBCBD0"), 1))
            p.drawLine(self.trilhos[-1], h // 2, x - 5, h // 2)
            self.guias(p)
        else:
            x = 18
            self.guias(p)
        font = p.font()
        font.setPixelSize(12)
        font.setWeight(font.Weight.DemiBold)
        p.setFont(font)
        p.setPen(cor)
        mensagem = self.titulo if self.trilhos else "Adicionar ao fluxo principal"
        p.drawText(
            self.rect().adjusted(x if self.trilhos else x + 23, 0, -18, 0),
            Qt.AlignLeft | Qt.AlignVCenter,
            mensagem,
        )
        if destaque or not self.trilhos:
            centro = QPoint(self.width() - 24 if self.trilhos else 24, h // 2)
            p.setPen(QPen(cor, 1.5))
            p.drawLine(centro - QPoint(5, 0), centro + QPoint(5, 0))
            p.drawLine(centro - QPoint(0, 5), centro + QPoint(0, 5))
        p.end()


class Arvore:
    def criar_menu_passo(self, pai):
        m = QMenu(pai)

        def item(texto, fn, atalho=None):
            a = m.addAction(texto)
            if atalho:
                a.setShortcut(atalho)
                a.setShortcutContext(Qt.WidgetShortcut)
            a.triggered.connect(lambda _=False: fn())
            return a

        if self.i >= 0:
            p = self.bloco[self.i]
            if p["tipo"] == "group":
                item("Renomear", self.renomear_grupo, "F2")
                item("Expandir" if p["recolhido"] else "Recolher", self.alternar_grupo)
                item("Adicionar ao grupo", lambda: self.selecionar_ramo("acoes"))
                dentro = item("Colar dentro", self.colar_dentro)
                dentro.setEnabled(self.copia_passo is not None)
                m.aboutToShow.connect(
                    lambda: dentro.setEnabled(self.copia_passo is not None)
                )
                m.addSeparator()
            item("Duplicar", self.duplicar, "Ctrl+D")
            item("Copiar", self.copiar, "Ctrl+C")
        colar = item("Colar", self.colar, "Ctrl+V")
        colar.setEnabled(self.copia_passo is not None)
        m.aboutToShow.connect(lambda: colar.setEnabled(self.copia_passo is not None))
        if self.i >= 0:
            m.addSeparator()
            item("Mover para cima", lambda: self.mover(-1)).setEnabled(self.i > 0)
            item("Mover para baixo", lambda: self.mover(1)).setEnabled(
                self.i + 1 < len(self.bloco)
            )
            item("Mover para outro bloco", self.mudar_bloco)
            m.addSeparator()
            item("Excluir passo", self.excluir, "Del")
        return m

    def renomear_grupo(self):
        self.nome_grupo.setFocus()
        self.nome_grupo.selectAll()

    def alternar_grupo(self):
        self.alternar_em(self.bloco, self.i)

    def alternar_em(self, bloco, i):
        p = bloco[i]
        p["recolhido"] = not p["recolhido"]
        self.alterado()
        self.escolher(i, bloco)

    def colar_dentro(self):
        if self.copia_passo is not None:
            self.adicionar_copia(self.copia_passo, dentro=True)

    def copiar(self):
        if self.i < 0:
            return
        self.copia_passo = deepcopy(self.bloco[self.i])
        self.estado.setStyleSheet("")
        self.estado.setText(f"Copiado • {NOMES[self.copia_passo['tipo']]}")

    def duplicar(self):
        if self.i >= 0:
            self.adicionar_copia(self.bloco[self.i], "Duplicado")

    def colar(self):
        if self.copia_passo is not None:
            self.adicionar_copia(self.copia_passo)

    def adicionar_copia(self, passo, resultado="Colado", dentro=False):
        destino = self.bloco[self.i]["acoes"] if dentro else self.bloco
        # O bloco fiscal é único por fluxo, inclusive em cópias entre fluxos.
        fiscais = [p for p in iterar([passo]) if p["tipo"] == "nfe"]
        if fiscais and (
            len(fiscais) != 1
            or not any(q is fiscais[0] for q in sem_grupos([passo]))
            or not self.nivel_principal(destino)
            or por_linha(self.passos)
        ):
            self.aviso(
                "Use um único Para cada NF-e no fluxo principal, sem outro laço de planilha."
            )
            return
        if por_linha([passo]) and any(p["tipo"] == "nfe" for p in iterar(self.passos)):
            self.aviso("O fluxo com Para cada NF-e já percorre a planilha.")
            return
        pos = self.i + 1 if self.i >= 0 and not dentro else len(destino)
        if self.transferir(deepcopy(passo), destino, pos):
            self.estado.setStyleSheet("")
            self.estado.setText(f"{resultado} • {NOMES[passo['tipo']]}")

    def nivel_principal(self, destino):
        def procurar(bloco):
            return bloco is destino or any(
                procurar(p["acoes"]) for p in bloco if p["tipo"] == "group"
            )

        return procurar(self.passos)

    def destinos(self):
        def visitar(bloco, prefixo, nivel):
            yield bloco, prefixo or "Fluxo principal", nivel
            for i, p in enumerate(bloco, 1):
                for k in RAMOS.get(p["tipo"], ()):
                    titulo = titulo_grupo(p) if k == "acoes" else ROTULOS[k]
                    yield from visitar(p[k], f"{prefixo} {i} · {titulo} /", nivel + 1)

        yield from visitar(self.passos, "", 0)

    def transferir(self, origem, destino, pos):
        adicionando = isinstance(origem, (str, dict))
        if isinstance(origem, str):
            p = novo(origem)
        elif isinstance(origem, dict):
            p = origem
        else:
            p = origem[0][origem[1]]
        if not destino_valido(p, destino):
            self.estado.setText("Um bloco não pode ser inserido dentro de si mesmo.")
            return False
        nivel = next(n for b, _, n in self.destinos() if b is destino)
        if nivel + altura([p]) > MAX_NIVEL or (
            adicionando
            and sum(1 for _ in iterar(self.passos)) + sum(1 for _ in iterar([p])) > 500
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
        self.marcado.setFocus()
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
                "Crie um bloco Atividades, Se / Senão ou Para cada para mover passos entre blocos."
            )
            return
        escolha, ok = QInputDialog.getItem(
            self, "Mover passo", "Adicionar ao fim de", list(itens), 0, False
        )
        if ok:
            dest = itens[escolha]
            self.transferir((self.bloco, self.i), dest, len(dest))

    def excluir(self):
        if self.i < 0:
            return
        p = self.bloco[self.i]
        if any(p[k] for k in RAMOS.get(p["tipo"], ())) and not self.confirmar(
            "Excluir bloco", "Excluir também todas as ações dentro deste bloco?"
        ):
            return
        self.bloco.pop(self.i)
        self.i = min(self.i, len(self.bloco) - 1)
        self.alterado()
        self.atualizar()
        self.marcado.setFocus()

    def escolher(self, i, bloco=None):
        self.bloco = self.passos if bloco is None else bloco
        self.i = i
        self.atualizar()
        self.marcado.setFocus()

    def selecionar_ramo(self, k):
        self.escolher(-1, self.bloco[self.i][k])

    def atualizar(self):
        anterior = self.lista.verticalScrollBar().value()
        self.posicoes = {id(p): i for i, p in enumerate(iterar(self.passos))}
        n = len(self.posicoes)
        self.contagem.setText("1 passo" if n == 1 else f"{n} passos")
        area, coluna = box(False, (0, 0, 4, 18), 0, "central")
        quadro, l = box(False, (1, 6, 1, 6), 0, "sheet")
        coluna.addWidget(quadro)
        coluna.addStretch()
        self.cards = []
        self.titulos = {}
        self.marcado = None

        def faixa(bloco, titulo, trilhos):
            f = Faixa(self, bloco, titulo, trilhos)
            self.titulos[id(bloco)] = titulo
            if self.bloco is bloco and self.i < 0:
                self.marcado = f
            l.addWidget(f)

        def montar(bloco, trilhos):
            for i, p in enumerate(bloco):
                ativo = self.bloco is bloco and self.i == i
                numero = self.posicoes[id(p)]
                card = self.tipo_cartao(
                    p, numero, ativo, lambda i=i: self.escolher(i, bloco)
                )
                card.origem = (bloco, i)
                card.trilhos = trilhos
                card.preparar_destino(self, bloco, i)
                card.detalhe = self.detalhe(p)
                card.setToolTip(card.detalhe)
                self.cards.append(card)
                if ativo:
                    self.marcado = card
                l.addWidget(card)
                if p["tipo"] == "group":
                    # Ao mover uma ação para um grupo fechado, revele o destino selecionado.
                    if p["recolhido"] and not destino_valido(p, self.bloco):
                        p["recolhido"] = False
                    card.configurar_grupo(p)
                    if p["recolhido"]:
                        continue
                for k in RAMOS.get(p["tipo"], ()):
                    filhos = trilhos + [57 + len(trilhos) * 20]
                    qtd = len(p[k])
                    faixa(
                        p[k],
                        ROTULOS[k]
                        if k == "acoes"
                        else ROTULOS[k]
                        + "    ·    "
                        + ("1 ação" if qtd == 1 else f"{qtd} ações"),
                        filhos,
                    )
                    montar(p[k], filhos)

        montar(self.passos, [])
        if len(self.cards) < n:
            self.contagem.setText(f"{len(self.cards)} de {n} passos")
        if not n:
            l.addSpacing(52)
            l.addWidget(label("Comece com uma ação", "heading"), 0, Qt.AlignCenter)
            l.addSpacing(8)
            ajuda = label("Clique em uma ação ou arraste-a para cá.", "hint", True)
            ajuda.setAlignment(Qt.AlignCenter)
            ajuda.setMinimumHeight(42)
            l.addWidget(ajuda)
            l.addSpacing(52)
        faixa(self.passos, "Fluxo principal", [])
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
        self.marcado.detalhe = self.detalhe(p)
        if k == "titulo":
            self.marcado.atualizar_titulo(p)
        else:
            self.marcado.setToolTip(self.marcado.detalhe)
        self.marcado.update()
        self.alterado()

    def modo_repeticao(self):
        explicito = por_linha(self.passos)
        self.repetir.setChecked(self.todos and not explicito)
        self.repetir.setVisible(not explicito)
        self.repetir.setEnabled(not explicito)
        self.repetir.setText(
            "Usando Para cada" if explicito else "Repetir por registro"
        )
