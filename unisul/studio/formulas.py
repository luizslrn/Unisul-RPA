"""Editor de expressões. A prévia e o executor usam o mesmo interpretador."""
import re
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QSyntaxHighlighter, QColor, QTextCursor, QShortcut
from PySide6.QtWidgets import (
    QDialog, QDialogButtonBox, QHBoxLayout, QVBoxLayout, QListWidget,
    QPlainTextEdit, QLabel, QLineEdit, QCompleter, QFileDialog,
)
from unisul.motor.expressoes import FUNCOES, METODOS, avaliar, dependencias, usa_arquivo
from unisul.studio.estilo import label

GUIA = {
    "Agora": 'Agora().Formatar("dd/MM/yyyy HH:mm")',
    "Hoje": "Hoje() + Dias(1)", "Data": 'Data("31/12/2026")',
    "Dias": "Dias(7)", "FormatarData": "FormatarData(Hoje())",
    "Formatar": 'Formatar(Agora(), "yyyy-MM-dd")',
    "EstaVazio": 'EstaVazio("  ")', "ParaDecimal": 'ParaDecimal("1.234,56")',
    "Numero": 'Numero("123,45")', "ParaInteiro": 'ParaInteiro("42")',
    "Moeda": "Moeda(123.4)", "Arredondar": "Arredondar(12.348)",
    "Contem": 'Contem("Unisul", "sul")', "ComecaCom": 'ComecaCom("AB12", "AB")',
    "TerminaCom": 'TerminaCom("nota.xml", ".xml")', "Limpar": 'Limpar("  texto  ")',
    "Maiusculas": 'Maiusculas("sul")', "Minusculas": 'Minusculas("SUL")',
    "Trecho": 'Trecho("Brasil", 0, 3)', "Trocar": 'Trocar("um", "u", "U")',
    "Concatenar": 'Concatenar("R$ ", Moeda(23))', "Texto": "Texto(25)",
    "Separar": 'Separar("SC,PR", ",")', "Juntar": 'Juntar(lista, " / ")',
    "Tamanho": 'Tamanho("SC")', "Unicos": "Unicos(lista)", "Somar": "Somar(lista)",
    "Quantidade": "Quantidade(lista)", "Item": 'Item(linha, "ID")',
    "Arquivo.Existe": 'Arquivo.Existe("dados.xlsx")',
}


class Cores(QSyntaxHighlighter):
    def highlightBlock(self, linha):
        for m in re.finditer(r"""(['"])(?:\\.|(?!\1).)*\1|{{[^}]+}}|\b\d+(?:\.\d+)?|\b\w+""", linha):
            s = m[0]
            cor = "#82387B" if s[0] in "'\"" else "#126554" if s[0].isdigit() else (
                "#BC1024" if s in FUNCOES or s in ("and", "or", "not", "True", "False", "Existe") else "#224469")
            self.setFormat(m.start(), len(s), QColor(cor))


