"""Preferências do editor e recuperação local de abas interrompidas."""
import json
from pathlib import Path
from uuid import uuid4

from PySide6.QtCore import QIODevice, QSaveFile, QStandardPaths, QTimer, Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QComboBox, QDialog, QDialogButtonBox, QFormLayout, QInputDialog,
    QKeySequenceEdit, QLabel, QMenu, QToolButton,
)
from unisul.motor.contrato import serializar, desserializar
from unisul.motor.fluxo import validar
from unisul.motor.logica import RAMOS, ROTULOS
from unisul.studio.historico import preferencias
from unisul.studio.edicao import aplicar_preferencias, preferencias as detalhes, titulo


def indice(p):
    def campos(valor):
        if isinstance(valor, dict):
            for k, v in valor.items():
                if k not in ("imagem", "fallback_image"):
                    yield from campos(v)
        elif isinstance(valor, list):
            for v in valor:
                yield from campos(v)
        elif isinstance(valor, (int, float, str)):
            yield str(valor)
    dados = {k: v for k, v in p.items() if k not in RAMOS.get(p["tipo"], ())}
    return " ".join([getattr(p, k, "") for k in ("anotacao", "aplicacao", "tela")] + list(campos(dados)))


def rota(passos, alvo):
    if passos is alvo:
        return []
    for i, p in enumerate(passos):
        for k in RAMOS.get(p["tipo"], ()):
            resto = rota(p[k], alvo)
            if resto is not None:
                return [(passos, i, titulo(p) + " · " + ROTULOS[k])] + resto
    return None


