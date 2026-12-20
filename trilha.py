import copy
import json
import os
import sys
from pathlib import Path

from PySide6.QtCore import QPoint, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPalette, QPen, QPixmap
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
    QMessageBox,
    QPlainTextEdit,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QVBoxLayout,
)

from aplicativo import abrir_programa, executavel
from estilo import CORES, CSS, botao, box, icone, label
from executar import OCR, Execucao
from fluxo import NOMES, TECLAS, expandir, ler, novo, validar
from janelas import Formulario, Seletor, tabela
from tela import captura, detectar, reconhecer

EXEMPLO = Path(__file__).resolve().parent / "exemplos" / "contatos.csv"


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
    if t == "app":
        if not p["caminho"]:
            return "Escolha um programa"
        arquivo = Path(p["caminho"]).name
        return (
            curto(arquivo, 21)
            + "   ·   "
            + ("1 vez" if p["uma_vez"] else "Por registro")
        )
    if t == "ocr":
        return (p["texto"] or "Defina um texto") + "   ·   OCR"
    if t == "click":
        return (
            ("X   %d     Y   %d" % tuple(p["ponto"]))
            if p["ponto"]
            else "Selecione um ponto"
        )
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


class Cartao(QFrame):
    def __init__(self, p, indice, atual, clicar):
        super().__init__()
        self.clicar = clicar
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(70)
        self.setObjectName("card")
        self.setStyleSheet(
            "QFrame#card{border:1px solid "
            + ("#3b6fea;background:#f4f7ff" if atual else "#dfe5ef;background:white")
            + ";border-radius:11px} QFrame#card:hover{border-color:#789df0}"
        )
        from PySide6.QtWidgets import QHBoxLayout

        l = QHBoxLayout(self)
        l.setContentsMargins(14, 6, 16, 6)
        l.setSpacing(13)
        t = p["tipo"]
        img = label("")
        img.setAlignment(Qt.AlignCenter)
        img.setFixedSize(38, 38)
        img.setStyleSheet(f"background:#16{CORES[t][1:]};border-radius:9px")
        img.setPixmap(icone(t, n=22).pixmap(22, 22))
        l.addWidget(img)
        txt, lay = box(gap=1)
        lay.addWidget(label(NOMES[t], "title"))
        self.detalhe = label(curto(resumo(p)), "sub")
        self.detalhe.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        lay.addWidget(self.detalhe)
        l.addWidget(txt, 1)
        l.addWidget(
            label(f"{indice + 1:02}", "pill" if atual else "section"),
            0,
            Qt.AlignVCenter,
        )

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.clicar()


