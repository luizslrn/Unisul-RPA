"""Configuração de alvos e prévia compartilhada com a execução."""

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QLineEdit, QCheckBox, QSpinBox

from estilo import label, botao, box
from executar import OCR
from inteligente import (
    PERFIS,
    LADOS,
    preparar_alvo,
    resolver_variaveis,
    ponto_final,
    localizar,
    janela,
    estrutura,
    indicar,
)
from janelas import Seletor
from tela import captura


class PainelInteligente:
    def configurar_inteligente(self, l, p, combo):
        def campo(nome, k, dica):
            l.addWidget(label(nome, "title"))
            w = QLineEdit(p[k])
            w.setAccessibleName(nome)
            w.setPlaceholderText(dica)
            w.setMaxLength(512)
            w.textChanged.connect(lambda txt: self.atualizar_campo(k, txt))
            l.addWidget(w)
            return w

        def perfil(i):
            self.atualizar_campo("perfil", PERFIS[i])
            self.propriedades()

        combo("Método", PERFIS, PERFIS.index(p["perfil"]), perfil)
        i = PERFIS.index(p["perfil"])
        dicas = [
            "Janela local via AT-SPI. Usa somente a estrutura acessível.",
            "Tenta a estrutura, depois o recorte e o texto por OCR. As reservas visuais não validam ID ou tipo.",
            "Usa o recorte exato e depois o texto por OCR na janela visível. Mantenha a escala da captura.",
        ]
        l.addWidget(label(dicas[i], "hint", True))
        l.addWidget(botao("Testar sem clicar", None, self.testar_inteligente, "accent"))
        if i != 2:
            l.addWidget(botao("Indicar controle na tela", None, self.indicar_controle))
        self.valor = campo("Nome ou texto do alvo", "texto", "Ex. Editar")
        self.inserir_variavel(l, self.valor)
        if i != 2:
            campo("Aplicativo", "aplicativo", "Opcional")
            campo("Tipo acessível", "papel", "Ex. button")
            campo("ID do controle", "identificador", "Opcional")
            c = QCheckBox("Aceitar nome aproximado")
            c.setChecked(p["aproximar"])
            c.clicked.connect(lambda v: self.atualizar_campo("aproximar", v))
            l.addWidget(c)
        if i != 0:
            l.addWidget(
                botao("Indicar texto na tela", None, lambda: self.selecionar("texto"))
            )
            l.addWidget(
                botao(
                    "Trocar recorte" if p["imagem"] else "Capturar imagem",
                    None,
                    lambda: self.selecionar("imagem"),
                )
            )
            if p["imagem"]:
                w, h, _ = p["imagem"]
                l.addWidget(
                    botao(
                        f"Remover imagem ({w} × {h})",
                        None,
                        lambda: self.limpar("imagem"),
                    )
                )
            l.addWidget(
                label(
                    "O recorte fica salvo no JSON. Evite capturar dados pessoais.",
                    "hint",
                    True,
                )
            )
        a = campo("Texto da âncora", "ancora", "Opcional, ex. nome na linha")
        self.inserir_variavel(l, a)
        combo(
            "Âncora em relação ao alvo",
            LADOS,
            LADOS.index(p["lado"]),
            lambda i: self.atualizar_campo("lado", LADOS[i]),
        )
        l.addWidget(
            botao("Delimitar área de busca", None, lambda: self.selecionar("area"))
        )
        if p["area"]:
            l.addWidget(botao("Limpar área", None, lambda: self.limpar("area")))
        l.addWidget(label("Ajuste a partir do centro (px)", "title"))
        f, r = box(True)
        for k in ("dx", "dy"):
            w = QSpinBox()
            w.setRange(-4000, 4000)
            w.setValue(p[k])
            w.setPrefix(k[-1].upper() + "   ")
            w.valueChanged.connect(lambda v, k=k: self.atualizar_campo(k, v))
            r.addWidget(w)
        l.addWidget(f)
        combo(
            "Tipo de clique",
            ["Simples", "Duplo", "Botão direito"],
            p["modo"],
            lambda i: self.atualizar_campo("modo", i),
        )

    def indicar_controle(self):
        p = self.bloco[self.i]
        self.ocupado = True
        self.hide()

        def iniciar():
            try:
                info = janela()
                img = captura()
                consulta = OCR.submit(estrutura, info)
                QTimer.singleShot(30, lambda: pronto(consulta, img, info))
            except Exception as exc:
                self.voltar()
                self.aviso(exc)

        def pronto(consulta, img, info):
            if not consulta.done():
                QTimer.singleShot(40, lambda: pronto(consulta, img, info))
                return
            try:
                dados = consulta.result()
                if janela() != info:
                    raise ValueError("A janela mudou. Indique o controle novamente.")
                self.seletor = Seletor(img, True)
                self.seletor.info = "Indique o controle    •    Esc para cancelar"

                def receber(pos):
                    self.seletor.deleteLater()
                    self.voltar()
                    if pos is None:
                        return

                    def preencher(dados):
                        valores = indicar(dados, pos)
                        if any(len(v) > 512 for v in valores.values()):
                            raise ValueError(
                                "Nome de controle muito longo. Delimite a busca por texto."
                            )
                        if p["imagem"] and any(p[k] != v for k, v in valores.items()):
                            self.atualizar_campo("imagem", None)
                        for k, v in valores.items():
                            self.atualizar_campo(k, v)
                        self.propriedades()
                        self.estado.setText(
                            "Controle capturado • confira com Testar sem clicar"
                        )

                    try:
                        preencher(dados)
                    except Exception as exc:
                        self.aviso(exc)

                self.seletor.pronto.connect(receber)
                self.seletor.show()
                self.seletor.raise_()
                self.seletor.activateWindow()
            except Exception as exc:
                self.voltar()
                self.aviso(exc)

        QTimer.singleShot(500, iniciar)

    def testar_inteligente(self):
        def iniciar(passos):
            p = self.bloco[self.i].copy()
            ctx = {**(self.dados[0] if self.dados else {}), **self.resultados}
            p = resolver_variaveis(p, ctx)
            img, area, info = preparar_alvo(p)

            def mostrar(resultado):
                pos, metodo = ponto_final(p, resultado, area)
                alvo = resultado[0].translated(-area.topLeft())
                centro = pos - area.topLeft()
                pin = QPainter(img)
                pin.setPen(QPen(QColor("#D71928"), 3))
                pin.drawRect(alvo.adjusted(-2, -2, 2, 2))
                pin.drawEllipse(centro, 6, 6)
                pin.end()
                detalhe = (
                    alvo.united(alvo.translated(centro - alvo.center()))
                    .adjusted(-100, -65, 100, 65)
                    .intersected(img.rect())
                )
                w = label("")
                w.setAlignment(Qt.AlignCenter)
                w.setPixmap(
                    QPixmap.fromImage(img.copy(detalhe)).scaled(
                        540, 280, Qt.KeepAspectRatio, Qt.SmoothTransformation
                    )
                )
                self.dialogo(f"{metodo}  •  X {pos.x()}  Y {pos.y()}  •  Sem clique", w)

            self.aguardar(OCR.submit(localizar, p, img, area, info), mostrar)

        self.preparar(iniciar)
