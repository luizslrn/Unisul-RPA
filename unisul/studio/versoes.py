"""Catálogo de versões do Studio. A rede e a extração ficam fora da thread Qt."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sys
from threading import Event
from urllib.error import URLError

from PySide6.QtCore import QTimer, QUrl, Qt
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QDialog,
    QFileDialog,
    QHeaderView,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
)

from unisul.sistema.versoes import ATUAL, baixar, consultar
from unisul.studio.estilo import botao, box, label, linha


class Versoes(QDialog):
    def __init__(self, editor):
        super().__init__(editor)
        self.setWindowTitle("Atualizações do Unisul RPA")
        self.resize(720, 550)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 18, 22, 16)
        layout.setSpacing(10)
        topo, barra = box(True)
        barra.addWidget(label("Versões disponíveis", "heading"))
        barra.addStretch()
        barra.addWidget(label("Em uso   " + ATUAL.rotulo, "sub"))
        self.recarregar = botao("Verificar de novo", None, self.consultar)
        barra.addWidget(self.recarregar)
        layout.addWidget(topo)
        self.resumo = label("", "title", True)
        layout.addWidget(self.resumo)

        self.lista = QTreeWidget()
        self.lista.setHeaderLabels(["Versão", "Canal", "Pacote"])
        self.lista.setRootIsDecorated(False)
        self.lista.setColumnWidth(0, 175)
        self.lista.setColumnWidth(1, 126)
        self.lista.header().setSectionResizeMode(2, QHeaderView.Stretch)
        self.lista.currentItemChanged.connect(self.selecionar)
        layout.addWidget(self.lista, 1)
        layout.addWidget(linha())
        self.estado = label("", "", True)
        self.estado.setMinimumHeight(44)
        self.estado.setTextInteractionFlags(Qt.TextSelectableByMouse)
        layout.addWidget(self.estado)
        base, acoes = box(True)
        self.notas = botao("Notas da versão", None, self.ver_notas, "flat")
        self.abrir = botao("Abrir pasta", None, self.ver_pasta)
        self.zip = botao("Baixar ZIP", None, lambda: self.salvar(False))
        self.instalar = botao(
            "Instalar em nova pasta", None, lambda: self.salvar(True), "primary"
        )
        self.fechar = botao("Fechar", None, self.reject)
        acoes.addWidget(self.notas)
        acoes.addStretch()
        for btn in (self.abrir, self.zip, self.instalar, self.fechar):
            acoes.addWidget(btn)
            btn.setAutoDefault(False)
        layout.addWidget(base)
        self.pool = ThreadPoolExecutor(max_workers=1)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.concluir)
        self.tarefa = None
        self.consultar()

    def atual(self):
        item = self.lista.currentItem()
        return item.data(0, Qt.UserRole) if item else None

    def botoes(self):
        livre = self.tarefa is None
        self.lista.setEnabled(livre)
        self.recarregar.setEnabled(livre)
        for b in (self.instalar, self.zip, self.notas):
            b.setEnabled(livre and self.atual() is not None)
        self.fechar.setEnabled(True)
        self.fechar.setText("Fechar" if livre else "Cancelar")

    def selecionar(self):
        self.abrir.hide()
        self.botoes()
        v = self.atual()
        if v:
            aviso = (
                "Versões antigas podem não abrir fluxos recentes. "
                if v.ordem < ATUAL.ordem
                else ""
            )
            self.estado.setText(
                aviso
                + "A instalação cria uma pasta separada e preserva a versão em uso. O Studio confere o SHA-256 antes de salvar."
            )

    def ver_notas(self):
        QDesktopServices.openUrl(QUrl(self.atual().notas))

    def ver_pasta(self):
        if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.pasta))):
            self.estado.setText(f"Abra a pasta manualmente • {self.pasta}")

    def iniciar(self, funcao, *args):
        self.abrir.hide()
        self.cancelar = Event()
        self.tarefa = self.pool.submit(funcao, *args, self.cancelar)
        self.botoes()
        self.timer.start(80)

    def consultar(self):
        self.lista.clear()
        self.resumo.setText("Consultando o catálogo do GitHub…")
        self.estado.setText("")
        self.iniciar(consultar)

    def salvar(self, instalar):
        v = self.atual()
        nome = Path(v.arquivo).stem if instalar else v.arquivo
        pasta = QFileDialog.getExistingDirectory(self, f"Escolha onde criar {nome}")
        if pasta:
            self.estado.setText(f"Baixando e verificando {v.arquivo}…")
            self.iniciar(baixar, v, pasta, instalar)

    def concluir(self):
        if not self.tarefa.done():
            return
        self.timer.stop()
        tarefa, self.tarefa = self.tarefa, None
        try:
            resultado = tarefa.result()
            if isinstance(resultado, list):
                self.listar(resultado)
            else:
                self.pasta = resultado if resultado.is_dir() else resultado.parent
                self.abrir.show()
                comando = (
                    "iniciar.bat" if sys.platform == "win32" else "bash iniciar.sh"
                )
                instrucao = (
                    f"Abra a nova versão com {comando}."
                    if resultado.is_dir()
                    else "ZIP salvo."
                )
                self.estado.setText(f"SHA-256 conferido. {instrucao}\n{resultado}")
        except Exception as erro:
            if not self.lista.topLevelItemCount():
                self.resumo.setText(
                    "Catálogo indisponível. Use Verificar de novo para tentar novamente."
                )
            if isinstance(erro, (URLError, TimeoutError)):
                self.estado.setText(
                    f"Falha ao acessar o GitHub. Verifique a conexão. {erro}"
                )
            else:
                self.estado.setText(str(erro))
        self.botoes()

    def listar(self, versoes):
        novas = [v for v in versoes if v.ordem > ATUAL.ordem]
        estavel = next((v for v in versoes if not v.previa), None)
        status = (
            "Disponível para atualizar • " + novas[0].rotulo
            if novas
            else "Nenhuma versão mais recente"
        )
        if estavel:
            status += "     /     Estável • " + estavel.numero
        self.resumo.setText(status)
        for v in versoes:
            canal = "Prévia" if v.previa else "Estável" if v == estavel else "Anterior"
            nome = v.rotulo + ("   ·   Em uso" if v.arquivo == ATUAL.arquivo else "")
            item = QTreeWidgetItem([nome, canal, v.arquivo])
            item.setData(0, Qt.UserRole, v)
            item.setToolTip(2, "SHA-256  " + v.soma)
            self.lista.addTopLevelItem(item)
        self.lista.setCurrentItem(self.lista.topLevelItem(0))

    def reject(self):
        if self.tarefa is not None:
            self.cancelar.set()
            self.estado.setText("Cancelando…")
            self.fechar.setEnabled(False)
            return
        self.pool.shutdown(wait=False)
        super().reject()
