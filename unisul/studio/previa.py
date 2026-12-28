"""Editor de ações e documentos das prévias."""

from copy import deepcopy
from pathlib import Path
import json
from PySide6.QtCore import Qt, QSignalBlocker
from PySide6.QtWidgets import (
    QLineEdit,
    QCheckBox,
    QSpinBox,
    QTabBar,
    QCompleter,
    QComboBox,
    QInputDialog,
    QFileDialog,
    QTreeWidget,
    QTreeWidgetItem,
)
from unisul.studio.estilo import label, botao, box
from unisul.studio.edicao import editar, aplicar_preferencias, posicoes
from unisul.motor.catalogo import BLOCOS, campos, padrao
from unisul.motor.contrato import desserializar
from unisul.motor.expressoes import FUNCOES, avaliar
from unisul.motor.fluxo import validar, ativos
from unisul.motor.logica import ROTULOS, iterar
from unisul.sistema.inteligente import PERFIS, perfil_atual

TITULOS = dict(
    quadros="Caminho de iframes (CSS separados por |)",
    recipiente="Contêiner ou linha (CSS)", rotulos="Âncoras exatas da linha (separe com |)",
    deslocamento="Direção", pixels="Distância em pixels",
    buscar_aba="Localizar aba por", estado_web="Esperar até",
    entradas="Entradas (interna=externa)", saidas="Saídas (interna=externa)", externo="Externo",
    tabela="Variável da tabela", coluna="Coluna", segunda="Segunda tabela",
    aba="Aba (vazio usa a ativa)", intervalo="Intervalo com cabeçalho",
    inicio="Célula inicial", cabecalho="Incluir cabeçalho", modelo_xlsx="Modelo XLSX (opcional)",
    posicao="Linha (a partir de 1)", linha_json="Linha em JSON", comparacao="Condição",
    criterio="Valor de comparação", numerico="Ordenar por número", decrescente="Decrescente",
    escopo="Escopo",
    nivel="Nível",
    privado="Ocultar conteúdo no histórico",
    frente="Manter em primeiro plano",
    botoes="Botões",
    fechar_s="Fechar após (s, zero desativa)",
    cancelar="Ao cancelar ou expirar",
    opcoes="Opções separadas por | ou {{lista}}",
    estado="Salvar estado em (opcional)",
    ref="Elemento",
    origem="Localizar por",
    nome="Salvar em",
    seletor="Seletor",
    leitura="Ler por",
    aparar="Remover espaços nas pontas",
    formato="Tipo do resultado",
    atributo="Atributo",
    texto="Texto",
    limite="Tempo limite (ms)",
    destino_ref="Elemento de destino",
    caminho="Caminho relativo",
    maximizar="Maximizar",
    fechar="Fechar ao concluir",
    url="URL",
    motor="Navegador",
    formula="Expressão",
    maximo="Máximo de repetições",
    caso1="Caso 1",
    caso2="Caso 2",
    titulo="Nome do subfluxo",
    isolado="Restaurar variáveis ao sair",
    sufixo="Termina em",
    destino="Destino ou novo nome",
    tag="Nome da tag",
    json="Interpretar JSON",
    clicar="Clicar antes de preencher",
    entrada="Método",
    final="Tecla ao terminar",
    conferir="Conferir o conteúdo final",
    tentativas="Novas tentativas",
    depois="Resultado esperado",
    verificar_ref="Elemento de conferência",
    esperado="Valor esperado",
    prazo="Tempo de conferência (ms)",
)
AJUDA = dict(
    web_tab="Aguarda uma única aba com o trecho indicado, inclusive novas janelas da sessão.",
    web_back="Volta à aba inicial e, se marcado, fecha a aba de origem.",
    web_upload="Selecione um campo de arquivo do site. O envio usa um arquivo da pasta de trabalho.",
    web_download="Clica uma vez e salva um novo arquivo. O destino não pode existir.",
    web_ready="Confere o estado do seletor. A estabilidade exige duas leituras do mesmo retângulo.",
    invoke="Use um JSON relativo ao fluxo salvo. Exemplo de entradas separadas por vírgula  •  valor=total, id=codigo",
    declare="A expressão define o valor inicial. Use aspas para texto. Bloco restaura o valor anterior ao sair do ramo ou da iteração.",
    log="Registra no Histórico sem pausar. O nível Fatal também permite continuar o fluxo.",
    message="O resultado pode ser OK, Sim, Não, Cancelar ou Tempo esgotado. Use uma variável para decidir o próximo passo.",
    input="Em Escolha, use duas ou três opções para botões e quatro ou mais para uma lista. Em Senha, a resposta fica oculta nos registros e no depurador.",
    scope="Se o título não for encontrado, o programa indicado será aberto. Deixe o caminho vazio para apenas aguardar.",
    browser="Sessão isolada do Playwright. O navegador fecha ao sair do bloco.",
    choose="Escolhe pelo rótulo em um campo select da página.",
    table="A primeira linha da tabela HTML deve conter títulos únicos.",
    attribute="No desktop, use name, role, id, enabled, rect ou value.",
    http="GET por HTTPS. Use apenas URLs de confiança.",
    xml="Leitura de uma tag única, com ou sem namespace.",
    pdf="Até 100 páginas com texto. PDFs digitalizados precisam de OCR.",
    subflow="Os passos ficam incorporados a este fluxo.",
    expression="Use Numero(Valor01) + Numero(Valor02), Hoje() ou Concatenar(a, b).",
)


