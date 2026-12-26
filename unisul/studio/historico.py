"""Painel das execuções da aba e do arquivo opcional deste usuário."""

from sqlite3 import Error
from PySide6.QtCore import QAbstractTableModel, QSettings, Qt, QSignalBlocker
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLineEdit,
    QTableView,
    QVBoxLayout,
    QWidget,
    QHeaderView,
    QAbstractItemView,
)
from unisul.dados.registros import ArquivoLogs, COLUNAS, NIVEIS, exportar
from unisul.studio.estilo import botao, label


def preferencias():
    return QSettings("Unisul", "RPA")


def automatico():
    return preferencias().value("historico/guardar", False, type=bool)


def concluir(editor, ok, msg):
    h = editor.job.historico
    editor.eventos = list(getattr(h, "eventos", []))
    if automatico() and editor.eventos:
        try:
            ArquivoLogs().salvar(editor.nome.text(), h, ok)
        except (Error, OSError) as exc:
            msg += f" • Falha ao salvar histórico local. {exc}"
    editor.logs = h + [msg]
    return msg


class Modelo(QAbstractTableModel):
    def __init__(self, pai):
        super().__init__(pai)
        self.itens = []

    def rowCount(self, parent=None):
        return len(self.itens)

    def columnCount(self, parent=None):
        return len(COLUNAS)

    def headerData(self, i, orientacao, role):
        if role == Qt.DisplayRole and orientacao == Qt.Horizontal:
            return COLUNAS[i]

    def data(self, index, role):
        if not index.isValid():
            return None
        evento = self.itens[index.row()]
        i = index.column()
        if role == Qt.DisplayRole:
            return evento.hora[11:23] if i == 0 else evento.campos()[i]
        if role == Qt.ToolTipRole:
            return evento.campos()[i]
        if role == Qt.ForegroundRole and i == 1:
            return QColor(
                {
                    "Error": "#ba1526",
                    "Fatal": "#96091a",
                    "Warn": "#945800",
                    "Trace": "#666973",
                }.get(evento.nivel, "#23482f")
            )


class PainelHistorico(QWidget):
    def __init__(self, editor):
        super().__init__()
        self.editor = editor
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        faixa = QHBoxLayout()
        layout.addLayout(faixa)
        self.execucoes = QComboBox()
        self.execucoes.setAccessibleName("Execução")
        self.execucoes.setSizeAdjustPolicy(
            QComboBox.AdjustToMinimumContentsLengthWithIcon
        )
        self.execucoes.setMinimumContentsLength(13)
        faixa.addWidget(self.execucoes, 3)
        self.nivel = QComboBox()
        self.nivel.setAccessibleName("Filtrar por nível")
        self.nivel.addItems(["Todos os níveis", *NIVEIS])
        faixa.addWidget(self.nivel)
        self.busca = QLineEdit()
        self.busca.setClearButtonEnabled(True)
        self.busca.setPlaceholderText("Pesquisar no histórico")
        self.busca.setAccessibleName("Pesquisar no histórico")
        faixa.addWidget(self.busca, 2)
        self.contagem = label("", "sub")
        faixa.addWidget(self.contagem)
        self.guardar = QCheckBox("Guardar localmente")
        self.guardar.setChecked(automatico())
        self.guardar.setToolTip(
            "Mantém as últimas 50 execuções gravadas neste computador, inclusive as de outras abas."
        )
        self.guardar.clicked.connect(self.configurar)
        faixa.addWidget(self.guardar)
        self.csv = botao("Exportar CSV", None, self.exportar)
        self.apagar = botao("Excluir", None, self.excluir, "flat")
        faixa.addWidget(self.csv)
        faixa.addWidget(self.apagar)
        self.tabela = QTableView()
        self.modelo = Modelo(self)
        self.tabela.setModel(self.modelo)
        self.tabela.verticalHeader().hide()
        self.tabela.verticalHeader().setDefaultSectionSize(25)
        self.tabela.horizontalHeader().setStretchLastSection(True)
        self.tabela.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        self.tabela.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.tabela.setShowGrid(False)
        self.tabela.setAlternatingRowColors(True)
        self.tabela.setWordWrap(False)
        self.tabela.setStyleSheet(
            "QTableView {alternate-background-color:#f6f6f7; border:0} QHeaderView::section {background:#ededee; border:0; padding:4px;}"
        )
        for i, w in enumerate([108, 70, 65, 190]):
            self.tabela.setColumnWidth(i, w)
        self.tabela.doubleClicked.connect(self.detalhes)
        layout.addWidget(self.tabela)
        self.execucoes.currentIndexChanged.connect(self.carregar)
        self.nivel.currentIndexChanged.connect(self.filtrar)
        self.busca.textChanged.connect(self.filtrar)
        self.atualizar()

    def configurar(self, marcado):
        if marcado and not self.editor.confirmar(
            "Guardar histórico neste computador",
            "O Studio guardará as próximas execuções de todas as abas em um banco local sem criptografia. As mensagens podem conter dados pessoais ou fiscais. Serão mantidas até 50 execuções.",
        ):
            self.guardar.setChecked(False)
            return
        prefs = preferencias()
        prefs.setValue("historico/guardar", marcado)
        prefs.sync()
        if prefs.status() != QSettings.NoError:
            self.editor.aviso("Não foi possível gravar a preferência do histórico.")

    def atualizar(self):
        with QSignalBlocker(self.execucoes):
            self.execucoes.clear()
            self.execucoes.addItem("Última execução da aba")
            try:
                for chave, inicio, nome, ok in ArquivoLogs().listar():
                    self.execucoes.addItem(
                        f"{inicio[:19].replace('T', ' ')} • {nome} • {'OK' if ok else 'Falha'}",
                        chave,
                    )
            except (Error, OSError) as exc:
                self.editor.aviso(f"Histórico local indisponível. {exc}")
        self.carregar()

    def carregar(self, *_):
        chave = self.execucoes.currentData()
        self.apagar.setEnabled(chave is not None)
        try:
            self.eventos = (
                self.editor.eventos if chave is None else ArquivoLogs().ler(chave)
            )
        except (Error, OSError) as exc:
            self.eventos = []
            self.editor.aviso(f"Falha ao abrir histórico. {exc}")
        self.filtrar()

    def filtrar(self, *_):
        q = self.busca.text().strip().casefold()
        nivel = self.nivel.currentText() if self.nivel.currentIndex() > 0 else ""
        self.modelo.beginResetModel()
        self.modelo.itens = [
            e
            for e in self.eventos
            if (not nivel or e.nivel == nivel)
            and (not q or q in " ".join(e.campos()).casefold())
        ]
        self.modelo.endResetModel()
        self.contagem.setText(f"{len(self.modelo.itens)}/{len(self.eventos)}")
        self.csv.setEnabled(bool(self.modelo.itens))

    def detalhes(self, indice):
        self.editor.aviso("\n".join(self.modelo.itens[indice.row()].campos()))

    def excluir(self):
        chave = self.execucoes.currentData()
        if chave is None or not self.editor.confirmar(
            "Excluir histórico", "Excluir esta execução do arquivo local?"
        ):
            return
        try:
            ArquivoLogs().excluir(chave)
        except (Error, OSError) as exc:
            self.editor.aviso(str(exc))
        self.atualizar()

    def exportar(self):
        destino, _ = QFileDialog.getSaveFileName(
            self, "Exportar eventos filtrados", "historico.csv", "CSV (*.csv)"
        )
        if not destino:
            return
        try:
            exportar(destino, self.modelo.itens)
        except (OSError, ValueError) as exc:
            self.editor.aviso(str(exc))
