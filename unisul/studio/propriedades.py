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

from unisul.sistema.controle import controle
from unisul.studio.painel_notas import painel_xml, revisar
from unisul.studio.estilo import botao, label, icone, box, linha
from unisul.motor.logica import (
    CELULAS,
    CAMPOS_ERRO,
    ROTULOS,
    JANELAS,
    OPERADORES,
    iterar,
    destino_valido,
    filtrar_linhas,
)
from unisul.sistema.tela import Entrada


def detalhe_novo(p):
    t = p["tipo"]
    from unisul.motor.catalogo import ACOES

    if t == "log":
        return (
            p["nivel"]
            + "  ·  "
            + ("[Mensagem privada]" if p["privado"] else p["texto"])
        )
    if t == "input":
        return p.get("entrada", "Texto") + "  →  " + p["nome"]
    if t == "message":
        return p.get("botoes", "OK / Cancelar") + "  ·  " + p["texto"]
    if t in ACOES:
        return (
            "  ·  ".join(
                str(p[k])
                for k in (
                    "nome",
                    "origem",
                    "ref",
                    "titulo",
                    "texto",
                    "caminho",
                    "url",
                    "formula",
                )
                if p.get(k)
            )
            or "Configurar ação"
        )
    if t in CELULAS:
        alvo = p["alvo"] or "Selecione o destino"
        if p["modo"] == "coluna":
            alvo += " (linha atual)"
        return (
            alvo + " → " + p["nome"]
            if t == "read_cell"
            else alvo
            + " ← "
            + ("Limpar" if p["limpar"] else p["texto"] or "Defina o valor")
        )
    if t == "continue":
        return "Pular o restante deste item"
    if t == "break":
        return "Sair do Para cada atual"
    if t == "wait_element":
        op = p["options"]
        cond = "Aparecer" if op["condition"] == "appear" else "Desaparecer"
        alvo = p["target"]
        sel = alvo.get("win" if sys.platform == "win32" else "linux", {})
        nome = (
            alvo.get("ref")
            or sel.get("name")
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
        return (
            ("XML · " if "xml" in p else "")
            + "Registro → "
            + p["marca"]
            + (" · " + p["texto"] if p["texto"] else "")
        )
    if t == "set":
        return p["nome"] + " = " + p["texto"]
    if t == "if":
        return f"{p['texto']} {p['operador'].lower()} " + (
            p["valor"] if p["operador"] not in OPERADORES[-2:] else ""
        )
    if t == "each" and p.get("filtro"):
        f = p["filtro"]
        return (
            "Planilha  ·  "
            + f["coluna"]
            + " "
            + f["operador"].lower()
            + (" " + f["valor"] if f["operador"] not in OPERADORES[-2:] else "")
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
    def secao_propriedade(self, pai, nome, aberta=True, contexto=""):
        chave = (self.bloco[self.i]["tipo"], nome, contexto)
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
            if p.get("estado"):
                refs.append(p["estado"])
            if p["tipo"] in ("each", "nfe"):
                refs.append("indice")
                if p["tipo"] == "nfe" and "xml" in p:
                    refs.append("CaminhoXMLValidado")
                if (
                    p["tipo"] == "each"
                    and p["fonte"] == "planilha"
                    and any(x["tipo"] in CELULAS for x in iterar(self.passos))
                ):
                    refs.append("linha_planilha")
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
        nomes = [""] + [
            x["nome"] for x in iterar(self.passos) if x["tipo"] == "element"
        ]
        ref = p["target"].get("ref", "")
        if ref not in nomes:
            nomes.append(ref)

        def vincular(i):
            if p["target"] and not self.confirmar(
                "Trocar elemento", "Substituir o seletor atual?"
            ):
                self.propriedades()
                return
            self.atualizar_campo("target", {"ref": nomes[i]} if i else {})
            self.propriedades()

        if len(nomes) > 1:
            combo("Elemento do projeto", nomes, nomes.index(ref), vincular)
        from unisul.studio.repositorio import gerenciar

        l.addWidget(
            botao("Elementos e seletores", None, lambda: gerenciar(self), "flat")
        )
        if not ref:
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
                from unisul.motor.espera import caminho_imagem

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

        def coluna(atual, fn):
            l.addWidget(label("Coluna", "title"))
            w = QComboBox()
            w.setEditable(True)
            w.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
            w.setAccessibleName("Coluna")
            w.addItems(list(self.dados[0]) if self.dados else [])
            w.lineEdit().setPlaceholderText("Título da coluna")
            w.setCurrentText(atual)
            w.currentTextChanged.connect(fn)
            l.addWidget(w)

        def mostrar_fonte():
            if self.arquivo:
                l.addWidget(
                    botao(
                        self.arquivo.name
                        if len(self.arquivo.name) < 29
                        else self.arquivo.name[:25] + "…",
                        None,
                        self.amostra,
                        "flat",
                        str(self.arquivo),
                    )
                )
            else:
                l.addWidget(botao("Importar planilha", None, self.importar))

        if t in CELULAS:
            mostrar_fonte()
            modos = ["celula", "coluna"]

            def modo(i):
                if p["modo"] != modos[i]:
                    p["alvo"] = ""
                    trocar("modo", modos[i])

            combo(
                "Localizar por",
                ["Endereço da célula", "Coluna da linha atual"],
                modos.index(p["modo"]),
                modo,
            )
            if p["modo"] == "coluna":
                coluna(p["alvo"], lambda s: self.atualizar_campo("alvo", s))
                dica(
                    "Use dentro de Para cada com linhas da planilha. O robô mantém a linha original após a filtragem."
                )
            else:
                campo("Célula", "alvo", "Ex. B2 ou G{{linha_planilha}}", True)
                dica(
                    "O endereço usa a primeira aba ou o CSV importado. A linha 1 contém os títulos."
                )
            l.addWidget(linha())
            if t == "read_cell":
                campo("Guardar resultado em", "nome")
            else:
                limpar = QCheckBox("Limpar conteúdo")
                limpar.setChecked(p["limpar"])
                limpar.clicked.connect(lambda ativo: trocar("limpar", ativo))
                l.addWidget(limpar)
                if not p["limpar"]:
                    campo("Texto a gravar", "texto", "Ex. OK ou {{status}}", True)
                    dica("Grava como texto. Valores vazios não apagam a célula.")
                else:
                    dica(
                        "Apaga o valor da célula. O cabeçalho e as fórmulas são protegidos."
                    )
                dica(
                    "Simulação em memória. O arquivo não será alterado."
                    if self.demo.isChecked()
                    else "Cada alteração é salva imediatamente. Uma cópia é criada antes da primeira gravação."
                )
        elif t in ("continue", "break"):
            dica(
                "Pula as ações restantes e segue para o próximo item do Para cada mais próximo."
                if t == "continue"
                else "Encerra o Para cada mais próximo e segue para a ação depois dele."
            )
        elif t == "wait_element":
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
            l.addWidget(
                botao("Revisar interrupção", None, lambda: revisar(self, p["marca"]))
            )
            painel_xml(self, l, p, coluna)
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

            def fonte(i):
                if fontes[i] == "lista":
                    p.pop("filtro", None)
                trocar("fonte", fontes[i])

            combo(
                "Percorrer",
                ["Linhas da planilha", "Lista de valores"],
                fontes.index(p["fonte"]),
                fonte,
            )
            if p["fonte"] == "lista":
                campo("Itens separados por |", "texto", "Ex. Azul | Verde | Rosa", True)
                campo("Variável do item", "nome")
                dica("Use {{item}} com o nome escolhido. {{indice}} começa em 1.")
            else:
                mostrar_fonte()
                ativar = QCheckBox("Filtrar registros")
                ativar.setChecked("filtro" in p)
                l.addWidget(ativar)

                def filtrar(ativo):
                    if ativo:
                        p["filtro"] = {
                            "coluna": "",
                            "operador": "Está vazio",
                            "valor": "",
                        }
                    else:
                        p.pop("filtro", None)
                    self.alterado()
                    self.atualizar()

                ativar.clicked.connect(filtrar)
                if "filtro" in p:
                    f = p["filtro"]

                    def alterar(k, v):
                        self.atualizar_campo("filtro", {**p["filtro"], k: v})

                    coluna(f["coluna"], lambda v: alterar("coluna", v))
                    combo(
                        "Condição",
                        OPERADORES,
                        OPERADORES.index(f["operador"]),
                        lambda i: trocar(
                            "filtro", {**p["filtro"], "operador": OPERADORES[i]}
                        ),
                    )
                    if f["operador"] not in OPERADORES[-2:]:
                        l.addWidget(label("Comparar com", "title"))
                        valor = QLineEdit(f["valor"])
                        valor.setMaxLength(4096)
                        valor.textEdited.connect(lambda s: alterar("valor", s))
                        l.addWidget(valor)
                        self.inserir_variavel(l, valor)

                    def prever():
                        from unisul.studio.janelas import tabela

                        try:
                            dados = filtrar_linhas(self.dados, p["filtro"], {})
                        except ValueError as exc:
                            self.aviso(str(exc))
                            return
                        if not dados:
                            self.aviso("Nenhum registro atende ao filtro.")
                            return
                        self.dialogo(
                            f"{len(dados)} de {len(self.dados)} registros • prévia de até 100 linhas",
                            tabela(dados[:100]),
                        )

                    l.addWidget(botao("Ver registros filtrados", None, prever))
                dica(
                    "Use {{Coluna}} para ler a linha atual. {{indice}} conta os itens selecionados a partir de 1."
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