class Previa:
    def painel_extra(self, l, p, combo, web=False):
        t = p["tipo"]
        if t in AJUDA:
            l.addWidget(label(AJUDA[t], "hint", True))
        if t == "fill":
            l = self.secao_propriedade(
                l,
                "Alvo e preenchimento",
                web or bool(p.get("ref")),
                contexto="web" if web else "",
            )
        base = l
        for k, esquema in campos(t).items():
            if k in ("ajustar_escala", "segunda_ancora", "segundo_lado"):
                continue
            if k in ("quadros", "recipiente", "rotulos") and p.get("origem") not in ("CSS", "XPath"):
                continue
            if t == "subflow" and k in ("entradas", "saidas", "externo"):
                continue
            if t == "element" and k == "nome":
                from unisul.studio.repositorio import Identidade, gerenciar

                l.addWidget(label("Nome do elemento", "title"))
                exibir = QLineEdit(p["nome"])
                exibir.setAccessibleName("Nome do elemento")
                exibir.setReadOnly(True)
                l.addWidget(exibir)
                l.addWidget(
                    botao(
                        "Renomear e organizar",
                        None,
                        lambda: Identidade(self, self, p).exec(),
                    )
                )
                l.addWidget(
                    botao(
                        "Elementos e seletores", None, lambda: gerenciar(self), "flat"
                    )
                )
                continue
            if k == "opcoes" and p.get("entrada") != "Escolha":
                continue
            if k == "depois":
                l = self.secao_propriedade(
                    base, "Conferir após a ação", p.get(k, "Nenhuma") != "Nenhuma"
                )
            if (
                k in ("verificar_ref", "prazo")
                and p.get("depois", "Nenhuma") == "Nenhuma"
            ):
                continue
            if k == "esperado" and p.get("depois") != "Valor igual":
                continue
            if k == "seletor" and p["origem"] not in ("CSS", "XPath"):
                continue
            nome = {
                ("declare", "nome"): "Nome da variável",
                ("merge_rows", "coluna"): "Chave (vazio empilha linhas)",
                ("unique_rows", "coluna"): "Coluna (vazio compara todas)",
                ("declare", "formula"): "Valor inicial (expressão)",
                ("message", "nome"): "Salvar botão em (opcional)",
                ("message", "titulo"): "Título da janela",
                ("input", "titulo"): "Título da janela",
                ("input", "entrada"): "Tipo de entrada",
                ("input", "texto"): "Pergunta",
                ("input", "cancelar"): "Ao cancelar",
                ("element", "nome"): "Nome do elemento",
                ("scope", "texto"): "Título da janela",
                ("scope", "caminho"): "Programa se ausente (opcional)",
                ("choose", "texto"): "Rótulo da opção",
                ("check_value", "texto"): "Valor esperado",
            }.get((t, k), TITULOS[k])
            v = p.get(k, padrao(esquema))

            def atualizar(x, k=k):
                if t == "element" and k in ("origem", "seletor") and p.get(k) != x:
                    if p.get("alternativas") or p.get("imagem"):
                        p.pop("alternativas", None)
                        p["imagem"] = None
                        self.estado.setText(
                            "Seletor alterado. Reservas anteriores removidas."
                        )
                self.atualizar_campo(k, x)
                if k in ("origem", "depois") or (t == "input" and k == "entrada"):
                    self.propriedades()

            if isinstance(esquema, list):
                combo(
                    nome,
                    esquema,
                    esquema.index(v),
                    lambda i, vs=esquema, fn=atualizar: fn(vs[i]),
                    l,
                )
                continue
            if type(v) == bool:
                w = QCheckBox(nome)
                w.setChecked(v)
                w.clicked.connect(atualizar)
            else:
                l.addWidget(label(nome, "title"))
                if type(v) == int:
                    w = QSpinBox()
                    w.setRange(
                        *{"tentativas": (0, 3), "fechar_s": (0, 86400)}.get(
                            k, (1, 600000)
                        )
                    )
                    w.setValue(v)
                    w.valueChanged.connect(atualizar)
                elif k in ("ref", "destino_ref", "verificar_ref"):
                    w = QComboBox()
                    w.setEditable(True)
                    w.addItems(
                        [""]
                        + [
                            x["nome"]
                            for x in iterar(self.passos)
                            if x["tipo"] == "element"
                        ]
                    )
                    w.setCurrentText(v)
                    w.currentTextChanged.connect(atualizar)
                else:
                    w = QLineEdit(v)
                    w.setMaxLength(4096)
                    w.textChanged.connect(atualizar)
            w.setAccessibleName(nome)
            l.addWidget(w)
            if k == "ref":
                from unisul.studio.repositorio import gerenciar

                l.addWidget(
                    botao(
                        "Elementos e seletores", None, lambda: gerenciar(self), "flat"
                    )
                )
            if t == "invoke" and k == "caminho":
                def escolher_rotina(_, campo=w):
                    if not self.caminho_fluxo:
                        self.aviso("Salve primeiro o fluxo principal.")
                        return
                    principal = Path(self.caminho_fluxo).resolve()
                    caminho, _ = QFileDialog.getOpenFileName(
                        self, "Escolher rotina", str(principal.parent), "Fluxos (*.json)"
                    )
                    if caminho:
                        rotina = Path(caminho).resolve()
                        if rotina == principal or not rotina.is_relative_to(principal.parent):
                            self.aviso("Escolha outro JSON dentro da pasta do projeto.")
                            return
                        campo.setText(rotina.relative_to(principal.parent).as_posix())

                l.addWidget(botao("Escolher rotina", None, escolher_rotina))
            elif t == "scope" and k == "caminho":

                def procurar(_, campo=w):
                    caminho, _ = QFileDialog.getOpenFileName(self, "Escolher programa")
                    if caminho:
                        campo.setText(caminho)

                l.addWidget(botao("Escolher programa", None, procurar))
            elif k in (
                "texto",
                "opcoes",
                "esperado",
                "rotulos", "criterio", "aba", "intervalo", "inicio", "modelo_xlsx",
                "formula",
                "destino",
                "caminho",
                "url",
            ):
                self.inserir_variavel(l, w)
            if k == "formula":
                valores = {**(self.dados[0] if self.dados else {}), **self.resultados}
                nomes = [x["nome"] for x in iterar(self.passos) if "nome" in x]
                comp = QCompleter(
                    sorted(set(nomes + list(valores) + [f + "()" for f in FUNCOES])), w
                )
                comp.setCaseSensitivity(Qt.CaseInsensitive)
                w.setCompleter(comp)
                from unisul.studio.variaveis import validar_formula
                diagnostico = label("", "hint", True)
                l.addWidget(diagnostico)
                def diagnosticar(texto, aviso=diagnostico, conhecidos=set(nomes) | set(valores)):
                    aviso.setText(validar_formula(texto, conhecidos))
                w.textChanged.connect(diagnosticar)
                diagnosticar(w.text())

                def prever():
                    try:
                        r = avaliar(p["formula"], valores, p.get("formato", "Booleano"))
                        self.aviso(f"{type(r).__name__} • {str(r)[:500]}")
                    except Exception as exc:
                        self.aviso(exc)

                def expandida(_, campo=w, dados=valores, opcoes=nomes):
                    from unisul.studio.formulas import Formula
                    editor = Formula(self, campo.text(), dados, opcoes, p.get("formato", "Booleano"))
                    if editor.exec():
                        campo.setText(editor.texto())
                    editor.deleteLater()

                l.addWidget(botao("Editar expressão…", None, expandida))
                l.addWidget(botao("Testar expressão", None, prever))
        if t == "element":
            if p["origem"] == "Desktop":

                def mudar(i):
                    self.atualizar_campo("perfil", PERFIS[i])
                    self.propriedades()

                combo("Método", PERFIS, PERFIS.index(perfil_atual(p)), mudar)
                self.configurar_inteligente(l, p, combo)
            elif p["origem"] == "Área OCR":
                l.addWidget(
                    botao("Delimitar área", None, lambda: self.selecionar("area"))
                )
                if p["area"]:
                    l.addWidget(label(str(p["area"]), "hint"))
        if t == "subflow":
            l.addWidget(botao("Importar passos de JSON", None, self.importar_rotina))
        for k in BLOCOS.get(t, ()):
            l.addWidget(
                botao(
                    "Adicionar em " + ROTULOS[k],
                    None,
                    lambda _, k=k: self.selecionar_ramo(k),
                )
            )

    def importar_rotina(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Importar passos", "", "Fluxo (*.json)"
        )
        if not path:
            return
        try:
            d = json.loads(Path(path).read_text(encoding="utf-8"))
            novos = validar(desserializar(d["passos"], Path(path).parent), False)
            aplicar_preferencias(novos, d.get("editor"))
            from unisul.studio.elementos import ajustar_copias

            ajustar_copias(self.passos, novos)
            teste = deepcopy((self.passos, self.bloco))
            teste[1][self.i]["passos"].extend(novos)
            validar(teste[0], False)
            self.bloco[self.i]["passos"].extend(novos)
            self.alterado()
            self.atualizar()
        except Exception as exc:
            self.aviso(exc)

    def opcao_passo(self, nota):
        p = editar(self.bloco, self.i)
        if nota:
            s, ok = QInputDialog.getText(
                self, "Anotação", "Comentário do passo", text=p.anotacao
            )
            if not ok:
                return
            p.anotacao = s.strip()[:500]
        else:
            p.desativado = not p.desativado
        self.alterado()
        self.atualizar()

    def selecao_execucao(self, modo):
        if modo:
            if (
                self.bloco is not self.passos
                or self.i < 0
                or any(x["tipo"] == "nfe" for x in iterar(self.passos))
            ):
                raise ValueError(
                    "Use uma ação no fluxo principal, fora de lotes de NF-e."
                )
            trecho = (
                self.passos[self.i : self.i + 1]
                if modo == "um"
                else self.passos[self.i :]
            )
            if getattr(trecho[0], "desativado", False):
                raise ValueError("Reative a ação selecionada.")
            defs = [
                x
                for x in self.passos
                if x["tipo"] == "element" and all(x is not y for y in trecho)
            ]
            from unisul.motor.logica import VAR
            from unisul.motor.expressoes import dependencias

            selecao = ativos(defs + trecho)
            nomes = set(self.dados[0] if self.dados else {})
            for item in iterar(selecao):
                requeridas = set()
                for chave, valor in item.items():
                    if isinstance(valor, str) and chave not in ("formula", "seletor"):
                        requeridas.update(m[1].strip() for m in VAR.finditer(valor))
                if "formula" in item and item["tipo"] != "do_until":
                    requeridas.update(dependencias(item["formula"]))
                if requeridas - nomes:
                    raise ValueError(
                        "Execução parcial sem contexto • "
                        + ", ".join(sorted(requeridas - nomes))
                    )
                if "nome" in item and item["tipo"] != "element":
                    nomes.add(item["nome"])
                if item.get("estado"):
                    nomes.add(item["estado"])
                if item["tipo"] == "each":
                    nomes.update(("indice", "linha_planilha"))
                if item["tipo"] == "try":
                    nomes.update(("erro", "passo_erro", "tentativa", "captura_erro"))
            return selecao
        return ativos(self.passos)

    def montar_abas(self):
        self.docs = [None]
        self.indice_doc = 0
        area, l = box(True, (8, 0, 8, 0), 4)
        self.abas = QTabBar()
        self.abas.setExpanding(False)
        self.abas.setTabsClosable(True)
        self.abas.setElideMode(Qt.ElideRight)
        self.abas.setStyleSheet(
            "QTabBar::tab { padding: 6px 10px; border:0; background:#ededee; color:#535458 } QTabBar::tab:selected { background:white; color:#19191c; border-top:2px solid #c91d2d }"
        )
        self.abas.addTab("Fluxo")
        self.reabrir_acoes = self.seta_painel("right", "Mostrar navegação")
        self.reabrir_propriedades = self.seta_painel("left", "Mostrar propriedades", True)
        l.addWidget(self.reabrir_acoes)
        l.addWidget(self.abas, 1)
        l.addWidget(botao("+", None, self.nova_aba, "flat", "Nova aba"))
        l.addWidget(self.reabrir_propriedades)
        self.abas.currentChanged.connect(self.trocar_aba)
        self.abas.tabCloseRequested.connect(self.fechar_aba)
        self.meio.addWidget(area)
        self.nome.textChanged.connect(self.rotulo_aba)

    def rotulo_aba(self, *_):
        if hasattr(self, "abas"):
            self.abas.setTabToolTip(
                self.indice_doc, str(self.caminho_fluxo or "Fluxo sem arquivo")
            )
            self.abas.setTabText(
                self.indice_doc,
                (self.nome.text() or "Fluxo") + (" *" if self.sujo else ""),
            )

    def guardar_aba(self):
        self.gravar_copia()
        campos = "rascunho passos bloco i arquivo caminho_fluxo resumo_fluxo fonte_nao_carregada dados todos sujo logs eventos resultados situacoes historico_edicao".split()
        self.docs[self.indice_doc] = (
            self.nome.text(),
            self.demo.isChecked(),
            {k: getattr(self, k) for k in campos},
        )

    def nova_aba(self):
        if self.ocupado:
            return
        self.docs.append(None)
        self.abas.setCurrentIndex(self.abas.addTab("Meu fluxo"))

    def trocar_aba(self, i):
        if i < 0 or i == self.indice_doc:
            return
        self.guardar_aba()
        self.indice_doc = i
        doc = self.docs[i]
        if not doc:
            self.rascunho = None
            self.definir("Meu fluxo", [])
            return
        nome, demo, campos = doc
        self.__dict__.update(campos)
        self.nome.setText(nome)
        self.nome.setToolTip(nome)
        self.demo.setChecked(demo)
        self.setWindowModified(self.sujo)
        self.historico_edicao.botoes()
        self.abrir_saida(None)
        self.lateral()
        self.atualizar()
        self.estado.setText("Alterações não salvas" if self.sujo else "Pronto")
        self.rotulo_aba()

    def fechar_aba(self, i):
        if self.ocupado:
            return
        self.abas.setCurrentIndex(i)
        if not self.continuar():
            return
        self.descartar_copias(False)
        self.sujo = False
        if len(self.docs) == 1:
            self.definir("Meu fluxo", [])
            return
        self.abas.setCurrentIndex(i - 1 if i else 1)
        with QSignalBlocker(self.abas):
            self.abas.removeTab(i)
        self.docs.pop(i)
        self.indice_doc = self.abas.currentIndex()
        self.mostrar_projeto()

    def montar_projeto(self):
        self.projeto = QTreeWidget()
        self.projeto.setHeaderHidden(True)
        from PySide6.QtGui import QShortcut
        from unisul.studio.repositorio import gerenciar

        painel, l = box(False, (12, 8, 12, 10), 8)
        self.gerenciador = botao(
            "Elementos e seletores",
            None,
            lambda: gerenciar(self),
            "accent",
            "Gerenciar elementos • Ctrl+Shift+E",
        )
        l.addWidget(self.gerenciador)
        from unisul.studio.variaveis import mostrar_variaveis
        l.addWidget(botao("Variáveis e escopos", None, lambda: mostrar_variaveis(self), "flat"))
        l.addWidget(self.projeto, 1)
        self.projeto.setIndentation(13)
        self.paginas.addWidget(painel)
        QShortcut("Ctrl+Shift+E", self, activated=lambda: gerenciar(self))
        self.paginas.currentChanged.connect(self.mostrar_projeto)
        self.projeto.itemActivated.connect(self.abrir_item)

    def mostrar_projeto(self, *_):
        if self.paginas.currentIndex() != 2 or not hasattr(self, "passos"):
            return
        self.projeto.clear()
        arquivos = QTreeWidgetItem(self.projeto, ["Fluxos abertos"])
        for i in range(self.abas.count()):
            w = QTreeWidgetItem(arquivos, [self.abas.tabText(i)])
            w.setData(0, Qt.UserRole, ("aba", i))
        for tipo, titulo, chave in (
            ("element", "Elementos", "nome"),
            ("subflow", "Subfluxos", "titulo"),
        ):
            grupo = QTreeWidgetItem(self.projeto, [titulo])
            caminhos = {}
            for n, (b, i) in enumerate(posicoes(self.passos)):
                if b[i]["tipo"] == tipo:
                    pai = grupo
                    if tipo == "element":
                        app, tela = (
                            getattr(b[i], "aplicacao", ""),
                            getattr(b[i], "tela", ""),
                        )
                        if app or tela:
                            for caminho, texto in [
                                ((app,), app or "Sem aplicação"),
                                ((app, tela), tela or "Sem tela"),
                            ]:
                                if caminho not in caminhos:
                                    caminhos[caminho] = QTreeWidgetItem(pai, [texto])
                                pai = caminhos[caminho]
                    w = QTreeWidgetItem(pai, [b[i][chave]])
                    w.setData(0, Qt.UserRole, ("passo", n))
        if self.arquivo:
            QTreeWidgetItem(self.projeto, [Path(self.arquivo).name])
        self.projeto.expandAll()

    def abrir_item(self, w, *_):
        v = w.data(0, Qt.UserRole)
        if not v:
            return
        if v[0] == "aba":
            self.abas.setCurrentIndex(v[1])
        else:
            b, i = list(posicoes(self.passos))[v[1]]
            self.escolher(i, b)
