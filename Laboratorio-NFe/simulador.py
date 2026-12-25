"""Central local para testes do Unisul 0.15. A planilha é aberta somente para leitura."""

import io
import json
import re
import sys
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from defusedxml.ElementTree import parse
from openpyxl import load_workbook
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QApplication,
    QLabel,
    QLineEdit,
    QPushButton,
    QWidget,
    QMessageBox,
)

SESSAO = len(sys.argv) == 2
BASE = Path(sys.argv[1]).resolve() if SESSAO else Path(__file__).resolve().parent
ARQUIVO = BASE / "notas.xlsx"
DIARIO = BASE / "confirmacoes.jsonl"
VERDE, CINZA, TINTA = "#00765f", "#526977", "#112f39"
CENTRO = Qt.AlignCenter
DIR = Qt.AlignRight | Qt.AlignVCenter


def importar(nome):
    if not re.fullmatch(r"[0-9]+\.xml", nome):
        raise ValueError("Informe o nome do arquivo na pasta xml.")
    pasta = BASE / "xml"
    arquivo = pasta / nome
    if arquivo.is_symlink() or not arquivo.is_file() or arquivo.stat().st_size > 100000:
        raise ValueError("XML ausente ou fora do padrão de teste.")
    raiz = parse(arquivo).getroot()
    ns = {"": "http://www.portalfiscal.inf.br/nfe"}
    inf = raiz.find("infNFe", ns)
    if inf is None:
        raise ValueError("XML sem infNFe.")
    numero = inf.findtext("ide/nNF", namespaces=ns)
    emitente = inf.findtext("emit/xNome", namespaces=ns)
    valor = Decimal(inf.findtext("total/ICMSTot/vNF", namespaces=ns))
    prods = inf.findall("det/prod", ns)
    soma = sum(
        Decimal(p.findtext("qCom", namespaces=ns))
        * Decimal(p.findtext("vUnCom", namespaces=ns))
        for p in prods
    )
    if not prods or not emitente or not numero or valor != soma:
        raise ValueError("XML incompleto ou soma dos itens divergente.")
    return numero, emitente, valor, len(prods)


def br(v):
    return f"{v:,.2f}".translate(str.maketrans(".,", ",."))


