"""Configuração de alvos e prévia compartilhada com a execução."""

import sys

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QImage, QColor, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QLineEdit, QCheckBox, QSpinBox

from unisul.studio.estilo import label, botao, box
from unisul.studio.edicao import PassoVisual
from unisul.motor.espera import indicar_espera
from unisul.motor.executar import OCR
from unisul.motor.fluxo import novo
from unisul.sistema.inteligente import (
    PERFIS,
    decodificar,
    perfil_atual,
    LADOS,
    preparar_alvo,
    resolver_variaveis,
    ponto_final,
    localizar,
    janela,
    estrutura,
    indicar,
)
from unisul.studio.janelas import Seletor
from unisul.sistema.tela import captura


# Mantém o formato dos passos antigos e oferece uma única ação no editor.
METODOS = {
    PERFIS[0]: "smart",
    "Texto (OCR)": "ocr",
    "Ponto fixo": "click",
    PERFIS[2]: "smart",
    PERFIS[1]: "smart",
}
TIPOS_CLIQUE = ("Simples", "Duplo", "Botão direito")


def metodo_atual(p):
    if p["tipo"] == "smart":
        return perfil_atual(p)
    return next(nome for nome, tipo in METODOS.items() if tipo == p["tipo"])


class CliqueEmEdicao(PassoVisual):
    """Rascunhos ficam na memória do editor. O JSON contém só o passo em uso."""

    def __init__(self, anterior, metodo):
        tipo = METODOS[metodo]
        super().__init__(novo(tipo))
        self.desativado = getattr(anterior, "desativado", False)
        self.anotacao = getattr(anterior, "anotacao", "")
        self.parada = getattr(anterior, "parada", False)
        self.apelido = getattr(anterior, "apelido", "")
        self.rascunhos = dict(getattr(anterior, "rascunhos", {}))
        self.rascunhos[anterior["tipo"]] = dict(anterior)
        self.update(self.rascunhos.get(tipo, {}))
        if tipo == "smart":
            self["perfil"] = metodo
        self["modo"] = anterior["modo"]
        if tipo != "click" and anterior["tipo"] != "click":
            self.pop("busca", None)
            if "busca" in anterior:
                self["busca"] = dict(anterior["busca"])
            for campo in ("texto", "dx", "dy", "area"):
                self[campo] = anterior[campo]


