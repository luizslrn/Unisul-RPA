"""Editor de seletores web. O Playwright pertence a uma única thread de trabalho."""

from concurrent.futures import ThreadPoolExecutor
from time import monotonic
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import (
    QDialog,
    QLineEdit,
    QCheckBox,
    QHeaderView,
    QTableWidget,
    QComboBox,
    QHBoxLayout,
    QVBoxLayout,
    QAbstractItemView,
    QMessageBox,
    QPushButton,
)
from unisul.motor.fluxo import novo
from unisul.motor.logica import iterar
from unisul.sistema.inspetor import Inspetor
from unisul.sistema.inteligente import decodificar
from unisul.studio.estilo import label, botao, linha as divisoria


def navegador_dono(passos, alvo):
    for p in iterar(passos):
        if p["tipo"] == "browser" and (
            p is alvo or any(x is alvo for x in iterar(p["passos"]))
        ):
            return p


def ordem(web):
    return [web, *web.get("alternativas", [])]


def vincular(editor, p, elementos):
    if (
        p["tipo"] != "element"
        and len(elementos) + sum(1 for _ in iterar(editor.passos)) > 500
    ):
        editor.aviso(
            "O fluxo aceita até 500 ações. Remova ações antes de adicionar os elementos."
        )
        return
    # Uma única operação de edição para a captura e a referência.
    if p["tipo"] == "element":
        p.update(elementos[0])
    else:
        if p["tipo"] != "browser":
            nome = elementos[0]["nome"]
            if p["tipo"] == "wait_element":
                p["target"] = {"ref": nome}
            else:
                p["ref"] = nome
                p.pop("busca", None)
                if p["tipo"] == "fill":
                    p["entrada"] = "Definir valor web"
        editor.passos.extend(elementos)
    editor.alterado()
    editor.atualizar()


def abrir(editor, p):
    dono = navegador_dono(editor.passos, p)
    if dono is None:
        blocos = [x for x in iterar(editor.passos) if x["tipo"] == "browser"]
        if len(blocos) == 1:
            dono = blocos[0]
    existentes = {
        x["nome"]
        for x in iterar(editor.passos)
        if x["tipo"] == "element" and x is not p
    }
    dlg = PainelWeb(editor, dono, p, existentes)

    # exec() termina quando o diálogo fica oculto durante a indicação.
    # finished só dispara ao aplicar ou fechar de fato.
    def concluir(resultado):
        try:
            if resultado == QDialog.Accepted:
                vincular(editor, p, dlg.resultados)
        finally:
            dlg.encerrar()
            dlg.deleteLater()

    dlg.finished.connect(concluir)
    dlg.setModal(True)
    dlg.show()


