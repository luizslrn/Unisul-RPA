"""Controles da execução na janela principal."""

from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QShortcut
from PySide6.QtWidgets import QApplication, QAbstractButton, QCheckBox

from unisul.studio.estilo import botao
from unisul.studio.historico import preferencias


class ControlesExecucao:
    def __init__(self, editor, topo, barra):
        self.editor = editor
        self.topo = topo
        self.job = None
        self.passo = None
        self.cancelado = False
        self.bloqueados = []
        self.parar = botao("Parar", None, None, "parar", "Interromper o fluxo")
        self.parar.setEnabled(False)
        self.parar.pressed.connect(self.interromper)
        barra.addWidget(self.parar)
        self.manter = QCheckBox("Manter Studio aberto")
        chave = "execucao/manter_aberto"
        self.manter.setChecked(preferencias().value(chave, True, type=bool))
        self.manter.toggled.connect(lambda ativo: preferencias().setValue(chave, ativo))
        self.manter.setToolTip(
            "Durante a execução, deixe o destino em primeiro plano. "
            "Desmarque para ocultar o Studio até o fim do fluxo."
        )
        self.atualizar = botao("Procurar atualizações", None, self.versoes, "tab")

    def versoes(self):
        from unisul.studio.versoes import Versoes

        janela = Versoes(self.editor)
        janela.exec()
        janela.deleteLater()

    def preparar(self):
        e = self.editor
        self.cancelado = False
        controles = [
            e.vertical,
            e.abrir_robot,
            self.manter,
            self.atualizar,
            *e.botoes_saida,
            *self.topo.findChildren(QAbstractButton),
            *e.findChildren(QShortcut, options=Qt.FindDirectChildrenOnly),
        ]
        self.bloqueados = [c for c in controles if c.isEnabled()]
        for c in self.bloqueados:
            c.setEnabled(False)
        self.atualizar.hide()
        self.parar.setEnabled(True)
        e.estado.setStyleSheet("")
        e.estado.setText("Preparando execução…")
        if self.manter.isChecked():
            e.lower()
        else:
            e.hide()

    def acompanhar(self, job):
        self.job = job
        if self.manter.isChecked():
            job.guarda_studio = self.proteger
        job.progresso.connect(self.progresso)
        job.pausa.connect(self.pausa)
        if self.cancelado:
            job.solicitar_parada()
        elif not self.editor.form:
            self.editor.estado.setText("Foque a janela de destino • 3 s")

    def pausa(self, numero, prefixo, escopos):
        self.progresso(f"Pausa • {prefixo}Passo {numero}", numero)

    def progresso(self, texto, numero=None):
        e = self.editor
        e.estado.setText(texto)
        if e.indicar_resultados and self.manter.isChecked():
            anterior = self.passo
            self.passo = numero or self.job.passo_atual
            for card in e.cards:
                n = int(card.numero)
                if n in (anterior, self.passo):
                    card.update()
                if n == self.passo:
                    e.lista.ensureWidgetVisible(card, 0, 5)

    def proteger(self, ponto):
        e = self.editor
        if ponto is None:
            atingido = e.isActiveWindow()
        else:
            # O motor trabalha em pixels físicos do monitor principal. O Qt usa pontos lógicos.
            tela = QApplication.primaryScreen()
            pos = tela.geometry().topLeft() + QPoint(*ponto) / tela.devicePixelRatio()
            alvo = QApplication.widgetAt(pos)
            atingido = alvo is not None and alvo.window() is e
        if atingido:
            raise RuntimeError(
                "A ação atingiria o Studio. Coloque o destino em primeiro plano."
            )

    def interromper(self):
        self.cancelado = True
        self.parar.setEnabled(False)
        self.editor.estado.setText("Interrompendo…")
        if self.job is not None:
            self.job.solicitar_parada()

    def liberar(self):
        self.job = None
        self.passo = None
        self.atualizar.show()
        self.parar.setEnabled(False)
        for c in self.bloqueados:
            c.setEnabled(True)
        self.bloqueados.clear()