class Central(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(
            "Unisul - Laboratorio NF-e 015" + (" - " + BASE.name if SESSAO else "")
        )
        self.setWindowFlag(Qt.FramelessWindowHint)
        self.setStyleSheet("background:#edf2f3;color:#112f39")
        self.registros = (
            []
            if not DIARIO.exists()
            else [
                json.loads(linha)
                for linha in DIARIO.read_text(encoding="utf8").splitlines()
            ]
        )
        self.ultima = None
        tela = QApplication.primaryScreen().geometry()
        self.setGeometry(tela)
        w, h = tela.width(), tela.height()
        borda = 28
        r = w - 392
        base = 355
        linha = min(65, (h - base - 107) // 5)
        self.rotulo(0, 0, w, 61, "", fundo="#103d42")
        self.rotulo(30, 0, 170, 61, "UNISUL   /   RPA", 17, "white", True)
        self.rotulo(
            222,
            0,
            525,
            61,
            "Portal de compras     /     Central de compras",
            16,
            "#dcf7ef",
        )
        self.rotulo(w - 344, 0, 210, 61, "AMBIENTE DE TESTE", 13, "#97ead2", True, DIR)
        sair = QPushButton("Sair", self)
        sair.setGeometry(w - 105, 14, 76, 33)
        sair.setFocusPolicy(Qt.NoFocus)
        sair.setStyleSheet(
            "background:#28545a;color:white;font-size:14px;border:0;border-radius:4px"
        )
        sair.clicked.connect(self.close)
        self.painel(28, 84, r - 48, 251)
        self.estado = self.rotulo(
            42, 108, 334, 62, "Nova nota", 27, TINTA, True, fundo="white"
        )
        self.info = self.rotulo(
            380,
            108,
            r - 425,
            62,
            "Preencha os campos na ordem indicada.",
            15,
            CINZA,
            False,
            DIR,
        )
        self.campos = []
        x = 48
        for nome, fracao in zip(
            ["ID", "Nº da NF-e", "Data de validade", "Arquivo XML", "Total (R$)"],
            [0.11, 0.18, 0.24, 0.27, 0.20],
        ):
            tam = int((r - 77) * fracao)
            self.rotulo(x, 177, tam, 26, nome, 14, CINZA, True)
            c = QLineEdit(self)
            c.setGeometry(x, 209, tam - 12, 44)
            c.setStyleSheet(
                "QLineEdit{background:white;border:1px solid #bdcdd1;border-radius:4px;padding:6px;font-size:17px;color:#112f39} QLineEdit:focus{border:2px solid #00806a;background:#effbf7;padding:5px}"
            )
            self.campos.append(c)
            x += tam
        self.campos[0].textChanged.connect(self.nova)
        self.campos[3].editingFinished.connect(self.prever)
        self.campos[-1].returnPressed.connect(self.confirmar)
        self.detalhe = self.rotulo(
            48, 265, r - 294, 52, "Aguardando o arquivo da pasta xml.", 15, CINZA
        )
        self.botao = QPushButton("Confirmar    ↵", self)
        self.botao.setGeometry(r - 228, 271, 186, 42)
        self.botao.setFocusPolicy(Qt.NoFocus)
        self.botao.setStyleSheet(
            "background:#00765f;color:white;font:bold 16px 'Arial';border:0;border-radius:5px"
        )
        self.botao.clicked.connect(self.confirmar)
        self.painel(28, base, r - 48, h - base - borda)
        self.rotulo(48, base + 5, 340, 50, "Notas confirmadas", 20, TINTA, True)
        self.soma = self.rotulo(390, base + 5, r - 433, 50, "", 16, VERDE, True, DIR)
        self.grade = []
        for i in range(6):
            y = base + 55 if not i else base + 91 + (i - 1) * linha
            altura = linha if i else 36
            self.rotulo(
                29,
                y,
                r - 50,
                altura,
                "",
                fundo=("#e6eff0" if not i else "#f7fafb" if i % 2 == 0 else "white"),
            )
            row = []
            for j, (nome, ini, fim) in enumerate(
                zip(
                    ["ID", "NF-e", "Emitente", "Validade", "Total (R$)"],
                    [0, 0.09, 0.24, 0.58, 0.79],
                    [0.09, 0.24, 0.58, 0.79, 1],
                )
            ):
                row.append(
                    self.rotulo(
                        48 + int(ini * (r - 90)),
                        y,
                        int((fim - ini) * (r - 90)),
                        altura,
                        "" if i else nome,
                        15 if i else 13,
                        TINTA if i else CINZA,
                        j == 4 or not i,
                        DIR if j == 4 else Qt.AlignVCenter,
                    )
                )
            if i:
                self.grade.append(row)
        self.painel(r, 84, 364, h - 112)
        self.rotulo(r + 22, 99, 309, 37, "notas.xlsx", 21, TINTA, True)
        self.rotulo(
            r + 22, 137, 320, 27, "Coluna Registro  •  leitura do arquivo", 14, CINZA
        )
        self.resumo = self.rotulo(r + 22, 175, 320, 40, "", 17, VERDE, True)
        self.barra = self.rotulo(r + 22, 224, 320, 6, "", fundo="#dce8e7")
        self.feito = self.rotulo(r + 22, 224, 0, 6, "", fundo="#008168")
        self.linhas = []
        delta = (h - 338) // 6
        for i in range(6):
            y = 248 + i * delta
            self.rotulo(r + 22, y, 320, 1, "", fundo="#e2eaec")
            self.linhas.append(
                [
                    self.rotulo(r + 22, y, 65, delta, "", 14, CINZA),
                    self.rotulo(r + 88, y, 101, delta, "", 16, TINTA, True),
                    self.rotulo(r + 183, y, 159, delta, "", 15, CINZA, True, DIR),
                ]
            )
        self.rodape = self.rotulo(
            r + 22, h - 86, 330, 42, "Sim = registro anterior ao teste", 14, CINZA
        )
        self.campos[0].setFocus()
        self.atualizar()
        self.ler()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.ler)
        self.timer.start(120)

    def rotulo(
        self,
        x,
        y,
        w,
        h,
        txt,
        tam=15,
        cor=TINTA,
        bold=False,
        align=Qt.AlignVCenter,
        fundo="transparent",
    ):
        q = QLabel(txt, self)
        q.setTextFormat(Qt.PlainText)
        q.setGeometry(x, y, w, h)
        q.setAlignment(align)
        q.setStyleSheet(
            f"font-size:{tam}px;font-weight:{700 if bold else 400};background:{fundo};color:{cor};border:0"
        )
        return q

    def painel(self, x, y, w, h):
        self.rotulo(x, y, w, h, "").setStyleSheet(
            "background:white;border:1px solid #d5e1e3;border-radius:8px"
        )

    def ler(self):
        try:
            arq = ARQUIVO.read_bytes()
            if arq == self.ultima:
                return
            livro = load_workbook(io.BytesIO(arq), read_only=True, data_only=True)
            try:
                rows = list(livro.worksheets[0].values)[1:]
            finally:
                livro.close()
            if len(rows) != 6:
                raise ValueError("Use a planilha do kit.")
            ok = 0
            for (a, b, c), row in zip(self.linhas, rows):
                a.setText(f"ID {row[0]}")
                b.setText(str(row[1]))
                status = str(row[6] or "")
                ok += int(status == "OK")
                c.setText(status or "Pendente")
                cor = VERDE if status == "OK" else "#986000" if status else CINZA
                c.setStyleSheet(
                    f"background:transparent;color:{cor};font-size:15px;font-weight:600"
                )
            self.resumo.setText(f"{ok} de 5 marcadas com OK")
            self.feito.setFixedWidth(min(320, ok * 64))
            self.ultima = arq
        except Exception:
            self.resumo.setText("Não foi possível ler notas.xlsx")
            self.ultima = None

    def nova(self, txt):
        if txt:
            self.estado.setText("Nova nota")
            self.info.setText("Conferência do documento")
            self.detalhe.setText("Aguardando o arquivo da pasta xml.")

    def prever(self):
        try:
            n, emit, v, q = importar(self.campos[3].text())
            self.detalhe.setText(f"{emit}    •    {q} itens    •    R$ {br(v)}")
            self.info.setText(f"XML importado   /   NF-e {n}")
        except Exception:
            self.detalhe.setText("Confira o arquivo XML.")

    def confirmar(self):
        try:
            chave, num, data, xml, total = [
                campo.text().strip() for campo in self.campos
            ]
            n, emit, valor, q = importar(xml)
            if not chave.isdigit() or n != num:
                raise ValueError("Confira ID e número da nota.")
            if any(doc["ID"] == chave or doc["NumNota"] == n for doc in self.registros):
                raise ValueError("ID ou nota já confirmado.")
            if not re.fullmatch(r"\d{2}/\d{2}/\d{4}", data):
                raise ValueError("Data inválida.")
            datetime.strptime(data, "%d/%m/%Y")
            if Decimal(total.replace(",", ".")) != valor:
                raise ValueError("Total diferente do XML.")
            doc = dict(
                ID=chave,
                NumNota=n,
                DataValidade=data,
                ArquivoXML=xml,
                Total=total,
                Emitente=emit,
                Hora=datetime.now().isoformat(timespec="milliseconds"),
            )
            with DIARIO.open("a", encoding="utf8") as f:
                f.write(json.dumps(doc, ensure_ascii=False) + "\n")
        except Exception as exc:
            self.estado.setText("Nota recusada")
            self.info.setText(str(exc)[:48])
            return
        self.registros.append(doc)
        self.atualizar()
        for c in self.campos:
            c.clear()
        self.campos[0].setFocus()
        self.info.setText(f"ID {chave}   /   NF-e {n}   /   R$ {br(valor)}")
        self.estado.setText("Nota confirmada")

    def atualizar(self):
        soma = Decimal("0")
        for linha, doc in zip(self.grade, self.registros):
            v = Decimal(doc["Total"].replace(",", "."))
            soma += v
            for celula, txt in zip(
                linha,
                [
                    doc["ID"],
                    doc["NumNota"],
                    doc["Emitente"],
                    doc["DataValidade"],
                    br(v),
                ],
            ):
                celula.setText(txt)
        self.soma.setText(f"Total confirmado    R$ {br(soma)}")


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    t = app.primaryScreen()
    if t.size().width() < 1200 or t.size().height() < 700 or t.devicePixelRatio() != 1:
        QMessageBox.warning(
            None,
            "Laboratório",
            "Use o monitor principal com pelo menos 1200 × 700 e escala de 100% para o OCR deste fluxo.",
        )
        sys.exit(1)
    janela = Central()
    janela.showFullScreen()
    sys.exit(app.exec())