class PainelWeb(QDialog):
    def __init__(self, editor, dono, p, nomes):
        super().__init__(editor)
        self.setWindowTitle("Unisul RPA • Inspetor web")
        self.resize(900, 570)
        self.setMinimumSize(720, 500)
        self.editor = editor
        self.restaurar_editor = False
        self.web = Inspetor()
        self.pool = ThreadPoolExecutor(max_workers=1)
        self.timer = QTimer(self)
        self.timer.setInterval(100)
        self.timer.timeout.connect(self.avancar)
        self.futuro = None
        self.conectado = self.capturando = False
        self.nomes = set(nomes)
        self.passo = p
        self.resultados = []
        self.imagem = None
        self.motor = dono["motor"] if dono else "Firefox"
        self.limite = min(60000, max(20000, dono["limite"])) if dono else 30000
        l = QVBoxLayout(self)
        l.setContentsMargins(22, 18, 22, 18)
        l.setSpacing(10)

        def linha():
            row = QHBoxLayout()
            row.setSpacing(8)
            l.addLayout(row)
            return row

        r = linha()
        r.addWidget(label("Inspetor web", "heading"))
        r.addStretch()
        r.addWidget(label(self.motor + "   •   Sessão isolada", "sub"))
        r = linha()
        self.url = QLineEdit(dono["url"] if dono else "")
        self.url.setPlaceholderText("https://…")
        self.url.setAccessibleName("Página de teste")
        r.addWidget(self.url, 1)
        self.abrir = botao("Abrir página", None, self.conectar)
        r.addWidget(self.abrir)
        self.indicar = botao("Indicar na página", None, self.indicacao, "primary")
        r.addWidget(self.indicar)
        self.explorar = botao("Explorar árvore", None, self.abrir_arvore)
        r.addWidget(self.explorar)
        self.campos_contexto = {}
        r = linha()
        for chave, dica in [("quadros", "Iframes CSS separados por |"),
                            ("recipiente", "Contêiner CSS, ex. tr"),
                            ("rotulos", "Textos exatos, ex. 102 | SC")]:
            campo = QLineEdit(p.get(chave, ""))
            campo.setPlaceholderText(dica)
            campo.setAccessibleName(dica)
            campo.setToolTip(dica)
            self.campos_contexto[chave] = campo
            campo.textChanged.connect(self.invalidar_contexto)
            r.addWidget(campo, 1)
        self.aviso = label(
            "Abra a página, navegue até o formulário e clique em Indicar na página. Esc cancela a indicação.",
            "hint",
            True,
        )
        self.aviso.setMinimumHeight(37)
        l.addWidget(self.aviso)
        l.addWidget(divisoria())
        r = linha()
        r.addWidget(label("Nome do elemento", "title"))
        self.nome = QLineEdit()
        self.nome.setMaxLength(
            max(64, len(p["nome"])) if p["tipo"] == "element" else 64
        )
        self.nome.setAccessibleName("Nome do elemento")
        r.addWidget(self.nome, 1)
        self.nome.setPlaceholderText("Ex. primeiro_nome")
        self.nome.textChanged.connect(self.controles)
        r.addStretch()
        self.testar = botao("Testar sem clicar", None, self.teste)
        self.destacar = botao("Destacar", None, self.realcar)
        r.addWidget(self.destacar)
        self.recarregar = botao("Recarregar e testar", None, lambda: self.teste(True))
        r.addWidget(self.testar)
        r.addWidget(self.recarregar)
        self.tabela = QTableWidget(0, 5)
        self.tabela.setAccessibleName("Seletores em ordem de tentativa")
        self.tabela.setHorizontalHeaderLabels(
            ["Usar", "Método", "Seletor", "Critério", "Resultado"]
        )
        self.tabela.setSelectionMode(QAbstractItemView.NoSelection)
        self.tabela.verticalHeader().setSectionsMovable(True)
        self.tabela.verticalHeader().setMinimumWidth(32)
        self.tabela.verticalHeader().setToolTip(
            "Arraste o número para mudar a prioridade"
        )
        self.tabela.verticalHeader().setDefaultSectionSize(42)
        self.tabela.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.tabela.setStyleSheet(
            "QTableWidget {border:1px solid #ddd;gridline-color:#eeeeef} QHeaderView::section {background:#f5f5f6;border:0;padding:7px;font-weight:600} QLineEdit,QComboBox {border:0;padding:5px;} QLineEdit:focus {border:1px solid #D71928}"
        )
        for i, w in [(0, 58), (1, 96), (3, 172), (4, 114)]:
            self.tabela.setColumnWidth(i, w)
        l.addWidget(self.tabela, 1)
        l.addWidget(
            label(
                "Arraste uma linha pelo número para mudar a ordem. A primeira opção marcada tem prioridade.",
                "hint",
                True,
            )
        )
        r = linha()
        self.foto = label("")
        r.addWidget(self.foto)
        self.reparar = botao("Recuperar seletor", None, self.recuperar)
        self.reparar.setToolTip("Conservar apenas alternativas confirmadas e retirar seletores ausentes após testar.")
        r.addWidget(self.reparar)
        self.visual = QCheckBox(
            "Salvar recorte no JSON e usar como último recurso em Clique"
        )
        r.addWidget(self.visual)
        r.addStretch()
        l.addWidget(divisoria())
        r = linha()
        self.conta = label("", "hint")
        r.addWidget(self.conta, 1)
        self.cancelar = botao("Cancelar", None, self.reject, "flat")
        self.outro = botao("Guardar e indicar outro", None, lambda: self.salvar(True))
        self.outro.setVisible(p["tipo"] == "browser")
        self.aplicar = botao("Aplicar ao fluxo", None, self.salvar, "primary")
        for b in [self.cancelar, self.outro, self.aplicar]:
            r.addWidget(b)
        self.preencher([], None)
        if p["tipo"] == "element":
            self.nome.setText(p["nome"])
            self.nome.setReadOnly(bool(p["nome"] and p["nome"] not in nomes))
            if p["origem"] in ("CSS", "XPath") and p["seletor"]:
                self.preencher(ordem(p), p.get("imagem"), False)
        for b in self.findChildren(QPushButton):
            b.setAutoDefault(False)
        self.controles()

    def preencher(self, itens, foto, validado=True):
        self.linhas = []
        self.tabela.setRowCount(0)
        self.tabela.setRowCount(len(itens))
        for i, item in enumerate(itens):
            usar = QCheckBox()
            usar.setStyleSheet("padding-left:19px")
            usar.setChecked(True)
            metodo = QComboBox()
            metodo.addItems(["CSS", "XPath"])
            metodo.setCurrentText(item["origem"])
            valor = QLineEdit(item["seletor"])
            valor.setCursorPosition(0)
            valor.setMaxLength(4096)
            criterio = label(item.get("motivo", "Do projeto"), "sub", True)
            estado = label("Único" if validado else "A testar", "title")
            self.linhas.append((usar, metodo, valor, estado))
            for j, w in enumerate([usar, metodo, valor, criterio, estado]):
                self.tabela.setCellWidget(i, j, w)
                w.setAccessibleName(
                    self.tabela.horizontalHeaderItem(j).text() + " " + str(i + 1)
                )
            usar.toggled.connect(self.controles)

            def editado(_, s=estado, c=criterio):
                s.setText("A testar")
                c.setText("Editado")
                self.controles()

            metodo.currentIndexChanged.connect(editado)
            valor.textChanged.connect(editado)
        self.imagem = foto
        self.foto.clear()
        self.foto.setVisible(bool(foto))
        self.visual.setVisible(bool(foto))
        self.visual.setChecked(bool(foto) and not validado)
        if foto:
            w, h, b = decodificar(foto)
            pix = QPixmap.fromImage(QImage(b, w, h, QImage.Format_RGB32))
            self.foto.setPixmap(
                pix.scaled(132, 44, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            )
        self.controles()

    def selecionados(self):
        ordem = self.tabela.verticalHeader()
        return [
            self.linhas[ordem.logicalIndex(i)]
            for i in range(len(self.linhas))
            if self.linhas[ordem.logicalIndex(i)][0].isChecked()
        ]

    def recuperar(self):
        validos = [x for x in self.selecionados() if x[3].text() in ("Único","Reencontrado")]
        if not validos:
            self.aviso.setText("Nenhuma alternativa confirmada. Indique novamente ou explore a árvore.")
            return
        for x in self.linhas:
            if x not in validos:
                x[0].setChecked(False)
        self.aviso.setText("Alternativas não confirmadas desmarcadas. Confira com Destacar antes de aplicar.")

    def contexto_web(self):
        return {k: campo.text().strip() for k, campo in self.campos_contexto.items()}

    def invalidar_contexto(self):
        for linha in self.linhas:
            linha[3].setText("A testar")
        self.controles()

    def abrir_arvore(self):
        from unisul.studio.explorador import Explorador
        def mostrar(itens):
            janela = Explorador(self, itens)
            if janela.exec() and janela.selecionado:
                item = janela.selecionado
                self.web.indicado = None
                for k, campo in self.campos_contexto.items():
                    campo.setText(item["quadros"] if k == "quadros" else "")
                self.preencher([dict(origem="CSS", seletor=item["css"], motivo="Estrutura")], None, False)
                if not self.nome.text():
                    self.nome.setText("alvo_" + str(len(self.nomes) + 1))
                self.aviso.setText("Confira o caminho com Testar sem clicar antes de aplicar.")
            janela.deleteLater()
        self.tarefa(self.web.explorar, mostrar)

    def controles(self, *_):
        livre = self.futuro is None and not self.capturando
        self.url.setEnabled(livre and not self.conectado)
        self.abrir.setEnabled(livre and not self.conectado)
        self.indicar.setEnabled(livre and self.conectado)
        self.explorar.setEnabled(livre and self.conectado)
        for campo in self.campos_contexto.values():
            campo.setEnabled(livre)
        self.tabela.setEnabled(livre)
        self.visual.setEnabled(livre)
        self.nome.setEnabled(livre)
        marcadas = self.selecionados()
        self.reparar.setEnabled(livre and self.conectado and
            any(x[3].text() in ("Único","Reencontrado") for x in marcadas)
            and any(x[3].text() not in ("Único","Reencontrado","A testar") for x in marcadas))
        for b in [self.testar, self.recarregar, self.destacar]:
            b.setEnabled(livre and self.conectado and bool(marcadas))
        nome = self.nome.text().strip()
        valido = (self.nome.isReadOnly() and nome == self.passo["nome"]) or (
            nome.isidentifier() and nome not in self.nomes and nome != "indice"
        )
        pronto = (
            bool(marcadas)
            and valido
            and all(r[3].text() in ("Único", "Reencontrado") for r in marcadas)
        )
        self.outro.setEnabled(livre and pronto)
        self.aplicar.setEnabled(
            livre and (pronto or (not self.linhas and bool(self.resultados)))
        )
        dica = f"{len(self.resultados)} guardado(s)" if self.resultados else ""
        if self.linhas and not valido:
            dica = "Use um nome único, sem espaços."
        elif marcadas and not pronto:
            dica = "Teste ou desmarque os seletores pendentes."
        self.conta.setText(dica)

    def tarefa(self, fn, retorno, *args):
        self.retorno = retorno
        self.futuro = self.pool.submit(fn, *args)
        self.timer.start()
        self.controles()

    def avancar(self):
        if self.futuro is None or not self.futuro.done():
            return
        f, self.futuro = self.futuro, None
        self.timer.stop()
        try:
            self.retorno(f.result())
        except Exception as exc:
            if self.capturando:
                self.restaurar_janelas()
                self.conectado = False
            self.aviso.setText(
                "Falha no inspetor. "
                + (str(exc) or type(exc).__name__).splitlines()[0][:220]
            )
            self.raise_()
            self.activateWindow()
        self.controles()

    def conectar(self):
        url = self.url.text().strip()
        if not url or "{{" in url:
            self.aviso.setText(
                "Informe uma URL de teste completa. O endereço do fluxo será preservado."
            )
            return
        self.aviso.setText("Abrindo o navegador…")

        def conectar():
            self.web.fechar()
            self.web = Inspetor()
            self.web.abrir(self.motor, url, self.limite)

        def aberta(_):
            self.conectado = True
            self.aviso.setText(
                "Página aberta. Clique em Indicar na página e aponte para o alvo no navegador."
            )
            self.raise_()
            self.activateWindow()

        self.tarefa(conectar, aberta)

    def indicacao(self):
        self.capturando = True
        self.restaurar_editor = self.editor.isVisible()
        self.aviso.setText("Selecione o alvo no navegador. Esc cancela a indicação.")
        self.hide()
        self.editor.hide()
        self.prazo = monotonic() + 120
        self.tarefa(self.web.iniciar, lambda _: self.procurar(None))

    def restaurar_janelas(self):
        self.capturando = False
        if self.restaurar_editor:
            self.editor.show()
            self.editor.raise_()
            self.restaurar_editor = False
        self.show()
        self.raise_()
        self.activateWindow()

    def procurar(self, dados):
        if dados is None:
            if monotonic() >= self.prazo:
                self.tarefa(self.web.cancelar, lambda _: self.procurar(False))
            else:
                self.tarefa(self.web.ler_indicacao, self.procurar)
            return
        self.restaurar_janelas()
        if not dados:
            self.aviso.setText("Indicação cancelada. Você pode tentar novamente.")
            return
        if not self.nome.isReadOnly():
            base = dados["nome"]
            nome = base
            n = 2
            while nome in self.nomes or not nome.isidentifier() or nome == "indice":
                if not base.isidentifier():
                    base = "campo_" + base
                nome = f"{base}_{n}"
                n += 1
            self.nome.setText(nome)
        for campo in self.campos_contexto.values():
            campo.clear()
        if dados["itens"]:
            self.preencher(dados["itens"], dados["imagem"])
        else:
            self.preencher(
                [dict(origem="CSS", seletor="", motivo="Manual")], None, False
            )
        msg = "Cada seletor abaixo encontrou apenas o elemento indicado."
        if dados["avisos"]:
            msg += (
                " Possível valor dinâmico descartado em "
                + ", ".join(dados["avisos"])
                + "."
            )
        if not dados["itens"]:
            msg = "Nenhum seletor único encontrado. Indique outro alvo ou digite e teste um seletor abaixo."
        self.aviso.setText(msg)

    def realcar(self):
        itens = [
            dict(origem=m.currentText(), seletor=v.text())
            for _, m, v, _ in self.selecionados()
        ]

        def feito(indice):
            self.aviso.setText(
                f"Alvo destacado no navegador pelo seletor {indice}. Nenhum clique enviado."
            )

        self.tarefa(self.web.destacar, feito, [dict(x, **self.contexto_web()) for x in itens])

    def teste(self, recarregar=False):
        if (
            recarregar
            and QMessageBox.question(
                self,
                "Recarregar página",
                "Recarregar pode descartar dados do formulário ou repetir uma solicitação. Continuar?",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            != QMessageBox.Yes
        ):
            return
        filas = self.selecionados()
        itens = [dict(origem=m.currentText(), seletor=v.text()) for _, m, v, _ in filas]
        self.aviso.setText("Verificando a página…")

        def pronto(estados):
            for linha, s in zip(filas, estados):
                linha[3].setText("Reencontrado" if recarregar and s == "Único" else s)
            self.aviso.setText(
                "Confira o resultado de cada seletor. Um teste positivo vale para esta página e este carregamento."
            )

        if recarregar:
            for linha in self.linhas:
                linha[3].setText("A testar")
        self.tarefa(self.web.testar, pronto, [dict(x, **self.contexto_web()) for x in itens], recarregar)

    def salvar(self, mais=False):
        if self.linhas:
            itens = [
                dict(origem=m.currentText(), seletor=v.text())
                for usar, m, v, _ in self.selecionados()
            ]
            el = dict(
                novo("element"),
                nome=self.nome.text().strip(),
                **itens[0],
                alternativas=itens[1:],
                **self.contexto_web(),
                imagem=self.imagem if self.visual.isChecked() else None,
            )
            self.resultados.append(el)
            self.nomes.add(el["nome"])
        if mais:
            self.preencher([], None)
            self.nome.clear()
            self.indicacao()
        else:
            self.accept()

    def encerrar(self):
        self.timer.stop()
        self.pool.submit(lambda: self.web.fechar())
        self.pool.shutdown(wait=False)