class Oficina:
    zoom = 1.0
    rascunho = None

    def instalar_oficina(self, menu, linha):
        self.pendencia = QTimer(self)
        self.pendencia.setSingleShot(True)
        self.pendencia.timeout.connect(self.gravar_copia)
        self.pasta_copias = Path(QStandardPaths.writableLocation(
            QStandardPaths.AppLocalDataLocation)) / "Rascunhos"
        self.opcao_copia = menu.addAction("Salvar rascunhos locais")
        self.opcao_copia.setCheckable(True)
        self.opcao_copia.setChecked(preferencias().value("editor/copias", True, type=bool))
        self.opcao_copia.toggled.connect(self.ativar_copias)
        menu.addAction("Recuperar rascunho…", self.recuperar)
        menu.addAction("Atalhos de teclado…", self.atalhos_editor)
        menu.addAction("Pesquisar no fluxo…", self.buscar_passo)
        self.escala = QComboBox()
        self.escala.setAccessibleName("Zoom do fluxo")
        self.escala.setToolTip("Zoom do fluxo")
        self.escala.addItems(["75%", "85%", "100%", "115%", "130%", "150%"])
        self.escala.setCurrentIndex(2)
        self.escala.setCurrentText(preferencias().value("editor/zoom", "100%"))
        self.zoom = int(self.escala.currentText()[:-1]) / 100
        self.escala.setFixedWidth(79)
        self.escala.currentTextChanged.connect(self.mudar_zoom)
        linha.addWidget(self.escala)
        self.trajeto = QToolButton()
        self.trajeto.setStyleSheet("QToolButton {border:0; padding: 3px 16px; color:#454C57; text-align:left;} QToolButton:hover {color:#B61021;}")
        self.trajeto.setPopupMode(QToolButton.InstantPopup)
        self.trajeto.setMenu(QMenu(self.trajeto))
        self.meio.addWidget(self.trajeto, 0, Qt.AlignLeft)
        self.atalhos_fluxo = {}
        for nome, tecla, fn in [
            ("Ampliar", "Ctrl+=", lambda: self.avancar_zoom(1)),
            ("Reduzir", "Ctrl+-", lambda: self.avancar_zoom(-1)),
            ("Zoom original", "Ctrl+0", lambda: self.escala.setCurrentText("100%")),
            ("Executar fluxo", "Ctrl+F5", self.executar),
            ("Anotação", "Ctrl+Alt+A", lambda: self.opcao_selecionada(True)),
            ("Desativar ou ativar", "Ctrl+Alt+D", lambda: self.opcao_selecionada(False)),
            ("Pesquisar no fluxo", "Ctrl+Shift+F", self.buscar_passo),
        ]:
            valor = preferencias().value("atalhos/" + nome, tecla)
            acao = QShortcut(QKeySequence(valor), self)
            acao.activated.connect(lambda f=fn: None if self.ocupado else f())
            self.atalhos_fluxo[nome] = acao, tecla

    def opcao_selecionada(self, nota):
        if self.i >= 0 and len(self.selecao) == 1:
            self.opcao_passo(nota)

    def atalhos_editor(self):
        d = QDialog(self)
        d.setWindowTitle("Atalhos do fluxo")
        l = QFormLayout(d)
        campos = {}
        for nome, (atalho, _) in self.atalhos_fluxo.items():
            w = QKeySequenceEdit(atalho.key())
            w.setMaximumSequenceLength(1)
            campos[nome] = w
            l.addRow(nome, w)
        aviso = QLabel()
        l.addRow(aviso)
        botoes = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel | QDialogButtonBox.Reset)
        botoes.button(QDialogButtonBox.Reset).setText("Restaurar")
        def restaurar():
            for nome, campo in campos.items():
                campo.setKeySequence(QKeySequence(self.atalhos_fluxo[nome][1]))
        def salvar():
            usados = {a.key().toString() for a in self.findChildren(QShortcut)
                      if a not in [par[0] for par in self.atalhos_fluxo.values()]}
            usados.update("Ctrl+C Ctrl+V Ctrl+X Ctrl+D Ctrl+A Ctrl+P Ctrl+F F2 Delete Del".split())
            for campo in campos.values():
                k = campo.keySequence().toString()
                if not k or k in usados or not (k.startswith(("Ctrl+", "Alt+")) or (k.startswith("F") and k[1:].isdigit())):
                    aviso.setText("Use Ctrl, Alt ou tecla de função sem conflito.")
                    return
                usados.add(k)
            for nome, campo in campos.items():
                self.atalhos_fluxo[nome][0].setKey(campo.keySequence())
                preferencias().setValue("atalhos/" + nome, campo.keySequence().toString())
            d.accept()
        botoes.accepted.connect(salvar)
        botoes.rejected.connect(d.reject)
        botoes.button(QDialogButtonBox.Reset).clicked.connect(restaurar)
        l.addRow(botoes)
        d.exec()

    def avancar_zoom(self, delta):
        self.escala.setCurrentIndex(max(0, min(self.escala.count()-1, self.escala.currentIndex()+delta)))

    def mudar_zoom(self, valor):
        self.zoom = int(valor[:-1]) / 100
        preferencias().setValue("editor/zoom", valor)
        self.atualizar(self.selecao)

    def mostrar_trajeto(self):
        caminho = rota(self.passos, self.bloco) or []
        menu = self.trajeto.menu()
        menu.clear()
        textos = ["Fluxo principal"]
        menu.addAction(textos[0], lambda: self.escolher(-1, self.passos))
        for bloco, i, nome in caminho:
            menu.addAction(nome, lambda _, b=bloco, j=i: self.escolher(j, b))
            textos.append(nome)
        completo = "   ›   ".join(textos)
        self.trajeto.setToolTip(completo)
        self.trajeto.setText(self.trajeto.fontMetrics().elidedText(
            completo, Qt.ElideMiddle, max(215, self.lista.width()-70)))
        self.trajeto.setVisible(bool(caminho))

    def ativar_copias(self, ativo):
        preferencias().setValue("editor/copias", ativo)
        if ativo:
            self.gravar_copia()
        else:
            self.descartar_copias()

    def gravar_copia(self):
        self.pendencia.stop()
        if not self.sujo or not self.opcao_copia.isChecked():
            return
        try:
            self.pasta_copias.mkdir(parents=True, exist_ok=True, mode=0o700)
            if not self.rascunho:
                self.rascunho = self.pasta_copias / (uuid4().hex + ".json")
            dados = dict(nome=self.nome.text(), passos=serializar(self.passos),
                         teste=self.demo.isChecked(), todos=self.todos, editor=detalhes(self.passos),
                         fonte=str(self.arquivo or self.fonte_nao_carregada or ""),
                         origem=str(self.caminho_fluxo or ""))
            arq = QSaveFile(str(self.rascunho))
            payload = json.dumps(dados, ensure_ascii=False).encode()
            if not arq.open(QIODevice.WriteOnly) or arq.write(payload) != len(payload) or not arq.commit():
                raise OSError(arq.errorString())
        except Exception as exc:
            self.estado.setText("Falha ao gravar rascunho • " + str(exc))

    def descartar_copias(self, todas=True):
        self.pendencia.stop()
        arquivos = [self.rascunho]
        self.rascunho = None
        if todas:
            for i, doc in enumerate(self.docs):
                if doc and i != self.indice_doc:
                    arquivos.append(doc[2].get("rascunho"))
                    doc[2]["rascunho"] = None
        for arquivo in arquivos:
            if arquivo:
                try:
                    arquivo.unlink(missing_ok=True)
                except OSError:
                    self.estado.setText("Não foi possível remover um rascunho local.")

    def recuperar(self):
        ativos = {self.rascunho} | {doc[2].get("rascunho") for doc in self.docs if doc}
        opcoes = {}
        for caminho in self.pasta_copias.glob("*.json"):
            if caminho in ativos or caminho.is_symlink():
                continue
            try:
                from datetime import datetime
                d = json.loads(caminho.read_text(encoding="utf8"))
                horario = datetime.fromtimestamp(caminho.stat().st_mtime)
                opcoes[f"{horario:%Y-%m-%d %H:%M}   {d['nome']}   ·   {caminho.stem[:6]}"] = caminho
            except (KeyError, ValueError, TypeError, OSError):
                continue
        if not opcoes:
            self.aviso("Nenhum rascunho interrompido disponível.")
            return
        nome, ok = QInputDialog.getItem(self, "Recuperar rascunho", "Abrir como cópia em nova aba",
                                        sorted(opcoes, reverse=True), 0, False)
        if not ok:
            return
        try:
            d = json.loads(opcoes[nome].read_text(encoding="utf8"))
            passos = desserializar(d["passos"], Path(d["origem"]).parent if d["origem"] else None)
            validar(passos, False)
            aplicar_preferencias(passos, d["editor"])
            self.nova_aba()
            self.definir(d["nome"], passos, d["teste"], None, d["todos"])
            self.fonte_nao_carregada = Path(d["fonte"]) if d["fonte"] else None
            self.marcar_edicao()
            self.estado.setText("Cópia recuperada. Salve como JSON e confira as fontes antes de executar.")
        except Exception as exc:
            self.aviso(exc)