class Formula(QDialog):
    def __init__(self, pai, texto, valores, nomes, tipo):
        super().__init__(pai)
        self.setWindowTitle("Editor de expressões")
        self.resize(780, 430)
        self.valores, self.tipo = valores, tipo
        self.nomes = set(nomes) | set(valores)
        self.pasta = None
        l = QVBoxLayout(self)
        l.addWidget(label("Expressão   ·   " + tipo, "heading"))
        linha = QHBoxLayout()
        l.addLayout(linha, 1)
        esquerda = QVBoxLayout()
        linha.addLayout(esquerda, 3)
        self.campo = QPlainTextEdit()
        self.campo.setAccessibleName("Expressão")
        self.campo.setStyleSheet("QPlainTextEdit{font:15px monospace; background:white; padding:10px; border:1px solid #BCC2CA}")
        self.cores = Cores(self.campo.document())
        esquerda.addWidget(self.campo)
        esquerda.addWidget(label("Ctrl+Espaço para sugestões   ·   Índices começam em zero", "hint"))
        self.resultado = QLabel()
        self.resultado.setTextFormat(Qt.PlainText)
        self.resultado.setWordWrap(True)
        self.resultado.setMaximumHeight(90)
        esquerda.addWidget(self.resultado)
        direita = QVBoxLayout()
        linha.addLayout(direita, 2)
        pesquisa = QLineEdit()
        pesquisa.setPlaceholderText("Função ou variável")
        direita.addWidget(pesquisa)
        self.lista = QListWidget()
        direita.addWidget(self.lista)
        self.ajuda = label("", "hint", True)
        self.ajuda.setTextFormat(Qt.PlainText)
        self.ajuda.setMinimumHeight(42)
        direita.addWidget(self.ajuda)
        self.opcoes = sorted(self.nomes | set(GUIA), key=str.casefold)
        def filtrar(termo):
            self.lista.clear()
            self.lista.addItems([k for k in self.opcoes if termo.casefold() in k.casefold()])
            self.lista.setCurrentRow(0)
        self.lista.currentTextChanged.connect(lambda k: self.ajuda.setText(
            GUIA.get(k, "Variável ou coluna • " + k) if k else ""))
        self.lista.itemDoubleClicked.connect(lambda i: self.inserir(i.text()))
        pesquisa.textChanged.connect(filtrar)
        filtrar("")
        self.sugestoes = QCompleter(self.opcoes, self)
        self.sugestoes.setWidget(self.campo)
        self.sugestoes.setCaseSensitivity(Qt.CaseInsensitive)
        self.sugestoes.activated.connect(self.inserir)
        QShortcut("Ctrl+Space", self.campo, activated=lambda: self.completar(True))
        botoes = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        self.aplicar = botoes.button(QDialogButtonBox.Ok)
        self.aplicar.setText("Aplicar")
        botoes.button(QDialogButtonBox.Cancel).setText("Cancelar")
        botoes.accepted.connect(self.accept)
        botoes.rejected.connect(self.reject)
        self.disco = botoes.addButton("Pasta para teste…", QDialogButtonBox.ActionRole)
        self.disco.clicked.connect(self.escolher)
        l.addWidget(botoes)
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.diagnostico)
        self.campo.setPlainText(texto)
        self.campo.moveCursor(QTextCursor.End)
        self.campo.textChanged.connect(self.editar)
        self.diagnostico()

    def escolher(self):
        self.pasta = QFileDialog.getExistingDirectory(self, "Testar dentro da pasta") or None
        self.diagnostico()

    def editar(self):
        self.aplicar.setEnabled(False)
        self.timer.start(180)
        self.completar()

    def completar(self, forcar=False):
        cursor = self.campo.textCursor()
        antes = cursor.block().text()[:cursor.positionInBlock()]
        prefixo = re.search(r"\w*$", antes)[0]
        base = antes[:len(antes)-len(prefixo)]
        candidatos = (["Existe"] if base.endswith("Arquivo.") else sorted(METODOS)
                      if base.endswith(".") else self.opcoes)
        if base.endswith('["') or base.endswith("['"):
            obj = re.search(r"(\w+)\[.$", base)
            valor = self.valores.get(obj[1]) if obj else None
            candidatos = list(map(str, valor)) if isinstance(valor, dict) else []
        if not forcar and len(prefixo) < 2 and not base.endswith("."):
            self.sugestoes.popup().hide()
            return
        self.sugestoes.model().setStringList(candidatos)
        self.sugestoes.setCompletionPrefix(prefixo)
        self.sugestoes.complete(self.campo.cursorRect())

    def inserir(self, nome):
        c = self.campo.textCursor()
        c.select(QTextCursor.WordUnderCursor)
        funcao = nome in GUIA or nome == "Existe"
        s = nome if funcao or nome.isidentifier() else "{{" + nome + "}}"
        c.insertText(s + ("()" if funcao else ""))
        if funcao and nome not in ("Agora", "Hoje"):
            c.movePosition(QTextCursor.Left)
        self.campo.setTextCursor(c)
        self.campo.setFocus()
        self.sugestoes.popup().hide()

    def texto(self):
        return self.campo.toPlainText().strip()

    def diagnostico(self):
        self.aplicar.setEnabled(False)
        self.disco.hide()
        try:
            s = self.texto()
            faltam = dependencias(s) - self.nomes
            self.disco.setVisible(usa_arquivo({"formula": s}))
            self.aplicar.setEnabled(True)
            if faltam:
                self.resultado.setText("Confira as entradas • " + ", ".join(sorted(faltam)))
                return
            valor = avaliar(s, self.valores, self.tipo, self.pasta)
            self.resultado.setText("Prévia local   ·   " + type(valor).__name__ + "\n" + str(valor)[:250])
        except Exception as exc:
            self.resultado.setText(str(exc))
