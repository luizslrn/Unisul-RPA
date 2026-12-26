"""Diálogos cooperativos. Fechar ou expirar nunca confirma uma operação."""

from time import monotonic

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QLabel,
    QLineEdit,
    QRadioButton,
    QVBoxLayout,
    QWidget,
    QScrollArea,
)
from unisul.motor.logica import VAR, substituir_vars
from unisul.motor.tratamento import Interrupcao

MASCARA = "••••••••"


class Senha:
    """Só a ação de preenchimento tem motivo para obter o conteúdo original."""

    __slots__ = ("_valor",)

    def __init__(self, valor):
        self._valor = valor

    def __str__(self):
        return MASCARA

    __repr__ = __str__

    def preencher(self):
        return self._valor

    def apagar(self):
        self._valor = ""


def publicos(valores):
    return {k: MASCARA if isinstance(v, Senha) else v for k, v in valores.items()}


def opcoes(texto, ctx):
    m = VAR.fullmatch(texto.strip())
    lista = ctx.get(m[1].strip()) if m else None
    if not isinstance(lista, list):
        lista = substituir_vars(texto, ctx).split("|")
    itens = [str(x).strip() for x in lista]
    if not 2 <= len(itens) <= 500 or not all(itens) or len(set(itens)) != len(itens):
        raise ValueError("Use de 2 a 500 opções distintas e sem itens vazios.")
    return itens


class Pergunta(QDialog):
    def __init__(self, p, ctx):
        super().__init__()
        self.setWindowTitle(
            substituir_vars(p.get("titulo", "Unisul RPA"), ctx) or "Unisul RPA"
        )
        self.setWindowFlag(Qt.WindowStaysOnTopHint, p.get("frente", False))
        self.setMinimumWidth(360)
        self.setMaximumWidth(640)
        l = QVBoxLayout(self)
        l.setContentsMargins(22, 20, 22, 16)
        l.setSpacing(14)
        self.escolha = "Cancelar"
        self.modo = p.get("entrada", "Texto")
        self.campo = None
        self.radios = []
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setFrameShape(QScrollArea.NoFrame)
        corpo = QWidget()
        col = QVBoxLayout(corpo)
        col.setContentsMargins(0, 0, 0, 0)
        self.pergunta = QLabel(substituir_vars(p["texto"], ctx))
        self.pergunta.setTextFormat(Qt.PlainText)
        self.pergunta.setWordWrap(True)
        self.pergunta.setTextInteractionFlags(Qt.TextSelectableByMouse)
        col.addWidget(self.pergunta)
        area.setWidget(corpo)
        area.setMinimumHeight(min(260, max(38, self.pergunta.heightForWidth(375) + 10)))
        area.setMaximumHeight(area.minimumHeight())
        l.addWidget(area)
        if p["tipo"] == "input":
            if self.modo == "Escolha":
                itens = opcoes(p.get("opcoes", ""), ctx)
                if len(itens) <= 3:
                    for item in itens:
                        r = QRadioButton(item.replace("&", "&&"))
                        r.setProperty("valor", item)
                        self.radios.append(r)
                        l.addWidget(r)
                else:
                    self.campo = QComboBox()
                    self.campo.addItems(itens)
                    self.campo.setPlaceholderText("Escolha uma opção")
                    self.campo.setCurrentIndex(-1)
            else:
                self.campo = QLineEdit()
                self.campo.setMaxLength(4096)
                if self.modo == "Senha":
                    self.campo.setEchoMode(QLineEdit.Password)
                    self.campo.setContextMenuPolicy(Qt.NoContextMenu)
            if self.campo is not None:
                self.campo.setAccessibleName(self.pergunta.text())
                l.addWidget(self.campo)
                self.campo.setFocus()
        self.relogio = QLabel()
        self.relogio.setObjectName("hint")
        self.relogio.setVisible(bool(p.get("fechar_s")))
        l.addWidget(self.relogio)
        barra = QDialogButtonBox()
        self.botoes = {}
        for nome in p.get("botoes", "OK / Cancelar").split(" / "):
            role = {
                "Sim": barra.ButtonRole.YesRole,
                "Não": barra.ButtonRole.NoRole,
                "Cancelar": barra.ButtonRole.RejectRole,
                "OK": barra.ButtonRole.AcceptRole,
            }[nome]
            b = barra.addButton(nome, role)
            b.setAutoDefault(False)
            b.clicked.connect(lambda _, n=nome: self.responder(n))
            self.botoes[nome] = b
        l.addWidget(barra)
        if "OK" in self.botoes:
            ok = self.botoes["OK"]
            ok.setDefault(True)
            if self.modo == "Escolha":
                ok.setEnabled(False)
                for r in self.radios:
                    r.toggled.connect(lambda valor: ok.setEnabled(True))
                if self.campo is not None:
                    self.campo.currentIndexChanged.connect(
                        lambda i: ok.setEnabled(i >= 0)
                    )
        self.resize(440, self.sizeHint().height())

    def responder(self, nome):
        self.escolha = nome
        self.done(0 if nome == "Cancelar" else 1)

    def resultado(self):
        if self.radios:
            return next(r.property("valor") for r in self.radios if r.isChecked())
        if self.modo == "Escolha":
            return self.campo.currentText()
        texto = self.campo.text()
        return Senha(texto) if self.modo == "Senha" else texto


def dialogo(p, ctx):
    d = Pergunta(p, ctx)
    duracao = p.get("fechar_s", 0)
    fim = monotonic() + duracao
    d.show()
    d.raise_()
    d.activateWindow()
    try:
        while d.isVisible():
            if duracao:
                restante = fim - monotonic()
                if restante <= 0:
                    d.responder("Tempo esgotado")
                    break
                d.relogio.setText(f"Fecha em {int(restante) + 1} s")
            yield 0.05
        estado = d.escolha
        interrompido = estado in ("Cancelar", "Tempo esgotado")
        if interrompido and p.get("cancelar", "Interromper") == "Interromper":
            raise Interrupcao(
                "Diálogo cancelado."
                if estado == "Cancelar"
                else "Tempo do diálogo esgotado."
            )
        if p["tipo"] == "message":
            return estado, estado
        return ("" if interrompido else d.resultado()), estado
    finally:
        if d.modo == "Senha":
            d.campo.clear()
        d.close()
        d.deleteLater()