class PainelInteligente:
    def configurar_clique(self, l, p, combo):
        nomes = list(METODOS)

        def trocar(i):
            destino = nomes[i]
            if (
                METODOS[destino] == "smart"
                and p["tipo"] == "ocr"
                and (len(p["texto"]) > 512 or (p["area"] and min(p["area"][2:]) < 4))
            ):
                self.propriedades()
                self.aviso(
                    "Use até 512 caracteres e uma área de pelo menos 4 × 4 pixels para mudar de método."
                )
                return
            self.bloco[self.i] = CliqueEmEdicao(p, destino)
            self.alterado()
            self.atualizar()

        combo("Localizar por", nomes, nomes.index(metodo_atual(p)), trocar)
        combo(
            "Tipo de clique",
            TIPOS_CLIQUE,
            p["modo"],
            lambda i: self.atualizar_campo("modo", i),
        )

    def configurar_inteligente(self, l, p, combo):
        def campo(nome, k, dica):
            l.addWidget(label(nome, "title"))
            w = QLineEdit(p.get(k, ""))
            w.setAccessibleName(nome)
            w.setPlaceholderText(dica)
            w.setMaxLength(512)
            w.textChanged.connect(lambda txt: self.atualizar_campo(k, txt))
            l.addWidget(w)
            return w

        i = PERFIS.index(perfil_atual(p))
        leitor = (
            "UI Automation do Windows" if sys.platform == "win32" else "AT-SPI do Linux"
        )
        dicas = [
            f"Localiza o controle na janela ativa via {leitor}.",
            "Tenta a estrutura, depois o recorte e o texto por OCR. As reservas visuais não validam ID ou tipo.",
            "Usa o recorte exato e depois o texto por OCR na janela visível. Mantenha a escala da captura.",
        ]
        l.addWidget(label(dicas[i], "hint", True))
        l.addWidget(botao("Testar sem clicar", None, self.testar_inteligente, "accent"))
        if i != 2:
            l.addWidget(botao("Indicar controle na tela", None, self.indicar_controle))
            l.addWidget(botao("Explorar janela", None, self.explorar_janela))
        self.valor = campo("Nome ou texto do alvo", "texto", "Ex. Editar")
        self.inserir_variavel(l, self.valor)
        if i != 2:
            base = l
            l = self.secao_propriedade(base, "Seletor avançado", False)
            campo("Aplicativo", "aplicativo", "Opcional")
            campo("Tipo acessível", "papel", "Ex. button")
            campo(
                "ID do controle",
                "identificador",
                "AutomationId" if sys.platform == "win32" else "Opcional",
            )
            c = QCheckBox("Aceitar nome aproximado")
            c.setChecked(p["aproximar"])
            c.clicked.connect(lambda v: self.atualizar_campo("aproximar", v))
            l.addWidget(c)
            l = base
        if i != 0:
            ajustar = QCheckBox("Tolerar mudança de escala do recorte")
            ajustar.setToolTip("Tenta escalas de 75% a 150% se o recorte exato estiver ausente. Teste na sessão remota.")
            ajustar.setChecked(p.get("ajustar_escala", False))
            ajustar.clicked.connect(lambda v: self.atualizar_campo("ajustar_escala", v))
            l.addWidget(ajustar)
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
                w, h, pixels = decodificar(p["imagem"])
                preview = label("")
                preview.setAlignment(Qt.AlignCenter)
                img = QImage(pixels, w, h, QImage.Format_RGB32)
                preview.setPixmap(
                    QPixmap.fromImage(
                        img.scaled(
                            min(w, 216),
                            min(h, 84),
                            Qt.KeepAspectRatio,
                            Qt.SmoothTransformation,
                        )
                    )
                )
                l.addWidget(preview)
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
        l = self.secao_propriedade(
            l, "Âncora e posição", bool(p["ancora"] or p["area"] or p["dx"] or p["dy"])
        )
        a = campo("Texto da âncora", "ancora", "Opcional, ex. nome na linha")
        self.inserir_variavel(l, a)
        combo(
            "Âncora em relação ao alvo",
            LADOS,
            LADOS.index(p["lado"]),
            lambda i: self.atualizar_campo("lado", LADOS[i]),
            layout=l,
        )
        segunda = campo("Segunda âncora", "segunda_ancora", "Opcional, ex. título da coluna")
        self.inserir_variavel(l, segunda)
        combo("Segunda âncora em relação ao alvo", LADOS, LADOS.index(p.get("segundo_lado", LADOS[0])),
              lambda i: self.atualizar_campo("segundo_lado", LADOS[i]), layout=l)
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

    def explorar_janela(self):
        from unisul.studio.explorador import Explorador
        def abrir(dados):
            dlg = Explorador(self, dados["itens"], True)
            if dlg.exec() and dlg.selecionado:
                item = dlg.selecionado
                campos = {k: item[k] for k in ("texto", "papel", "identificador")}
                campos["aplicativo"] = dados["aplicativo"]
                if any(len(v) > 512 for v in campos.values()):
                    self.aviso("O nome deste controle é longo demais.")
                    return
                self.atualizar_campo("imagem", None)
                for k, v in campos.items():
                    self.atualizar_campo(k, v)
                self.propriedades()
            dlg.deleteLater()
        def iniciar(_):
            self.aguardar(OCR.submit(estrutura, janela()), abrir)
        self.preparar(iniciar)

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
                        if p["tipo"] == "wait_element":
                            so = "win" if sys.platform == "win32" else "linux"
                            alvo = indicar_espera(dados, pos, img, so, p["target"])
                            self.atualizar_campo("target", alvo)
                            self.propriedades()
                            self.estado.setText(
                                "Elemento e imagem de reserva capturados"
                            )
                            return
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
