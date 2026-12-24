"""Propriedades dos controles de fluxo e da busca por texto."""

import sys
from PySide6.QtCore import QByteArray, Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QTabWidget,
    QSpinBox,
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QInputDialog,
    QLineEdit,
    QSizePolicy,
)

from controle import controle
from estilo import botao, label, icone, box, linha
from logica import CAMPOS_ERRO, ROTULOS, JANELAS, OPERADORES, iterar, destino_valido
from tela import Entrada


def detalhe_novo(p):
    t = p["tipo"]
    if t == "wait_element":
        op = p["options"]
        cond = "Aparecer" if op["condition"] == "appear" else "Desaparecer"
        alvo = p["target"]
        sel = alvo.get("win" if sys.platform == "win32" else "linux", {})
        nome = (
            sel.get("name")
            or sel.get("automation_id")
            or ("Imagem" if alvo.get("fallback_image") else "Indique o alvo")
        )
        return f"{cond} · {nome} · {op['timeout_ms'] / 1000:g} s"
    if t == "try":
        n = p["repeticoes"]
        acao = "Continuar" if p["continuar"] else "Interromper"
        texto = "Sem repetição" if not n else f"+{n}  ·  {p['intervalo_ms'] / 1000:g} s"
        return f"{texto}  ·  {acao}" + ("  ·  PNG" if p["capturar"] else "")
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
    def secao_propriedade(self, pai, nome, aberta=True):
        chave = (self.bloco[self.i]["tipo"], nome)
        pai.addSpacing(3)
        pai.addWidget(linha())
        b = botao(nome, None, None, "fold")
        b.setCheckable(True)
        pai.addWidget(b)
        painel, coluna = box(False, (0, 0, 0, 4), 8)
        pai.addWidget(painel)

        def mostrar(valor):
            painel.setVisible(valor)
            self.secoes[chave] = valor
            b.setIcon(icone("down" if valor else "right"))

        b.setChecked(self.secoes.get(chave, aberta))
        mostrar(b.isChecked())
        b.toggled.connect(mostrar)
        return coluna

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
            if p["tipo"] == "try" and (
                self.bloco is p["erro"]
                or any(not destino_valido(f, self.bloco) for f in p["erro"])
            ):
                refs.extend(CAMPOS_ERRO)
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

    def propriedades_espera(self, l, p, combo):
        op = p["options"]

        def mudar(k, v):
            self.atualizar_campo("options", {**p["options"], k: v})

        def escolha(titulo, chave, nomes, valores):
            def trocar(i):
                mudar(chave, valores[i])
                self.propriedades()

            combo(titulo, nomes, valores.index(op[chave]), trocar)

        escolha(
            "Condição", "condition", ["Aparecer", "Desaparecer"], ["appear", "vanish"]
        )
        l.addWidget(botao("Indicar na tela", None, self.indicar_controle, "accent"))
        sistema = "win" if sys.platform == "win32" else "linux"
        abas = QTabWidget()
        for so in (sistema, "linux" if sistema == "win" else "win"):
            pagina = QWidget()
            campos = QVBoxLayout(pagina)
            aba = "Windows" if so == "win" else "Linux"
            abas.addTab(pagina, aba)
            for k, titulo in (
                ("name", "Nome do elemento"),
                ("control_type" if so == "win" else "role", "Tipo acessível"),
                ("automation_id", "ID do controle"),
                ("app", "Aplicativo"),
            ):
                campos.addWidget(label(titulo, "title"))
                w = QLineEdit(p["target"].get(so, {}).get(k, ""))
                w.setMaxLength(512)
                w.setAccessibleName(aba + " • " + titulo)

                def editar(valor, so=so, k=k):
                    alvo = dict(p["target"])
                    seletor = {**alvo.get(so, {}), k: valor}
                    if any(seletor.values()):
                        alvo[so] = seletor
                    else:
                        alvo.pop(so, None)
                    self.atualizar_campo("target", alvo)

                w.textEdited.connect(editar)
                campos.addWidget(w)
        l.addWidget(abas)
        dica = "O recorte fica no JSON. Remova-o se contiver dados privados ou se mudar de alvo."
        if p["target"].get("fallback_image"):
            imagem = p["target"]["fallback_image"]
            from espera import caminho_imagem

            if caminho_imagem(imagem):
                l.addWidget(label(imagem, "hint", True))
            else:
                mini = QPixmap()
                dados = QByteArray.fromBase64(
                    imagem.split(",", 1)[-1].encode("ascii", errors="ignore")
                )
                if mini.loadFromData(dados):
                    preview = label("")
                    preview.setAlignment(Qt.AlignCenter)
                    preview.setPixmap(
                        mini.scaled(
                            min(220, mini.width()),
                            min(90, mini.height()),
                            Qt.KeepAspectRatio,
                            Qt.SmoothTransformation,
                        )
                    )
                    l.addWidget(preview)
                else:
                    l.addWidget(label("Confira a imagem de reserva.", "hint", True))

            def remover():
                self.atualizar_campo(
                    "target",
                    {k: v for k, v in p["target"].items() if k != "fallback_image"},
                )
                self.propriedades()

            l.addWidget(botao("Remover imagem de reserva", None, remover))
            l.addWidget(label(dica, "hint", True))
        else:
            l.addWidget(
                label(
                    "Indicar na tela salva uma imagem de reserva no fluxo.",
                    "hint",
                    True,
                )
            )
        pai = l
        l = self.secao_propriedade(l, "Tempo e condições")
        for chave, titulo in (
            ("timeout_ms", "Tempo limite"),
            ("poll_interval_ms", "Intervalo entre buscas"),
        ):
            l.addWidget(label(titulo, "title"))
            w = QSpinBox()
            w.setAccessibleName(titulo)
            w.setRange(1, 600000)
            w.setSuffix(" ms")
            w.setSingleStep(100)
            w.setValue(op[chave])
            w.valueChanged.connect(lambda v, k=chave: mudar(k, v))
            l.addWidget(w)
        for chave, titulo in (
            ("require_visible", "Exigir visibilidade"),
            ("require_stable", "Exigir posição e tamanho estáveis"),
        ):
            c = QCheckBox(titulo)
            c.setChecked(op[chave])
            c.setEnabled(chave != "require_stable" or op["condition"] == "appear")
            c.clicked.connect(lambda v, k=chave: mudar(k, v))
            l.addWidget(c)
        l = pai
        escolha(
            "Ao esgotar o tempo",
            "on_timeout",
            ["Seguir por Não Encontrado", "Interromper com erro"],
            ["branch_else", "fail"],
        )
        msg = (
            "Encontrado • o elemento desapareceu."
            if op["condition"] == "vanish"
            else "Encontrado • o elemento apareceu."
        )
        msg += (
            " Não Encontrado • o tempo esgotou."
            if op["on_timeout"] == "branch_else"
            else " O erro interrompe o fluxo e ignora o ramo Não Encontrado."
        )
        l.addWidget(label(msg, "hint", True))
        for k in ("encontrado", "nao_encontrado"):
            l.addWidget(
                botao(
                    "Adicionar em " + ROTULOS[k],
                    None,
                    lambda checked=False, k=k: self.selecionar_ramo(k),
                )
            )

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

        if t == "wait_element":
            self.propriedades_espera(l, p, combo)
        elif t == "try":
            for k in ("tentar", "erro"):
                l.addWidget(
                    botao(
                        "Adicionar em Tentar"
                        if k == "tentar"
                        else "Adicionar ao ramo de erro",
                        None,
                        lambda k=k: self.selecionar_ramo(k),
                        "accent" if k == "tentar" else "",
                    )
                )
            l.addWidget(label("Após tratar o erro", "title"))
            destino = QComboBox()
            destino.setAccessibleName("Após tratar o erro")
            destino.addItems(["Interromper o fluxo", "Continuar após o bloco"])
            destino.setCurrentIndex(int(p["continuar"]))
            destino.currentIndexChanged.connect(
                lambda i: self.atualizar_campo("continuar", bool(i))
            )
            l.addWidget(destino)
            l.addWidget(linha())
            l.addWidget(label("Novas tentativas de busca", "title"))
            numero = QSpinBox()
            numero.setRange(0, 5)
            numero.setSpecialValueText("Nenhuma")
            numero.setValue(p["repeticoes"])
            numero.setAccessibleName("Novas tentativas de busca")
            l.addWidget(numero)
            l.addWidget(label("Intervalo entre tentativas", "title"))
            intervalo = QDoubleSpinBox()
            intervalo.setDecimals(3)
            intervalo.setRange(0.1, 60)
            intervalo.setSingleStep(0.1)
            intervalo.setValue(p["intervalo_ms"] / 1000)
            intervalo.setSuffix(" s")
            intervalo.setAccessibleName("Intervalo entre tentativas")
            intervalo.setEnabled(bool(numero.value()))
            l.addWidget(intervalo)
            numero.valueChanged.connect(lambda n: self.atualizar_campo("repeticoes", n))
            numero.valueChanged.connect(lambda n: intervalo.setEnabled(n > 0))
            intervalo.valueChanged.connect(
                lambda v: self.atualizar_campo("intervalo_ms", round(v * 1000))
            )
            dica(
                "Repete apenas a busca que falhou. Cliques já enviados e passos anteriores não se repetem."
            )
            l.addWidget(linha())
            check("Salvar imagem da janela na falha", "capturar")
            dica(
                "O PNG fica neste computador e pode conter dados sensíveis. O caminho aparece no Histórico."
            )
            l.addWidget(label("No ramo de erro", "title"))
            dica(
                "Use {{erro}}, {{passo_erro}}, {{tentativa}} e {{captura_erro}} para consultar a falha."
            )
        elif t == "group":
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
