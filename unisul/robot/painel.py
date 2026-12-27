"""Central local. O Studio não é carregado para exibir ou iniciar automações."""

import json
import sqlite3
import sys
from contextlib import ExitStack
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QSettings, Qt, QTimer
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QCheckBox,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QLineEdit,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSizePolicy,
    QSystemTrayIcon,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
)

from unisul.caminhos import RAIZ
from unisul.dados.registros import ArquivoLogs
from unisul.robot.fila import FALHA, OK, PENDENTE, REVER, RODANDO, Fila
from unisul.robot.local import (
    bloquear,
    diretorio,
    ouvir_pedidos,
    pasta_robot,
    pedir_janela,
)
from unisul.robot.plano import carregar
from unisul.robot.processos import Despacho
from unisul.studio.estilo import botao, box, icone, label, linha, tema_claro

from .agenda import LOGIN, MANUAL
from .horarios import Horarios
from .login import automatico

ESTILO = """
QCheckBox::indicator {width:14px;height:14px;border:1px solid #85858D;border-radius:2px;background:white}
QCheckBox::indicator:hover,QCheckBox::indicator:focus {border-color:#bd1323}
QCheckBox::indicator:checked {background:#cf1524;border-color:#cf1524;image:url(MARCA)}
QDateEdit,QTimeEdit {background:white;color:#19191c;border:1px solid #d5d5d9;border-radius:3px;padding:7px 10px;selection-background-color:#cf1524;selection-color:white}
QDateEdit:focus,QTimeEdit:focus {border-color:#d71928}
QDateEdit::drop-down {border:0;width:26px}
QDateEdit::down-arrow,QTimeEdit::down-arrow {image:url(BAIXO);width:14px;height:14px}
QTimeEdit::up-arrow {image:url(CIMA);width:14px;height:14px}
QTimeEdit::up-button {subcontrol-origin:border;subcontrol-position:top right;width:26px;border:0;margin:2px 1px 0 0}
QTimeEdit::down-button {subcontrol-origin:border;subcontrol-position:bottom right;width:26px;border:0;margin:0 1px 2px 0}
QCalendarWidget QWidget {background:white;color:#19191C}
QCalendarWidget QAbstractItemView {selection-background-color:#cf1524;selection-color:white}
QTableWidget {border:1px solid #dedfe2;gridline-color:#eeeef1;outline:0;background:white}
QTableWidget::item {padding-left:8px;border-bottom:1px solid #ededf0}
QTableWidget::item:selected {background:#fff0f1;color:#921421}
QHeaderView::section {background:#f5f5f7;border:0;border-bottom:1px solid #dcdde0;color:#5a5b62;font-weight:600;padding:9px}
QTabWidget::pane {border:0}
QTabBar::tab {min-width:95px;padding:10px 16px;background:white;color:#56565c;border-bottom:2px solid #ececef}
QTabBar::tab:selected {color:#bc1322;border-bottom:2px solid #d71928;font-weight:650}
QPlainTextEdit {background:#fafafa;border:1px solid #dedfe2;padding:8px}
"""
for chave, svg in (("MARCA", "marcado"), ("BAIXO", "seta"), ("CIMA", "subir")):
    ESTILO = ESTILO.replace(
        chave, '"' + (RAIZ / f"recursos/icones/{svg}.svg").as_posix() + '"'
    )


def perguntar(pai, titulo, texto, pergunta=False):
    msg = QMessageBox(pai)
    msg.setWindowTitle(titulo)
    msg.setTextFormat(Qt.PlainText)
    msg.setText(str(texto))
    if pergunta:
        ok = msg.addButton("Confirmar", QMessageBox.AcceptRole)
        msg.setDefaultButton(msg.addButton("Cancelar", QMessageBox.RejectRole))
    msg.exec()
    return pergunta and msg.clickedButton() is ok


def faixa(l):
    b = QHBoxLayout()
    b.setSpacing(8)
    l.addLayout(b)
    return b


def verificar(c):
    return carregar(c["arquivo"], c["planilha"], c["pasta"], c["assinatura"])


