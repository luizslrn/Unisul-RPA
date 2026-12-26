"""Progresso da primeira abertura. O download não bloqueia a thread gráfica."""

from PySide6.QtCore import QLockFile, QThread, Qt, Signal
from PySide6.QtWidgets import QDialog, QLabel, QMessageBox, QProgressBar, QVBoxLayout

from unisul.sistema.preparacao import ambiente_local, marcador, preparar, pronto


class Instalacao(QThread):
    etapa = Signal(str)

    def run(self):
        self.erro = None
        trava = QLockFile(str(marcador()) + ".lock")
        trava.setStaleLockTime(0)
        try:
            if not trava.tryLock(1000):
                raise RuntimeError("Outra janela já está preparando esta instalação.")
            preparar(self.etapa.emit)
        except Exception as erro:
            self.erro = str(erro)
        finally:
            if trava.isLocked():
                trava.unlock()


class Progresso(QDialog):
    def reject(self):
        # Esc não pode destruir a thread durante a instalação.
        if not self.tarefa.isRunning():
            super().reject()

    def __init__(self, editor):
        super().__init__(editor)
        self.setWindowTitle("Preparando o Unisul RPA")
        self.setWindowFlag(Qt.WindowCloseButtonHint, False)
        self.setMinimumWidth(410)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 20)
        self.estado = QLabel("Verificando Web e PDF…")
        layout.addWidget(self.estado)
        barra = QProgressBar()
        barra.setRange(0, 0)
        layout.addWidget(barra)
        layout.addWidget(
            QLabel("Os navegadores podem levar alguns minutos para baixar.")
        )
        self.tarefa = Instalacao(self)
        self.tarefa.etapa.connect(self.estado.setText)
        self.tarefa.finished.connect(self.accept)


def preparar_studio(editor):
    if not ambiente_local() or pronto():
        return
    while True:
        janela = Progresso(editor)
        janela.tarefa.start()
        janela.exec()
        janela.tarefa.wait()
        erro = janela.tarefa.erro
        janela.deleteLater()
        if not erro:
            return
        aviso = QMessageBox(editor)
        aviso.setWindowTitle("Web e PDF")
        aviso.setText("A preparação ficou incompleta. Confira a internet e o terminal.")
        aviso.setInformativeText(
            "Você pode continuar com os recursos disponíveis. "
            "O Studio tentará outra vez na próxima abertura."
        )
        aviso.setDetailedText(erro)
        repetir = aviso.addButton("Tentar novamente", QMessageBox.AcceptRole)
        aviso.addButton("Continuar", QMessageBox.RejectRole)
        aviso.exec()
        if aviso.clickedButton() is not repetir:
            return
