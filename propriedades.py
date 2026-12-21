"""Propriedades dos controles de fluxo e da busca por texto."""

from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QInputDialog,
    QLineEdit,
    QSizePolicy,
)

from controle import controle
from estilo import botao, label
from logica import JANELAS, OPERADORES, iterar
from tela import Entrada


def detalhe_novo(p):
    t = p["tipo"]
    if t == "group":
        n = sum(1 for _ in iterar(p["acoes"]))
        qtd = "1 passo" if n == 1 else f"{n} passos"
        return qtd + ("   ·   Recolhido" if p["recolhido"] else "")
    if t == "nfe":
        return "Registro → " + p["marca"] + (" · " + p["texto"] if p["texto"] else "")
    if t == "set":
        return p["nome"] + " = " + p["texto"]
    if t == "if":
        return f"{p['texto']} {p['operador'].lower()} " + (
            p["valor"] if p["operador"] not in OPERADORES[-2:] else ""
        )
    if t == "each":
        return (
            "Linhas da planilha"
            if p["fonte"] == "planilha"
            else p["nome"] + " em " + p["texto"]
        )
    if t == "window":
        return p["acao"] + " · " + (p["texto"] or "Selecione a janela")
    if t == "until":
        return f"{p['texto'] or 'Texto na tela'}  ·  até {p['segundos']:g} s"
    if t == "exists":
        return (p["texto"] or "Texto na tela") + " → " + p["nome"]