def caminho(l, nome, anterior, filtro=None):
    l.addWidget(label(nome, "title"))
    h = faixa(l)
    w = QLineEdit(anterior)
    w.setAccessibleName(nome)
    w.setClearButtonEnabled(True)
    h.addWidget(w, 1)

    def abrir():
        path = (
            QFileDialog.getOpenFileName(w, nome, w.text(), filtro)[0]
            if filtro
            else QFileDialog.getExistingDirectory(w, nome, w.text())
        )
        if path:
            w.setText(path)

    h.addWidget(botao("Procurar", None, abrir))
    return w


class Cadastro(QDialog):
    def __init__(self, pai, item=None, arquivo=""):
        super().__init__(pai)
        self.fila = pai.fila
        self.chave = item["id"] if item else None
        c = json.loads(item["config"]) if item else {}
        self.setWindowTitle("Editar automação" if item else "Nova automação")
        self.resize(595, 520)
        l = QVBoxLayout(self)
        l.setContentsMargins(22, 16, 22, 18)
        l.setSpacing(10)
        l.addWidget(label(self.windowTitle(), "heading"))
        self.abas = QTabWidget()
        l.addWidget(self.abas)
        painel, form = box(False, (1, 12, 1, 8), 7, "white")
        self.abas.addTab(painel, "Automação")
        self.agenda = Horarios(c.get("regra", {}), bool(item and item["ativo"]))
        self.abas.addTab(self.agenda, "Agendamento")
        self.arquivo = caminho(
            form, "Fluxo do Studio", c.get("arquivo", arquivo), "Fluxo (*.json)"
        )
        form.addWidget(label("Nome", "title"))
        self.nome = QLineEdit(c.get("nome", ""))
        self.nome.setMaxLength(96)
        form.addWidget(self.nome)
        self.descricao = QLineEdit(c.get("descricao", ""))
        self.descricao.setPlaceholderText("Descrição opcional")
        form.addWidget(self.descricao)
        self.planilha = caminho(
            form,
            "Substituir planilha do fluxo (opcional)",
            c.get("planilha", ""),
            "Planilhas (*.csv *.xlsx)",
        )
        self.pasta = caminho(
            form, "Pasta de trabalho para ações de arquivo", c.get("pasta", "")
        )
        self.log = QCheckBox("Guardar os eventos no Histórico local do Studio")
        self.log.setChecked(c.get("log", False))
        form.addWidget(self.log)
        self.visivel = QCheckBox("Mostrar o navegador durante a execução")
        self.visivel.setChecked(c.get("visivel", False))
        form.addWidget(self.visivel)
        form.addStretch()
        self.info = label("", "hint", True)
        self.info.setTextFormat(Qt.PlainText)
        l.addWidget(self.info)
        barra = faixa(l)
        barra.addWidget(botao("Verificar fluxo", None, self.verificar))
        barra.addStretch()
        barra.addWidget(botao("Cancelar", None, self.reject, "flat"))
        barra.addWidget(botao("Salvar", None, self.salvar, "primary"))
        self.arquivo.textChanged.connect(self.sugerir)
        if self.arquivo.text():
            self.sugerir()
        for b in self.findChildren(QPushButton):
            b.setAutoDefault(False)

    def sugerir(self):
        try:
            p = self.plano()
            if not self.nome.text().strip():
                self.nome.setText(p.nome)
            self.info.setText(p.modo + "   •   " + str(p.planilha or "Sem planilha"))
        except Exception as exc:
            self.info.setText(str(exc)[:190])

    def plano(self):
        path = self.arquivo.text().strip()
        if not path or not Path(path).is_file():
            raise ValueError("Escolha um arquivo JSON do Studio.")
        return carregar(path, self.planilha.text().strip(), self.pasta.text().strip())

    def verificar(self):
        try:
            p = self.plano()
            dados, lote, _ = p.dados()
            self.info.setText(
                f"{p.modo}   •   {len(dados)} registro(s)   •   "
                + str(p.planilha or "Sem planilha")
            )
        except Exception as exc:
            perguntar(self, "Verificar fluxo", exc)

    def salvar(self):
        try:
            p = self.plano()
            p.dados()
            c = dict(
                nome=self.nome.text().strip(),
                descricao=self.descricao.text().strip(),
                arquivo=str(Path(self.arquivo.text().strip()).resolve()),
                planilha=str(p.planilha) if self.planilha.text().strip() else "",
                pasta=str(p.pasta or ""),
                assinatura=p.assinatura,
                modo=p.modo,
                tela=p.tela,
                visivel=self.visivel.isChecked(),
                log=self.log.isChecked(),
            )
            if "browser" not in p.tipos:
                c["visivel"] = False
            if c["visivel"] and not p.tela:
                c["modo"] = "Web visível"
            c["regra"], c["ativo"], prox = self.agenda.dados()
            if c["ativo"]:
                if p.tipos & {"input", "message"}:
                    raise ValueError(
                        "O fluxo solicita interação. Execute manualmente no Robot."
                    )
                if c["regra"]["tipo"] == LOGIN and not automatico():
                    raise ValueError(
                        "Ative a abertura ao iniciar sessão em Preferências antes de agendar por login."
                    )
                avisos = [
                    c["nome"],
                    c["arquivo"],
                    str(p.planilha or ""),
                    str(p.pasta or ""),
                    c["regra"]["tipo"],
                    momento(prox) if prox else "",
                    *p.riscos,
                    "O Robot poderá executar este fluxo automaticamente e fazer alterações reais. Confira as ações e as fontes de dados.",
                ]
                if not perguntar(
                    self,
                    "Confirmar execução automática?",
                    "\n".join(x for x in avisos if x),
                    True,
                ):
                    return
            self.chave = self.fila.salvar(c, self.chave, prox)
            self.accept()
        except sqlite3.IntegrityError:
            perguntar(self, "Nome em uso", "Escolha outro nome para a automação.")
        except Exception as exc:
            perguntar(self, "Confira o cadastro", exc)