class Editor(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Trilha[*]  •  Estúdio de automação")
        self.setWindowIcon(icone("logo", "#285deb", 44))
        geo = QApplication.primaryScreen().availableGeometry()
        self.resize(min(geo.width() - 16, 1160), min(geo.height() - 44, 790))
        self.setMinimumSize(920, 590)
        self.ocupado = self.sujo = False
        self.arquivo = None
        self.logs = []
        self.form = None
        raiz, layout = box(gap=0)
        self.setCentralWidget(raiz)
        topo, barra = box(True, (22, 13, 20, 13), 10, "top")
        brand = label("")
        brand.setPixmap(icone("logo", "white", 28).pixmap(28, 28))
        brand.setStyleSheet("background:#295cda;padding:4px;border-radius:10px")
        barra.addWidget(brand)
        barra.addWidget(label("Trilha", "brand"))
        barra.addSpacing(10)
        barra.addWidget(label("Estúdio de automação", "hint"))
        barra.addStretch()
        for s, ic, f in [
            ("Novo", "plus", self.novo),
            ("Abrir", "open", self.abrir),
            ("Salvar", "save", self.salvar),
        ]:
            barra.addWidget(botao(" " + s, ic, f, "flat"))
        barra.addSpacing(5)
        self.run = botao(" Executar", "run", self.executar, "primary")
        barra.addWidget(self.run)
        layout.addWidget(topo)
        corpo, main = box(True, gap=0)
        layout.addWidget(corpo, 1)
        self.esquerda = rolagem()
        self.esquerda.setFixedWidth(224)
        main.addWidget(self.esquerda)
        centro, self.meio = box(False, (22, 17, 22, 0), 8, "central")
        main.addWidget(centro, 1)
        titulo, linha = box(True, gap=5)
        self.nome = QLineEdit()
        self.nome.setMaxLength(80)
        self.nome.setObjectName("name")
        self.nome.setPlaceholderText("Nome do fluxo")
        self.nome.textEdited.connect(self.alterado)
        linha.addWidget(self.nome, 1)
        self.contagem = label("", "sub")
        linha.addWidget(self.contagem)
        self.meio.addWidget(titulo)
        self.demo = QCheckBox("Usar formulário de teste")
        self.demo.setToolTip("Abre o formulário local e limita a automação a ele.")
        self.demo.clicked.connect(self.trocar_demo)
        self.meio.addWidget(self.demo)
        self.lista = rolagem()
        self.meio.addWidget(self.lista, 1)
        self.direita = rolagem()
        self.direita.setFixedWidth(302)
        main.addWidget(self.direita)
        base, rodape = box(True, (19, 4, 15, 4), 12, "foot")
        self.estado = label("●   Pronto", "green")
        self.estado.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        rodape.addWidget(self.estado, 1)
        rodape.addWidget(label("Segure Esc para parar", "sub"))
        rodape.addWidget(botao(" Histórico", "log", self.historico, "flat"))
        layout.addWidget(base)
        self.exemplo()

    def aviso(self, texto):
        m = QMessageBox(self)
        m.setTextFormat(Qt.PlainText)
        m.setWindowTitle("Trilha")
        m.setText(str(texto))
        m.exec()

    def alterado(self, *_):
        self.sujo = True
        self.setWindowModified(True)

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
            QApplication.quit()

    def definir(self, nome, passos, demo=False, arquivo=None, todos=True):
        dados = ler(arquivo) if arquivo else []
        self.nome.setText(nome)
        self.passos, self.arquivo, self.dados = passos, arquivo, dados
        self.todos = todos
        self.demo.setChecked(demo)
        self.i = len(passos) - 1
        self.sujo = False
        self.setWindowModified(False)
        self.lateral()
        self.atualizar()
        self.estado.setText("●   Pronto")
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
        path, _ = QFileDialog.getSaveFileName(
            self, "Salvar fluxo", "fluxo.json", "Fluxo (*.json)"
        )
        if not path:
            return
        if not path.lower().endswith(".json"):
            path += ".json"
        try:
            arq = None
            if self.arquivo:
                try:
                    arq = os.path.relpath(self.arquivo, Path(path).parent)
                except ValueError:
                    arq = str(self.arquivo)
            data = dict(
                versao=1,
                nome=self.nome.text(),
                passos=self.passos,
                teste=self.demo.isChecked(),
                planilha=arq,
                todos=self.todos,
            )
            Path(path).write_text(
                json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            self.sujo = False
            self.setWindowModified(False)
            self.estado.setText("●   Fluxo salvo")
        except Exception as exc:
            self.aviso(exc)

    def abrir(self):
        if not self.continuar():
            return
        path, _ = QFileDialog.getOpenFileName(self, "Abrir fluxo", "", "Fluxo (*.json)")
        if not path:
            return
        try:
            d = json.loads(Path(path).read_text(encoding="utf-8"))
            if (
                d["versao"] != 1
                or type(d["teste"]) != bool
                or type(d["todos"]) != bool
                or not isinstance(d["nome"], str)
            ):
                raise ValueError("Formato incompatível.")
            validar(d["passos"], False)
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
            if d["planilha"] and not arq:
                self.aviso(
                    "Fluxo aberto sem dados. Importe a planilha antes de executar."
                )
        except Exception as exc:
            self.aviso(f"Falha ao abrir o fluxo. {exc}")

    def importar(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Escolher planilha", "", "Dados (*.csv *.xlsx)"
        )
        if path:
            try:
                self.dados = ler(path)
                self.arquivo = Path(path)
                self.todos = False
                self.alterado()
                self.lateral()
                self.propriedades()
            except Exception as exc:
                self.aviso(exc)

    def remover_dados(self):
        self.dados, self.arquivo = [], None
        self.alterado()
        self.lateral()
        self.propriedades()

    def lateral(self):
        painel, l = box(False, (16, 23, 15, 16), 4, "side")
        l.addWidget(label("AÇÕES", "section"))
        l.addSpacing(5)
        for k, t in NOMES.items():
            l.addWidget(botao("  " + t, k, lambda k=k: self.adicionar(k), "item"))
        l.addSpacing(18)
        l.addWidget(label("DADOS", "section"))
        l.addSpacing(7)
        if self.arquivo:
            a, r = box(True, gap=2)
            r.addWidget(
                botao(" " + curto(self.arquivo.name, 14), "table", self.amostra, "flat")
            )
            r.addStretch()
            r.addWidget(
                botao("", "close", self.remover_dados, "flat", "Remover planilha")
            )
            l.addWidget(a)
            l.addWidget(
                label(
                    f"{len(self.dados)} registros  ·  {len(self.dados[0])} colunas",
                    "sub",
                )
            )
            c = QCheckBox("Repetir por registro")
            c.setChecked(self.todos)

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
        l.addSpacing(16)
        l.addWidget(botao(" Carregar exemplo", "demo", self.exemplo, "accent"))
        substituir(self.esquerda, painel)

    def amostra(self):
        self.dialogo("Primeiros registros", tabela(self.dados[:100]))

    def dialogo(self, titulo, conteudo):
        d = QDialog(self)
        d.setWindowTitle("Trilha")
        d.resize(600, 380)
        l = QVBoxLayout(d)
        l.setContentsMargins(20, 20, 20, 20)
        l.setSpacing(14)
        l.addWidget(label(titulo, "heading", True))
        l.addWidget(conteudo, 1)
        l.addWidget(botao("Fechar", None, d.accept), 0, Qt.AlignRight)
        d.exec()

    def historico(self):
        w = QPlainTextEdit()
        w.setReadOnly(True)
        w.setPlainText("\n".join(self.logs) or "Nenhuma execução nesta sessão.")
        self.dialogo("Histórico da última execução", w)

    def adicionar(self, t):
        self.i += 1
        self.passos.insert(self.i, novo(t))
        self.alterado()
        self.atualizar()

    def mover(self, delta):
        j = self.i + delta
        if 0 <= j < len(self.passos):
            self.passos.insert(j, self.passos.pop(self.i))
            self.i = j
            self.alterado()
            self.atualizar()

    def excluir(self):
        self.passos.pop(self.i)
        self.i = min(self.i, len(self.passos) - 1)
        self.alterado()
        self.atualizar()

    def escolher(self, i):
        self.i = i
        self.atualizar()

    def detalhe(self, p):
        if self.demo.isChecked():
            if p["tipo"] == "click" and not p["ponto"]:
                return "Campo Nome   ·   Teste"
            if p["tipo"] == "ocr" and not p["area"]:
                return curto(p["texto"], 22) + "   ·   OCR local"
        return curto(resumo(p))

    def atualizar(self):
        barra = self.lista.verticalScrollBar()
        anterior = barra.value()
        self.contagem.setText(
            "1 passo" if len(self.passos) == 1 else f"{len(self.passos)} passos"
        )
        area, l = box(False, (4, 10, 4, 15), 0, "central")
        self.cards = []
        for i, p in enumerate(self.passos):
            if i:
                link = label("")
                link.setFixedSize(2, 15)
                link.setStyleSheet("background:#b9c9e1;margin:0")
                l.addWidget(link, 0, Qt.AlignHCenter)
            card = Cartao(p, i, i == self.i, lambda i=i: self.escolher(i))
            card.detalhe.setText(self.detalhe(p))
            self.cards.append(card)
            l.addWidget(card)
        if not self.passos:
            l.addStretch()
            l.addWidget(label("Comece com uma ação", "heading"), 0, Qt.AlignCenter)
            l.addSpacing(10)
            l.addWidget(
                label("Escolha um item no menu à esquerda.", "hint"), 0, Qt.AlignCenter
            )
        else:
            l.addSpacing(18)
            l.addWidget(
                label("As ações entram após o passo selecionado.", "sub"),
                0,
                Qt.AlignCenter,
            )
        l.addStretch()
        substituir(self.lista, area)

        def ajustar():
            barra.setValue(anterior)
            if self.cards:
                self.lista.ensureWidgetVisible(self.cards[self.i], 0, 8)

        QTimer.singleShot(0, ajustar)
        self.propriedades()

    def atualizar_campo(self, k, valor):
        p = self.passos[self.i]
        p[k] = valor
        self.cards[self.i].detalhe.setText(self.detalhe(p))
        self.alterado()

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
            path = executavel(self.passos[self.i]["caminho"])
            if not self.confirmar(
                "Testar abertura",
                f"Abrir este programa agora?\n\n{path}\n\nOs demais passos não serão executados.",
            ):
                return
            nome = abrir_programa(str(path))
            self.estado.setText("●   Abertura solicitada • " + nome)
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
        painel, l = box(False, (19, 23, 18, 20), 10, "right")
        l.addWidget(label("PROPRIEDADES", "section"))
        l.addSpacing(3)
        if self.i < 0:
            l.addWidget(label("Selecione um passo para configurar.", "hint", True))
            l.addStretch()
            substituir(self.direita, painel)
            return
        p = self.passos[self.i]
        t = p["tipo"]
        l.addWidget(label(NOMES[t], "heading"))
        a, r = box(True, gap=1)
        r.addWidget(label(f"Passo {self.i + 1:02}", "sub"))
        r.addStretch()
        for nome, fn, dica in [
            ("up", lambda: self.mover(-1), "Mover para cima"),
            ("down", lambda: self.mover(1), "Mover para baixo"),
            ("remove", self.excluir, "Excluir passo"),
        ]:
            b = botao("", nome, fn, "flat", dica)
            r.addWidget(b)
        l.addWidget(a)

        def combo(titulo, itens, idx, fn):
            l.addWidget(label(titulo, "title"))
            w = QComboBox()
            w.addItems(itens)
            w.setCurrentIndex(idx)
            w.currentIndexChanged.connect(fn)
            l.addWidget(w)

        if t == "app":
            self.propriedades_app(l, p)
        if t in ("ocr", "fill"):
            l.addWidget(
                label(
                    "Texto a localizar" if t == "ocr" else "Conteúdo do campo", "title"
                )
            )
            self.valor = QLineEdit(p["texto"])
            self.valor.setMaxLength(4096)
            self.valor.setPlaceholderText(
                "Ex. Salvar" if t == "ocr" else "Texto ou {{Coluna}}"
            )
            self.valor.textChanged.connect(lambda s: self.atualizar_campo("texto", s))
            l.addWidget(self.valor)
            if self.dados:
                cols = list(self.dados[0])

                def inserir(i):
                    if i:
                        self.valor.insert("{{" + cols[i - 1] + "}}")
                        coluna.setCurrentIndex(0)
                        self.valor.setFocus()

                coluna = QComboBox()
                coluna.setMinimumWidth(0)
                coluna.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
                coluna.addItems(["Inserir coluna…"] + cols)
                coluna.activated.connect(inserir)
                l.addWidget(coluna)
        if t == "ocr":
            l.addWidget(
                botao(
                    " Indicar texto na tela",
                    "target",
                    lambda: self.selecionar("texto"),
                    "accent",
                )
            )
            l.addSpacing(7)
            l.addWidget(label("Área de busca", "title"))
            l.addWidget(
                label(
                    ("%d, %d   ·   %d × %d px" % tuple(p["area"]))
                    if p["area"]
                    else (
                        "Botão do formulário de teste"
                        if self.demo.isChecked()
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
            l.addWidget(botao(" Testar sem clicar", "target", self.testar))
            info, il = box(False, 12, 5, "info")
            il.addWidget(label("OCR local", "title"))
            il.addWidget(
                label(
                    "Arraste sobre as palavras desejadas. A cada execução, o Trilha procura esse texto na área de busca.",
                    "hint",
                    True,
                )
            )
            l.addWidget(info)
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
            combo(
                "Tipo de clique",
                ["Simples", "Duplo", "Botão direito"],
                p["modo"],
                lambda i: self.atualizar_campo("modo", i),
            )
        elif t == "fill":
            check = QCheckBox("Substituir texto existente")
            check.setChecked(p["substituir"])
            check.clicked.connect(lambda b: self.atualizar_campo("substituir", b))
            l.addWidget(check)
            l.addWidget(
                label(
                    "Use um clique ou Tab antes deste passo para focar o campo. O texto será colado com Ctrl+V.",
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
        l.addStretch()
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
                self.seletor = Seletor(img, k == "ponto")
                self.seletor.pronto.connect(lambda v: self.receber(k, v, img))
                self.seletor.show()
                self.seletor.raise_()
                self.seletor.activateWindow()
            except Exception as erro:
                self.voltar()
                self.aviso(erro)

        QTimer.singleShot(420, iniciar)

    def receber(self, k, v, img):
        self.seletor.deleteLater()
        self.voltar()
        if v is None:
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
            self.estado.setText("●   Texto lido • confira o resultado")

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
            self.estado.setText("Verifique o alvo de OCR")
            self.aviso(exc)

    def preparar(self, fn):
        self.ocupado = True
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
                passos = copy.deepcopy(self.passos)
                if self.form:
                    for p in passos:
                        if p["tipo"] == "click" and p["ponto"] is None:
                            x, y, w, h = self.form.local(self.form.campos[0])
                            p["ponto"] = [x + w // 2, y + h // 2]
                        if p["tipo"] == "ocr" and p["area"] is None:
                            x, y, w, h = self.form.local(self.form.btn)
                            p["area"] = [x + 8, y + 6, w - 16, h - 12]
                fn(passos)
            except Exception as exc:
                if self.form:
                    self.form.close()
                    self.form = None
                self.voltar()
                self.aviso(exc)

        QTimer.singleShot(510, executar)

    def testar(self):
        def iniciar(passos):
            p = passos[self.i]
            alvo = expandir(p, self.dados[0] if self.dados else {})
            img = captura(p["area"])

            def mostrar(resultado):
                ret, conf = resultado
                pos = ret.center() + QPoint(p["dx"], p["dy"])
                origem = QPoint(*p["area"][:2]) if p["area"] else QPoint(0, 0)
                centro = origem + pos
                if not captura().rect().contains(centro):
                    raise ValueError("Ajuste fora da tela.")
                pin = QPainter(img)
                pin.setPen(QPen(QColor("#245af0"), 2))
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

            self.aguardar(OCR.submit(detectar, img, alvo), mostrar)

        self.preparar(iniciar)

    def executar(self):
        dados = self.dados if self.todos else self.dados[:1]
        dados = dados or [{}]
        apps = [(i, p) for i, p in enumerate(self.passos, 1) if p["tipo"] == "app"]
        if apps and self.demo.isChecked():
            self.aviso(
                "O formulário de teste não abre outros programas. Crie um fluxo em Novo ou desmarque Usar formulário de teste."
            )
            return
        if not self.demo.isChecked():
            try:
                validar(self.passos)
            except Exception as exc:
                self.aviso(exc)
                return
            msg = (
                f"Executar {len(self.passos)} passo(s) para {len(dados)} registro(s)?\n\n"
                "O editor vai se ocultar. Você terá 3 segundos para focar a janela de destino. "
                "O fluxo controla o mouse e o teclado e pode substituir a área de transferência.\n\n"
                "Segure Esc para interromper."
            )
            if apps:
                msg += "\n\nConfira os programas que serão iniciados.\n"
                for indice, passo in apps:
                    vezes = 1 if passo["uma_vez"] else len(dados)
                    msg += f"\nPasso {indice} • {vezes}× • {passo['caminho']}\n"
            if not self.confirmar("Executar na área de trabalho", msg):
                return

        def iniciar(passos):
            self.job = Execucao(
                passos, dados, self.form.proteger if self.form else None
            )
            self.job.fim.connect(self.terminar)
            self.job.iniciar(0.45 if self.form else 3)

        self.preparar(iniciar)

    def terminar(self, ok, msg):
        registros = None
        if self.form:
            registros = self.form.registros
            self.form.close()
            self.form = None
        self.logs = self.job.historico + [msg]
        self.voltar()
        self.estado.setText(("●   " if ok else "⚠   ") + msg)
        self.estado.setStyleSheet("color:" + ("#007565" if ok else "#b43c2b"))
        if not ok:
            self.aviso(msg)
        elif registros is not None:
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
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.styleHints().setColorScheme(Qt.ColorScheme.Light)
    pal = app.palette()
    pal.setColor(QPalette.Window, QColor("white"))
    pal.setColor(QPalette.Base, QColor("white"))
    pal.setColor(QPalette.Text, QColor("#19283f"))
    pal.setColor(QPalette.Highlight, QColor("#295cda"))
    app.setPalette(pal)
    app.setStyleSheet(CSS)
    app.setQuitOnLastWindowClosed(False)
    return app


if __name__ == "__main__":
    app = criar_app()
    if sys.platform.startswith("linux") and (
        os.getenv("XDG_SESSION_TYPE") == "wayland" or app.platformName() != "xcb"
    ):
        QMessageBox.warning(
            None,
            "Trilha",
            "Use uma sessão Linux X11/Xorg para permitir captura e automação da tela.",
        )
        sys.exit(1)
    editor = Editor()
    editor.show()
    sys.exit(app.exec())
