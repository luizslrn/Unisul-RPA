"""Conferência manual do lote no Studio. Nenhuma ação de tela é disparada aqui."""

from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLineEdit,
    QVBoxLayout,
)

from unisul.studio.estilo import botao, label
from unisul.motor.fluxo import ler
from unisul.dados.notas import Revisao
from unisul.dados.xml_nfe import verificar_lote


def painel_xml(editor, l, p, coluna):
    ativar = QCheckBox("Conferir XMLs antes do lote")
    ativar.setChecked("xml" in p)
    l.addWidget(ativar)

    def alternar(ativo):
        if ativo:
            nomes = editor.dados[0] if editor.dados else {}
            titulo = next(
                (k for k in ("ArquivoXML", "CaminhoXML", "XML") if k in nomes),
                "ArquivoXML",
            )
            p["xml"] = {"coluna": titulo, "pasta": ""}
        else:
            p.pop("xml", None)
        editor.alterado()
        editor.atualizar()

    ativar.clicked.connect(alternar)
    if "xml" not in p:
        return

    def mudar(k, v):
        editor.atualizar_campo("xml", {**p["xml"], k: v})

    coluna(p["xml"]["coluna"], lambda v: mudar("coluna", v))
    l.addWidget(label("Pasta dos XMLs", "title"))
    campo = QLineEdit(p["xml"]["pasta"])
    campo.setMaxLength(4096)
    campo.setPlaceholderText("Mesma pasta da planilha")
    campo.setAccessibleName("Pasta dos XMLs")
    campo.textChanged.connect(lambda v: mudar("pasta", v))
    l.addWidget(campo)

    def escolher():
        pasta = QFileDialog.getExistingDirectory(
            editor,
            "Pasta dos XMLs",
            str(editor.arquivo.parent) if editor.arquivo else "",
        )
        if pasta:
            campo.setText(pasta)

    l.addWidget(botao("Escolher pasta", None, escolher))
    l.addWidget(
        label(
            "Confira o número e o total de cada nota pendente em Ver notas pendentes. Use {{CaminhoXMLValidado}} para preencher o caminho completo.",
            "hint",
            True,
        )
    )


def previa(lote, p):
    docs = verificar_lote(lote, p["xml"]) if "xml" in p else {}
    linhas = []
    for row in lote.pendentes[:100]:
        item = {k: row[k] for k in ("ID", "NumNota", "DataValidade", "Total")}
        if docs:
            item["XML conferido"] = docs[row["ID"]].caminho.name
        linhas.append(item)
    return linhas


class DialogoRevisao(QDialog):
    def __init__(self, editor, revisao, marca):
        super().__init__(editor)
        self.setWindowTitle("Unisul RPA • Revisar interrupção")
        self.setMinimumWidth(505)
        self.resize(550, 440)
        l = QVBoxLayout(self)
        l.setContentsMargins(24, 20, 24, 22)
        l.setSpacing(12)
        row = revisao.row
        lote = revisao.lote
        l.addWidget(label("Revisar interrupção", "heading"))
        l.addWidget(label(str(lote.path), "hint", True))
        l.addWidget(
            label(f"ID {row['ID']}    /    NF-e {row['NumNota']}", "heading", True)
        )
        dado = next((r for r in lote.pendentes if r["ID"] == row["ID"]), row)
        l.addWidget(
            label(
                f"Validade   {dado['DataValidade']}       Total   R$ {dado['Total']}\nRegistro   {row['Registro'] or 'Vazio'}",
                "title",
                True,
            )
        )
        if revisao.legado:
            l.addWidget(
                label(
                    "Aviso de versão anterior. Só o ID e o número da nota puderam ser comparados. Confira os demais dados no ERP.",
                    "hint",
                    True,
                )
            )
        l.addWidget(
            label(
                "Consulte o documento no ERP. Se ainda houver dúvida, cancele e mantenha a execução bloqueada.",
                "",
                True,
            )
        )
        self.opcao = QComboBox()
        self.opcao.setAccessibleName("Resultado da conferência no ERP")
        self.opcao.addItem("Selecione o resultado da conferência", None)
        if row["Registro"]:
            self.opcao.addItem(
                "Registro correto • preservar o valor atual", "preservar"
            )
        else:
            self.opcao.addItem(f"Já lançada no ERP • gravar {marca}", marca)
            self.opcao.addItem("Não lançada • manter na fila", "pendente")
        l.addWidget(self.opcao)
        self.conferido = QCheckBox("Conferi no ERP e não há outra execução ativa.")
        l.addWidget(self.conferido)
        l.addWidget(
            label(
                "A decisão será registrada ao lado da planilha. Para iniciar o próximo lote, use Executar.",
                "hint",
                True,
            )
        )
        linha = QHBoxLayout()
        linha.addStretch()
        cancelar = botao("Cancelar", None, self.reject)
        cancelar.setDefault(True)
        linha.addWidget(cancelar)
        self.aplicar = botao("Salvar decisão", None, self.accept, "primary")
        self.aplicar.setStyleSheet(
            "QPushButton:disabled {background:#e8e8eb; color:#696970; border:1px solid #dedee1}"
        )
        self.aplicar.setAutoDefault(False)
        self.aplicar.setEnabled(False)
        linha.addWidget(self.aplicar)
        l.addLayout(linha)

        def habilitar():
            self.aplicar.setEnabled(
                bool(self.opcao.currentData()) and self.conferido.isChecked()
            )

        self.conferido.toggled.connect(habilitar)
        self.opcao.currentIndexChanged.connect(habilitar)


def revisar(editor, marca):
    if editor.ocupado:
        return
    try:
        revisao = Revisao(editor.arquivo)
        dialogo = DialogoRevisao(editor, revisao, marca)
        if not dialogo.exec() or not dialogo.aplicar.isEnabled():
            return
        destino = revisao.resolver(dialogo.opcao.currentData())
        editor.dados = ler(editor.arquivo)
        editor.lateral()
        editor.estado.setText(
            "Decisão salva. Confira as notas pendentes antes de executar."
        )
        editor.estado.setStyleSheet("")
        editor.aviso(
            f"Revisão salva em {destino.name}. Nenhuma nota foi enviada ao ERP."
        )
    except Exception as exc:
        editor.aviso(str(exc))