def tabela(colunas):
    t = QTableWidget(0, len(colunas))
    t.setHorizontalHeaderLabels(colunas)
    t.verticalHeader().hide()
    t.verticalHeader().setDefaultSectionSize(43)
    t.setSelectionBehavior(QAbstractItemView.SelectRows)
    t.setSelectionMode(QAbstractItemView.SingleSelection)
    t.setEditTriggers(QAbstractItemView.NoEditTriggers)
    t.setShowGrid(False)
    t.horizontalHeader().setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
    t.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
    for i in range(1, len(colunas)):
        t.setColumnWidth(i, 180 if i == 1 else 158)
    return t


def momento(valor):
    if not valor:
        return "—"
    return f"{valor[8:10]}/{valor[5:7]}/{valor[:4]}  {valor[11:16]}"


def previsao(r):
    if r["bloqueado"]:
        return "Suspensa"
    if r["proxima"]:
        return momento(r["proxima"])
    if r["ativo"]:
        return LOGIN
    return (
        "Manual"
        if json.loads(r["config"]).get("regra", {}).get("tipo", MANUAL) == MANUAL
        else "Sem previsão"
    )


def montar(t, linhas):
    antigo = t.item(t.currentRow(), 0)
    id_anterior = antigo.data(Qt.UserRole) if antigo else None
    t.setRowCount(len(linhas))
    atual = 0
    for i, (identificador, *itens) in enumerate(linhas):
        if identificador == id_anterior:
            atual = i
        for j, valor in enumerate(itens):
            w = QTableWidgetItem(valor)
            w.setToolTip(valor)
            w.setData(Qt.UserRole, identificador)
            if j == 0:
                f = w.font()
                f.setBold(True)
                w.setFont(f)
            if valor in (REVER, FALHA, OK, RODANDO):
                w.setForeground(
                    QColor(
                        "#187049"
                        if valor == OK
                        else "#9a5b00"
                        if valor == RODANDO
                        else "#bc1424"
                    )
                )
            t.setItem(i, j, w)
    if linhas:
        t.selectRow(atual)