class Propriedades:
    def inserir_variavel(self, l, entrada):
        refs = list(self.dados[0]) if self.dados else []
        for p in iterar(self.passos):
            if (
                "nome" in p
                and p["nome"]
                and (p["tipo"] != "each" or p["fonte"] == "lista")
            ):
                refs.append(p["nome"])
            if p["tipo"] in ("each", "nfe"):
                refs.append("indice")
        refs = list(dict.fromkeys(refs))
        if not refs:
            return
        w = QComboBox()
        w.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        w.addItems(["Inserir variável ou coluna…"] + refs)

        def inserir(i):
            if i:
                entrada.insert("{{" + refs[i - 1] + "}}")
                w.setCurrentIndex(0)
                entrada.setFocus()

        w.activated.connect(inserir)
        l.addWidget(w)

    def escolher_janela(self):
        try:
            entrada = Entrada()
            try:
                itens = [nome for _, nome in controle(entrada).listar()]
            finally:
                entrada.fechar()
            if not itens:
                raise ValueError("Abra a janela de destino primeiro.")
            nome, ok = QInputDialog.getItem(
                self, "Escolher janela", "Janelas abertas", itens, 0, False
            )
            if ok:
                self.titulo_janela.setText(nome)
        except Exception as exc:
            self.aviso(exc)

    def novas_propriedades(self, l, p, combo):
        t = p["tipo"]

        def dica(s):
            l.addWidget(label(s, "hint", True))

        def campo(rotulo, k, exemplo="", refs=False):
            l.addWidget(label(rotulo, "title"))
            w = QLineEdit(p[k])
            w.setMaxLength(64 if k == "nome" else 4096)
            w.setPlaceholderText(exemplo)
            w.textChanged.connect(lambda s: self.atualizar_campo(k, s))
            l.addWidget(w)
            if refs:
                self.inserir_variavel(l, w)
            return w

        def tempo():
            l.addWidget(label("Tempo limite", "title"))
            w = QDoubleSpinBox()
            w.setRange(0.1, 600)
            w.setDecimals(1)
            w.setSuffix(" s")
            w.setValue(p["segundos"])
            w.valueChanged.connect(lambda v: self.atualizar_campo("segundos", v))
            l.addWidget(w)

        def trocar(k, v):
            self.atualizar_campo(k, v)
            self.propriedades()
            if self.arquivo:
                self.modo_repeticao()

        def check(rotulo, k):
            c = QCheckBox(rotulo)
            c.setChecked(p[k])
            c.clicked.connect(lambda v: self.atualizar_campo(k, v))
            l.addWidget(c)

        if t == "group":
            self.nome_grupo = campo("Nome do grupo", "titulo", "Atividades")
            self.nome_grupo.setMaxLength(100)
            self.nome_grupo.setAccessibleName("Nome do grupo")
            l.addWidget(
                botao(
                    "Adicionar ao grupo",
                    None,
                    lambda: self.selecionar_ramo("acoes"),
                    "accent",
                )
            )
            l.addWidget(
                botao(
                    "Expandir grupo" if p["recolhido"] else "Recolher grupo",
                    None,
                    self.alternar_grupo,
                )
            )
            dica(
                "Arraste uma ação para o centro do grupo ou clique em Adicionar ao grupo e escolha uma ação à esquerda."
            )
            dica(
                "Recolher só oculta os passos no editor. Eles continuam sendo executados na mesma ordem."
            )
        elif t == "nfe":
            opcoes = ["OK", "LANÇADO"]
            combo(
                "Gravar em Registro",
                opcoes,
                opcoes.index(p["marca"]),
                lambda i: self.atualizar_campo("marca", opcoes[i]),
            )
            tempo()
            dica(
                "Só entram IDs com NumNota e Registro vazio. Termine o bloco com o clique de confirmação ou Enter. O Unisul RPA aguarda a mensagem acima e salva o XLSX antes do próximo ID."
            )
            l.addWidget(
                botao(
                    " Adicionar ao bloco",
                    "plus",
                    lambda: self.selecionar_ramo("corpo"),
                    "accent",
                )
            )
            l.addWidget(botao(" Ver notas pendentes", "table", self.prever_notas))
            l.addWidget(
                botao(
                    " Simular em cópia", "save", lambda: self.simular_notas(p["marca"])
                )
            )
        elif t == "set":
            campo("Variável", "nome", "Ex. cliente")
            campo("Valor", "texto", "Ex. Olá, {{Nome}}", True)
            dica(
                "Para usar o valor em outra ação, escreva o nome entre chaves duplas, como {{cliente}}."
            )
        elif t == "window":
            combo(
                "Ação",
                JANELAS,
                JANELAS.index(p["acao"]),
                lambda i: self.atualizar_campo("acao", JANELAS[i]),
            )
            self.titulo_janela = campo(
                "Título da janela", "texto", "Ex. Bloco de Notas"
            )
            l.addWidget(
                botao(" Escolher janela", "window", self.escolher_janela, "accent")
            )
            check("Título exato", "exato")
            tempo()
            dica(
                "Use um título único. Ativar, maximizar ou restaurar interrompe a automação se a janela perder o foco antes de uma interação."
            )
            if self.demo.isChecked():
                dica("Desmarque Usar formulário de teste para controlar janelas.")
        elif t == "if":
            campo("Valor a verificar", "texto", "Ex. {{encontrado}}", True)
            combo(
                "Comparação",
                OPERADORES,
                OPERADORES.index(p["operador"]),
                lambda i: trocar("operador", OPERADORES[i]),
            )
            if p["operador"] not in OPERADORES[-2:]:
                campo("Comparar com", "valor", "Ex. sim", True)
            l.addWidget(
                botao(
                    " Adicionar em Então",
                    "plus",
                    lambda: self.selecionar_ramo("entao"),
                    "accent",
                )
            )
            l.addWidget(
                botao(
                    " Adicionar em Senão", "plus", lambda: self.selecionar_ramo("senao")
                )
            )
            dica(
                "Apenas o ramo escolhido será executado. Depois, o fluxo continua após o bloco."
            )
        elif t == "each":
            fontes = ["planilha", "lista"]
            combo(
                "Percorrer",
                ["Linhas da planilha", "Lista de valores"],
                fontes.index(p["fonte"]),
                lambda i: trocar("fonte", fontes[i]),
            )
            if p["fonte"] == "lista":
                campo("Itens separados por |", "texto", "Ex. Azul | Verde | Rosa", True)
                campo("Variável do item", "nome")
                dica("Use {{item}} com o nome escolhido. {{indice}} começa em 1.")
            else:
                dica(
                    "Importe uma planilha e use {{Coluna}} e {{indice}} aqui dentro. Só o conteúdo do bloco se repete."
                )
            l.addWidget(
                botao(
                    " Adicionar ao bloco",
                    "plus",
                    lambda: self.selecionar_ramo("corpo"),
                    "accent",
                )
            )
        elif t in ("until", "exists"):
            if t == "until":
                tempo()
                check("Parar se o tempo esgotar", "parar")
            campo("Guardar resultado em", "nome")
            dica(
                "O resultado será sim ou não. Use a variável em Se / Senão."
                if t == "exists"
                else "Se o texto aparecer, o resultado será “sim”. Ao esgotar o tempo, o fluxo para ou segue com “não”, conforme a opção acima."
            )
