"""Ações cooperativas. Acesso à tela e ao clipboard permanece na thread Qt."""

from time import monotonic
from PySide6.QtCore import QRect
from PySide6.QtWidgets import QApplication
from unisul.motor.interacao import dialogo, Senha
from unisul.motor.logica import VAR
from unisul.motor.expressoes import avaliar, converter
from unisul.motor.logica import ControleLaco, substituir_vars
from unisul.motor.tratamento import Interrupcao
from unisul.dados.operacoes import ARQUIVOS, operar, consultar
from unisul.sistema.aplicativo import abrir_programa
from unisul.sistema.controle import controle, localizar_janela
from unisul.sistema.inteligente import (
    estrutura,
    localizar,
    preparar_alvo,
    verificar_alvo,
    resolver_variaveis,
    ponto_final,
    SemEstrutura,
    Encoberto,
)
from unisul.sistema.tela import Ausente, reconhecer, captura
from unisul.sistema.web import Navegador


def texto_imagem(img):
    return "\n".join(
        " ".join(w[0] for w in linha) for linha in reconhecer(img, img.height() < 90)
    )


def executar_async(pool, fn, *args):
    futuro = pool.submit(fn, *args)
    while not futuro.done():
        yield 0.03
    return futuro.result()


class Extensoes:
    def alvo(self, nome, c):
        ref = substituir_vars(nome, c)
        if ref not in self.elementos:
            raise ValueError("Referência desconhecida • " + ref)
        p = self.elementos[ref]
        if bool(self.web) != (p["origem"] in ("CSS", "XPath")):
            raise ValueError("Elemento de outro ambiente • " + ref)
        if p.get("rotulos") and p["origem"] in ("CSS", "XPath"):
            textos = [substituir_vars(x, c).strip() for x in p["rotulos"].split("|")]
            if any(not s or "|" in s for s in textos):
                raise ValueError("Confira as âncoras da linha.")
            return dict(p, rotulos="|".join(textos))
        return resolver_variaveis(p, c) if p["origem"] == "Desktop" else p

    def consultar_alvo(self, p, acao, valor="", extra=None):
        if p["origem"] in ("CSS", "XPath"):
            if acao == "ler" and valor == "OCR":
                raise ValueError("Use um alvo de desktop para OCR.")
            if not self.web:
                raise ValueError("Use o elemento dentro de Usar navegador.")
            return (
                yield from executar_async(
                    self.pool, self.web.executar, p, acao, valor, extra
                )
            )
        self.verificar()
        img, area, info = preparar_alvo(p)
        item = None
        if p["origem"] == "Área OCR":
            if acao != "ler":
                raise ValueError("Área OCR serve somente para leitura de texto.")
            ret = area
        else:
            resultado = yield from executar_async(
                self.pool, localizar, p, img, area, info
            )
            ret, metodo = resultado
            pos, _ = ponto_final(p, resultado, area)
            self.verificar((pos.x(), pos.y()))
            verificar_alvo(img, area, info, pos)
            if acao == "presente":
                return ret.getRect()
            if acao == "ponto":
                return pos
            if acao == "smart":
                if metodo not in ("Estrito", "Aproximado"):
                    yield 0.12
                    self.verificar()
                    nova, recorte, janela = preparar_alvo(p)
                    segunda = yield from executar_async(
                        self.pool, localizar, p, nova, recorte, janela
                    )
                    if segunda != resultado or recorte != area:
                        raise ValueError("O alvo visual mudou antes do clique. Aguarde a tela estabilizar.")
                    self.verificar((pos.x(), pos.y()))
                    verificar_alvo(nova, recorte, janela, pos)
                self.entrada.clicar(pos.x(), pos.y(), valor)
                return
            if acao == "hover":
                self.entrada.mover(pos.x(), pos.y())
                return
            if acao not in ("ler", "attribute"):
                raise ValueError("Ação disponível apenas para alvos web.")
            if metodo in ("Estrito", "Aproximado") and (
                acao == "attribute" or valor != "OCR"
            ):
                dados = yield from executar_async(self.pool, estrutura, info)
                itens = [
                    i
                    for i in dados["itens"]
                    if QRect(*i["caixa"]) == ret
                    and all(
                        not p[k] or p[k] == i[k] for k in ("identificador", "papel")
                    )
                ]
                if len(itens) != 1:
                    raise ValueError("O alvo mudou ou está ambíguo.")
                item = itens[0]
                self.verificar()
                verificar_alvo(img, area, info, pos)
                if acao == "attribute" and valor not in ("value", "valor"):
                    chave = {
                        "name": "texto",
                        "role": "papel",
                        "id": "identificador",
                        "enabled": "ativo",
                        "rect": "caixa",
                    }.get(valor)
                    if not chave:
                        raise ValueError("Use name, role, id, enabled, rect ou value.")
                    return item[chave]
                if valor == "Nome":
                    return item["texto"]
                leitura = yield from executar_async(
                    self.pool,
                    estrutura,
                    info,
                    dict(alvo=item, pontos=[[pos.x(), pos.y()]], ler=True),
                )
                self.verificar()
                if not leitura.get("livre"):
                    raise ValueError("Alvo encoberto.")
                if leitura.get("valor") is not None:
                    return leitura["valor"]
                if (
                    valor == "Automática"
                    and item["papel"] not in ("entry", "text", "edit")
                    and item["texto"]
                ):
                    return item["texto"]
            if acao == "attribute" or valor in ("Nome", "Valor"):
                raise ValueError("Propriedade inacessível. Confira o elemento.")
        self.verificar()
        return (
            yield from executar_async(
                self.pool, texto_imagem, captura(ret.intersected(area).getRect())
            )
        )

    def aguardar_ref(
        self,
        p,
        cond,
        limite,
        esperado="",
        estavel=False,
        parar=True,
        intervalo=0.2,
        visivel=True,
    ):
        fim = monotonic() + limite / 1000
        ultimo = None
        while monotonic() < fim:
            try:
                ler = cond in ("Valor igual", "Mudar valor")
                atual = yield from self.consultar_alvo(
                    p,
                    "ler" if ler else "presente" if visivel else "existe",
                    "Automática",
                )
                ok = (
                    atual == esperado
                    if cond == "Valor igual"
                    else atual != esperado
                    if cond == "Mudar valor"
                    else cond == "Aparecer"
                    and atual is not None
                    and (not estavel or ultimo == atual)
                )
                ultimo = atual
            except (SemEstrutura, Encoberto):
                raise
            except Ausente:
                ok = cond == "Desaparecer"
                ultimo = None
            if ok and monotonic() <= fim:
                return True
            yield min(intervalo, max(0, fim - monotonic()))
        if parar:
            raise TimeoutError("Condição não confirmada • " + cond)
        return False

    def preencher(self, p, c):
        v = substituir_vars(p["texto"], c)
        alvo = self.alvo(p["ref"], c) if p.get("ref") else None
        web = alvo and alvo["origem"] in ("CSS", "XPath")
        modo = p.get("entrada", "Colar")
        protegidas = [
            m
            for m in VAR.finditer(p["texto"])
            if isinstance(c.get(m[1].strip()), Senha)
        ]
        if protegidas:
            if (
                not web
                or not VAR.fullmatch(p["texto"])
                or p.get("conferir")
                or p.get("tentativas")
            ):
                raise ValueError(
                    "Use a senha sozinha em um campo web de senha, sem releitura ou repetição."
                )
            try:
                yield from self.consultar_alvo(
                    alvo, "senha", c[protegidas[0][1].strip()].preencher()
                )
            except Exception:
                raise Interrupcao(
                    "Não foi possível preencher o campo de senha."
                ) from None
            if p.get("final", "Nenhuma") != "Nenhuma":
                yield from self.consultar_alvo(alvo, "final", p["final"])
            return
        if modo == "Definir valor web" and not web:
            raise ValueError("Escolha um elemento web.")
        for i in range(1 + p.get("tentativas", 0)):
            if web:
                yield from self.consultar_alvo(alvo, "fill", v, p)
            else:
                if modo == "Digitar" and any(
                    not (ch.isascii() and (ch.isalnum() or ch == " ")) for ch in v
                ):
                    raise ValueError("Para acentos ou símbolos, use Colar.")
                if alvo and p.get("clicar", True):
                    yield from self.consultar_alvo(alvo, "smart", 0)
                    yield 0.14
                self.verificar()
                if p["substituir"]:
                    self.entrada.tecla("Ctrl+A")
                    yield 0.11
                self.verificar()
                if not v and p["substituir"]:
                    self.entrada.tecla("Backspace")
                elif modo == "Digitar":
                    for ch in v:
                        self.verificar()
                        self.entrada.digitar(ch)
                        yield 0.03
                elif v:
                    clip = QApplication.clipboard()
                    if self.anterior is None:
                        self.anterior = clip.text()
                    self.colado = v
                    clip.setText(v)
                    yield 0.09
                    self.verificar()
                    if clip.text() != v:
                        raise Interrupcao("O conteúdo da área de transferência mudou.")
                    self.entrada.tecla("Ctrl+V")
            if not p.get("conferir"):
                break
            yield 0.15
            try:
                yield from self.aguardar_ref(
                    alvo, "Valor igual", p.get("limite", 5000), v
                )
                break
            except TimeoutError:
                if i == p.get("tentativas", 0):
                    raise
                self.historico.append("Valor divergente • novo preenchimento")
        tecla = p.get("final", "Nenhuma")
        if tecla != "Nenhuma":
            if web:
                yield from self.consultar_alvo(alvo, "final", tecla)
            else:
                self.verificar()
                self.entrada.tecla(tecla)

    def extensao(self, p, row, locais, prefixo, c):
        from unisul.dados.tabelas import PLANILHAS, TABELAS, transformar, planilha
        t = p["tipo"]

        def expandir(k):
            return substituir_vars(p[k], c)

        def rodar(k):
            return self.bloco(p[k], row, locais, prefixo)

        if t == "element":
            return
        if p.get("nome") in locais:
            raise ValueError("Nome em uso no laço.")
        resultado = None
        if t in ("declare", "expression"):
            resultado = avaliar(p["formula"], c, p["formato"], self.pasta)
            if t == "declare":
                self.tipos[p["nome"]] = p["formato"]
            elif p["nome"] in self.tipos:
                resultado = converter(resultado, self.tipos[p["nome"]])
        elif t in ("while", "do_until"):

            def fim():
                return avaliar(
                    p["formula"], {**row, **self.variaveis, **locais}, "Booleano", self.pasta
                ) == (t == "do_until")

            for i in range(p["maximo"]):
                if t == "while" and fim():
                    return
                yield 0
                try:
                    yield from rodar("passos")
                except ControleLaco as salto:
                    if salto.args[0] == "break":
                        return
                if t == "do_until" and fim():
                    return
            if t == "do_until" or not fim():
                raise RuntimeError("Limite de iterações atingido.")
        elif t == "switch":
            v = expandir("texto")
            yield from rodar(
                "primeiro"
                if v == expandir("caso1")
                else "segundo"
                if v == expandir("caso2")
                else "padrao"
            )
        elif t == "invoke":
            raise ValueError("Carregue o projeto antes de chamar a rotina.")
        elif t == "subflow" and p.get("externo"):
            from unisul.motor.projetos import vinculos
            from copy import deepcopy
            entradas, saidas = vinculos(p["entradas"]), vinculos(p["saidas"])
            if set(saidas.values()) & locais.keys():
                raise ValueError("Saída em uso no laço.")
            originais, tipos = self.variaveis, self.tipos
            try:
                self.variaveis = {k: deepcopy(c[v]) for k, v in entradas.items()}
                self.tipos = {}
                yield from self.bloco(p["passos"], {}, {}, prefixo)
                valores = {v: converter(self.variaveis[k], tipos.get(v, "Automático"))
                           for k, v in saidas.items()}
            except KeyError as exc:
                raise ValueError("Variável não definida na chamada • " + str(exc)) from exc
            finally:
                self.variaveis, self.tipos = originais, tipos
            originais.update(valores)
        elif t == "subflow":
            tipos = self.tipos.copy()
            anteriores = self.variaveis.copy()
            try:
                yield from rodar("passos")
            finally:
                if p["isolado"]:
                    self.variaveis = anteriores
                    self.tipos = tipos
        elif t == "browser":
            if self.web:
                raise ValueError("Use um navegador por vez.")
            self.web = Navegador()
            self.web.sem_tela = getattr(self, "sem_tela", False)
            try:
                yield from executar_async(
                    self.pool, self.web.abrir, p["motor"], expandir("url"), p["limite"]
                )
                yield from rodar("passos")
            finally:
                fechar = self.pool.submit(self.web.fechar)
                self.web = None
            while not fechar.done():
                yield 0.05
            fechar.result()
        elif t == "scope":
            titulo = expandir("texto").strip()
            if not titulo or self.em_janela:
                raise ValueError(
                    "Informe uma janela única sem aninhar blocos de janela."
                )
            if self.janelas is None:
                self.janelas = controle(self.entrada)
            anterior = self.foco
            if (
                localizar_janela(self.janelas.listar(), titulo, False) is None
                and p["caminho"]
            ):
                abrir_programa(p["caminho"])
            yield from self.janela(
                dict(
                    acao="Maximizar" if p["maximizar"] else "Ativar",
                    segundos=p["limite"] / 1000,
                    exato=False,
                ),
                titulo,
            )
            self.em_janela = True
            try:
                yield from rodar("passos")
                self.verificar_foco()
                if p["fechar"]:
                    self.janelas.enviar(self.foco, "Fechar")
            finally:
                self.em_janela = False
                self.foco = anterior
        elif t.startswith("web_"):
            if not self.web:
                raise ValueError("Abra o navegador antes desta ação.")
            alvo = self.alvo(p["ref"], c) if p.get("ref") else None
            args = {k: expandir(k) for k in ("texto", "caminho", "coluna") if k in p}
            resultado = yield from executar_async(
                self.pool, self.web.acao_web, {**p, **args}, alvo, self.pasta
            )
        elif t in TABELAS:
            args = {k: expandir(k) for k in ("criterio", "linha_json", "coluna") if k in p}
            resultado = yield from executar_async(
                self.pool, transformar, t, c.get(p["tabela"]), {**p, **args}, c.get(p.get("segunda"))
            )
        elif t in PLANILHAS:
            args = {k: expandir(k) for k in ("caminho", "aba", "intervalo", "inicio", "modelo_xlsx") if k in p}
            resultado = yield from executar_async(
                self.pool, planilha, self.pasta, {**p, **args}, c.get(p.get("tabela"))
            )
        elif t in ARQUIVOS:
            args = {
                k: expandir(k)
                for k in p
                if k in ("caminho", "destino", "sufixo", "tag")
            }
            resultado = yield from executar_async(
                self.pool, operar, self.pasta, {**p, **args}
            )
        elif t == "http":
            resultado = yield from executar_async(
                self.pool, consultar, expandir("url"), p["json"]
            )
        elif t in ("message", "input"):
            if p.get("estado") in locais:
                raise ValueError("Nome de estado em uso no laço.")
            resultado, estado = yield from dialogo(p, c)
            if p.get("estado"):
                self.variaveis[p["estado"]] = estado
            if p.get("nome"):
                self.variaveis[p["nome"]] = resultado
            if estado in ("Cancelar", "Tempo esgotado"):
                self.historico.append(self.pos + " • " + estado, "Warn")
            yield 0.2
            return
        else:
            a = self.alvo(p["ref"], c)
            if t == "check_value":
                yield from self.aguardar_ref(
                    a, "Valor igual", p["limite"], expandir("texto")
                )
            elif t == "get_text":
                valor = yield from self.consultar_alvo(a, "ler", p["leitura"])
                resultado = converter(
                    valor.strip() if p["aparar"] else valor, p["formato"]
                )
            elif t == "drag":
                b = self.alvo(p["destino_ref"], c)
                if (a["origem"] in ("CSS", "XPath")) != (
                    b["origem"] in ("CSS", "XPath")
                ):
                    raise ValueError("Escolha alvos do mesmo ambiente.")
                if a["origem"] in ("CSS", "XPath"):
                    yield from self.consultar_alvo(a, "drag", "", b)
                else:
                    ini = yield from self.consultar_alvo(a, "ponto")
                    fim = yield from self.consultar_alvo(b, "ponto")
                    self.entrada.mover(ini.x(), ini.y())
                    self.entrada.segurar(True)
                    try:
                        for i in range(1, 16):
                            pos = ini + (fim - ini) * (i / 15)
                            self.verificar((pos.x(), pos.y()))
                            self.entrada.mover(pos.x(), pos.y())
                            yield 0.03
                    finally:
                        self.entrada.segurar(False)
            else:
                resultado = yield from self.consultar_alvo(
                    a,
                    t,
                    expandir("atributo")
                    if t == "attribute"
                    else expandir("texto")
                    if t == "choose"
                    else "",
                )
        if "nome" in p:
            if t not in ("declare", "expression") and p["nome"] in self.tipos:
                resultado = converter(resultado, self.tipos[p["nome"]])
            self.variaveis[p["nome"]] = resultado