class Painel(QMainWindow):
    def __init__(self, fila):
        super().__init__()
        self.fila = fila
        self.motor = Despacho(fila)
        self.setWindowTitle("Unisul Robot • Central de automações")
        self.resize(1080, 630)
        self.setMinimumSize(870, 510)
        self.encerrando = False
        self.pref = QSettings("Unisul", "Robot")
        self.notificar = self.pref.value("notificar", True, type=bool)
        corpo, l = box(False, 0, 0, "white")
        self.setCentralWidget(corpo)
        topo, b = box(True, (22, 13, 22, 13), 6, "top")
        marca = label("")
        marca.setPixmap(icone("robot").pixmap(32, 32))
        b.addWidget(marca)
        b.addWidget(label("UNISUL", "brand"))
        b.addWidget(label("ROBOT", "rpa"))
        b.addSpacing(11)
        b.addWidget(linha(True))
        b.addSpacing(9)
        b.addWidget(label("Central de automações", "hint"))
        b.addStretch()
        self.config = botao("Preferências", None, self.preferencias, "flat")
        b.addWidget(self.config)
        b.addWidget(botao("Nova automação", None, self.cadastrar, "primary"))
        l.addWidget(topo)
        base, col = box(False, (22, 14, 22, 15), 12, "white")
        l.addWidget(base, 1)
        self.abas = QTabWidget()
        col.addWidget(self.abas, 1)
        self.tabelas = []
        for nome, titulos in (
            (
                "Automações",
                ["Automação", "Modo", "Próxima execução", "Último início", "Situação"],
            ),
            ("Fila", ["Automação", "Origem", "Entrada", "Início", "Situação"]),
            ("Histórico", ["Automação", "Origem", "Início", "Término", "Resultado"]),
        ):
            painel, v = box(False, (0, 12, 0, 0), 10, "white")
            t = tabela(titulos)
            v.addWidget(t, 1)
            self.abas.addTab(painel, nome)
            self.tabelas.append(t)
            t.itemSelectionChanged.connect(self.selecionar)
            t.itemDoubleClicked.connect(self.duplo)
        self.acoes = faixa(col)
        self.editar = botao("Editar", None, self.edicao)
        self.excluir = botao("Remover", None, self.remover, "flat")
        self.executar = botao("Executar", "run", self.rodar, "primary")
        self.cancelar = botao("Cancelar pendente", None, self.cancelar_item)
        self.detalhes = botao("Ver resultado", None, self.resultado)
        for b in [
            self.executar,
            self.editar,
            self.excluir,
            self.cancelar,
            self.detalhes,
        ]:
            self.acoes.addWidget(b)
        self.acoes.addStretch()
        self.parar = botao("Parar", None, self.motor.parar, "parar")
        self.acoes.addWidget(self.parar)
        self.info = label("", "hint", True)
        self.info.setTextFormat(Qt.PlainText)
        self.info.setMaximumHeight(46)
        col.addWidget(self.info)
        rodape, h = box(True, (22, 11, 22, 11), 12, "foot")
        l.addWidget(rodape)
        self.estado = label("Robot pronto", "green")
        self.estado.setTextFormat(Qt.PlainText)
        self.estado.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        h.addWidget(self.estado, 1)
        self.pausa = botao("Pausar fila", None, self.pausar, "flat")
        if self.motor.pausado:
            self.pausa.setText("Retomar fila")
            self.status("Fila pausada. Use Retomar fila para liberar as execuções.")
        h.addWidget(self.pausa)
        h.addWidget(botao("Sair", None, self.sair, "flat"))
        self.bandeja = None
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.bandeja = QSystemTrayIcon(icone("robot"), self)
            self.bandeja.setToolTip("Unisul Robot")
            menu = QMenu(self)
            menu.addAction("Abrir Robot", self.exibir)
            menu.addAction("Parar execução", self.motor.parar)
            menu.addSeparator()
            menu.addAction("Sair", self.sair)
            self.bandeja.setContextMenu(menu)
            self.bandeja.activated.connect(
                lambda motivo: (
                    self.exibir()
                    if motivo in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick)
                    else None
                )
            )
            self.bandeja.show()
        self.abas.currentChanged.connect(self.selecionar)
        self.motor.mudou.connect(self.atualizar)
        self.motor.vai_usar_tela.connect(self.lower)
        self.motor.aviso.connect(self.status)
        self.motor.terminou.connect(self.concluido)
        self.relogio = QTimer(self)
        self.relogio.timeout.connect(self.tick)
        self.relogio.start(1000)
        qtd = fila.recuperar()
        self.atualizar()
        if qtd:
            self.status(f"{qtd} execução(ões) não finalizada(s). Confira o Histórico.")

    def status(self, m):
        self.estado.setText(m.replace("\n", " ")[:260])
        self.estado.setToolTip(m)

    def exibir(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def tick(self):
        try:
            if self.fila.vencer():
                self.atualizar()
                if any(r["bloqueado"] for r in self.linhas[0]):
                    self.status(
                        "Há automações que exigem revisão. Consulte o Histórico."
                    )
            if not QApplication.activeModalWidget():
                self.motor.iniciar()
        except Exception as exc:
            self.status(str(exc))

    def concluido(self, nome, estado):
        if self.notificar and self.bandeja:
            self.bandeja.showMessage("Unisul Robot", nome + " • " + estado)
        if estado in (REVER, FALHA):
            self.abas.setCurrentIndex(2)

    def preferencias(self):
        d = QDialog(self)
        d.setWindowTitle("Preferências do Robot")
        l = QVBoxLayout(d)
        l.setContentsMargins(22, 20, 22, 20)
        l.setSpacing(14)
        l.addWidget(label("Preferências", "heading"))
        avisos = QCheckBox("Mostrar notificações da bandeja")
        avisos.setChecked(self.notificar)
        login = QCheckBox("Abrir o Robot ao iniciar minha sessão")
        try:
            antes = automatico()
        except OSError as exc:
            perguntar(self, "Preferências", exc)
            return
        login.setChecked(antes)
        l.addWidget(avisos)
        l.addWidget(login)
        if sys.platform == "win32":
            l.addWidget(
                botao(
                    "Reparar acesso à pasta do Robot…", None, lambda: reparar_acesso(d)
                )
            )
        l.addWidget(
            label(
                "Usa esta instalação. Ao desativar, os agendamentos por login ficam sem disparo. Os demais horários continuam enquanto o Robot estiver aberto.",
                "hint",
                True,
            )
        )
        b = faixa(l)
        b.addStretch()
        b.addWidget(botao("Cancelar", None, d.reject, "flat"))
        b.addWidget(botao("Salvar", None, d.accept, "primary"))
        d.resize(470, 295 if sys.platform == "win32" else 235)
        if d.exec():
            try:
                if login.isChecked() != antes:
                    automatico(login.isChecked())
                self.notificar = avisos.isChecked()
                self.pref.setValue("notificar", self.notificar)
                self.status("Preferências salvas.")
            except (OSError, ValueError) as exc:
                perguntar(self, "Preferências", exc)
        d.deleteLater()

    def pausar(self):
        try:
            self.fila.pausar(not self.motor.pausado)
        except sqlite3.Error as exc:
            perguntar(self, "Não foi possível alterar a pausa", exc)
            return
        self.motor.pausado = not self.motor.pausado
        self.pausa.setText("Retomar fila" if self.motor.pausado else "Pausar fila")
        self.status(
            "Fila pausada. A execução atual continua."
            if self.motor.pausado
            else "Fila retomada."
        )

    def atualizar(self):
        self.linhas = [self.fila.fluxos(), self.fila.tarefas(), self.fila.tarefas(True)]
        for n, t in enumerate(self.tabelas):
            t.blockSignals(True)
            self.abas.setTabText(
                n, ["Automações", "Fila", "Histórico"][n] + f"  ({len(self.linhas[n])})"
            )
            if n == 0:
                montar(
                    t,
                    [
                        (
                            r["id"],
                            r["nome"],
                            json.loads(r["config"])["modo"],
                            previsao(r),
                            momento(r["quando"]),
                            REVER if r["bloqueado"] else r["ultima"] or "Pronto",
                        )
                        for r in self.linhas[0]
                    ],
                )
            else:
                montar(
                    t,
                    [
                        (
                            r["id"],
                            r["nome"],
                            r["origem"],
                            momento(r["criada"] if n == 1 else r["inicio"]),
                            momento(r["inicio"] if n == 1 else r["fim"]),
                            r["estado"],
                        )
                        for r in self.linhas[n]
                    ],
                )
            t.blockSignals(False)
        self.selecionar()

    def atual(self):
        n = self.abas.currentIndex()
        i = self.tabelas[n].currentRow()
        return self.linhas[n][i] if 0 <= i < len(self.linhas[n]) else None

    def selecionar(self, *_):
        n = self.abas.currentIndex()
        r = self.atual()
        for w in [self.editar, self.excluir, self.executar]:
            w.setVisible(n == 0)
            w.setEnabled(bool(r))
        self.detalhes.setVisible(n == 2)
        self.detalhes.setEnabled(bool(r))
        self.cancelar.setVisible(n == 1)
        self.cancelar.setEnabled(bool(r and n == 1 and r["estado"] == PENDENTE))
        self.parar.setEnabled(bool(self.motor.tarefa))
        if not r:
            self.info.setText(
                [
                    "Adicione um fluxo JSON em Nova automação.",
                    "A fila está vazia.",
                    "Nenhum resultado registrado.",
                ][n]
            )
        elif n == 0:
            c = json.loads(r["config"])
            self.info.setText(
                "Confira o destino e o Histórico. Edite e salve para liberar."
                if r["bloqueado"]
                else (c["descricao"] or c["arquivo"])
            )
        else:
            self.info.setText(r["mensagem"] or r["estado"])
        self.info.setToolTip(self.info.text())

    def duplo(self, *_):
        if self.abas.currentIndex() == 0:
            self.edicao()
        elif self.abas.currentIndex() == 2:
            self.resultado()

    def edicao(self):
        self.cadastrar(self.atual())

    def cadastrar(self, item=None, arquivo=""):
        d = Cadastro(self, item, arquivo)
        if d.exec():
            self.abas.setCurrentIndex(0)
            self.atualizar()
            for i, r in enumerate(self.linhas[0]):
                if r["id"] == d.chave:
                    self.tabelas[0].selectRow(i)
            self.status("Cadastro salvo.")
        d.deleteLater()

    def remover(self):
        r = self.atual()
        if perguntar(
            self,
            "Remover automação",
            "Remover o cadastro de "
            + r["nome"]
            + "? Os arquivos e o histórico serão preservados.",
            True,
        ):
            try:
                self.fila.excluir(r["id"])
                self.atualizar()
            except Exception as exc:
                perguntar(self, "Remover", exc)

    def rodar(self):
        try:
            r = self.atual()
            c = json.loads(r["config"])
            plano = verificar(c)
            dados, lote, _ = plano.dados()
            avisos = [
                r["nome"],
                c["arquivo"],
                plano.modo,
                str(plano.planilha or ""),
                str(plano.pasta or ""),
                *plano.riscos,
            ]
            if lote:
                avisos.append(f"{len(lote.pendentes)} nota(s) pendente(s)")
            if perguntar(
                self, "Colocar na fila?", "\n".join(x for x in avisos if x), True
            ):
                self.fila.enfileirar(r["id"])
                self.atualizar()
                self.status("Execução adicionada à fila.")
        except Exception as exc:
            perguntar(self, "Não foi possível executar", exc)

    def cancelar_item(self):
        self.fila.cancelar(self.atual()["id"])
        self.atualizar()

    def resultado(self):
        r = self.atual()
        d = QDialog(self)
        d.setWindowTitle(r["nome"] + " • " + r["estado"])
        d.resize(680, 410)
        l = QVBoxLayout(d)
        eventos = ArquivoLogs().ler(r["log"]) if r["log"] else []
        texto = "\n".join(f"{x.hora}  {x.nivel}  {x.mensagem}" for x in eventos)
        w = QPlainTextEdit()
        w.setReadOnly(True)
        duracao = ""
        if r["inicio"] and r["fim"]:
            duracao = str(
                datetime.fromisoformat(r["fim"]) - datetime.fromisoformat(r["inicio"])
            )
        w.setPlainText(
            f"{r['origem']}   •   {r['inicio'] or 'Sem início'}   •   {r['fim']}   {duracao}\n"
            + r["mensagem"]
            + "\n\n"
            + (texto or "Eventos detalhados não disponíveis.")
        )
        l.addWidget(w)
        l.addWidget(botao("Fechar", None, d.accept))
        d.exec()
        d.deleteLater()

    def sair(self):
        if self.motor.tarefa:
            perguntar(
                self,
                "Execução ativa",
                "Pare o robô e aguarde o resultado antes de sair.",
            )
            return
        if self.fila.tarefas() and not perguntar(
            self,
            "Fila pendente",
            "Ao sair, as tarefas pendentes exigirão revisão. Sair?",
            True,
        ):
            return
        self.encerrando = True
        QApplication.quit()

    def closeEvent(self, event):
        event.ignore()
        if self.bandeja:
            self.hide()
            if self.notificar:
                self.bandeja.showMessage(
                    "Unisul Robot", "Continuo ativo na bandeja. Use Sair para encerrar."
                )
        else:
            self.sair()


def reparar_acesso(pai):
    from .acesso import reparar

    if not perguntar(
        pai,
        "Reparar acesso do Robot",
        f"Permitir que a conta atual do Windows modifique a pasta abaixo e seus arquivos?\n\n{pasta_robot()}\n\nUse apenas na sua própria conta. Os cadastros e o histórico serão preservados.",
        True,
    ):
        return False
    try:
        reparar()
    except OSError as exc:
        perguntar(
            pai,
            "Reparo não concluído",
            str(exc)
            + "\n\nSe a abertura normal continuar bloqueada, use a mesma conta e tente o reparo uma vez em Robot → Preferências como administrador.",
        )
        return False
    if pai is not None:
        perguntar(
            pai,
            "Permissão aplicada",
            "Use Sair no Robot, feche o Studio e abra novamente sem elevação para testar.",
        )
    return True


def ocupar_central(login):
    try:
        return bloquear("central")
    except BlockingIOError as exc:
        if login or pedir_janela():
            return None
        raise OSError(
            f"{exc}\nA central não respondeu. Abra o Robot pela bandeja ou use Sair na outra versão e tente novamente."
        ) from exc
    except PermissionError:
        if login or sys.platform != "win32":
            raise
        if pedir_janela():
            return None
        if reparar_acesso(None):
            return bloquear("central")
        raise


def criar_app():
    from unisul.sistema.identidade import configurar_janela, identificar_janela

    identificar_janela("Robot")
    app = QApplication(["Unisul Robot"])
    configurar_janela(app, "Robot")
    tema_claro(app, ESTILO)
    app.setQuitOnLastWindowClosed(False)
    return app


def iniciar(login=False):
    from atualizar import AcessoAtualizacao, sessao
    from unisul.studio.preparacao import preparar_studio

    app = criar_app()
    try:
        with ExitStack() as recursos:
            unico = ocupar_central(login)
            if unico is None:
                return 0
            recursos.callback(unico.unlock)
            registro = sessao(RAIZ)
            recursos.callback(registro.unlock)
            banco = diretorio() / "central.sqlite3"
            try:
                fila = Fila(banco)
            except sqlite3.Error as exc:
                raise OSError(
                    f"Não foi possível abrir a fila em {banco}.\n{exc}"
                ) from exc
            recursos.callback(fila.db.close)
            w = Painel(fila)
            w.relogio.stop()
            canal = ouvir_pedidos(w)
            recursos.callback(canal.close)
            if not login or not w.bandeja:
                w.show()
            preparar_studio(w)
            if login and automatico() and fila.vencer(login=True):
                w.atualizar()
            w.relogio.start()
            return app.exec()
    except AcessoAtualizacao as exc:
        perguntar(None, "Permissão da instalação", str(exc))
        return 2
    except (OSError, sqlite3.Error, RuntimeError, ValueError) as exc:
        perguntar(
            None,
            "Não foi possível abrir o Unisul Robot",
            f"{exc}\n\nConfira o acesso de leitura e gravação com a mesma conta que instalou o programa. Preserve a pasta Robot e o arquivo central.sqlite3.",
        )
        return 2
