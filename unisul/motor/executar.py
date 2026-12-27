"""Agendador cooperativo. Mantém a interface livre para servir a área de transferência."""

from concurrent.futures import ThreadPoolExecutor
from time import monotonic

from PySide6.QtCore import QObject, QTimer, Signal
from unisul.motor.interacao import Senha, publicos
from unisul.dados.registros import Historico
from unisul.motor.catalogo import ACOES as EXTRAS
from unisul.motor.extensoes import Extensoes
from unisul.dados.operacoes import ARQUIVOS
from PySide6.QtWidgets import QApplication

from unisul.sistema.drivers import driver_atual
from unisul.dados.xml_nfe import verificar_lote, verificar_atual
from unisul.dados.celulas import conferir_colunas
from openpyxl.utils import get_column_letter
from unisul.motor.tratamento import Tratamento, Interrupcao
from unisul.motor.espera import WaitEngine
from unisul.sistema.rolagem import ACOES, Rolagem
from unisul.sistema.aplicativo import abrir_programa
from unisul.sistema.inteligente import (
    localizar as localizar_inteligente,
    resolver_variaveis,
)
from unisul.sistema.controle import controle, localizar_janela
from unisul.motor.fluxo import NOMES, expandir, validar
from unisul.motor.logica import (
    CELULAS,
    ControleLaco,
    NOVOS,
    ROTULOS,
    comparar,
    filtrar_linhas,
    iterar,
    por_linha,
    sem_grupos,
    substituir_vars,
)
from unisul.sistema.tela import Ausente, Entrada, captura, confirmar_nota, detectar

OCR = ThreadPoolExecutor(max_workers=1)


def localizar_ocr(p, img, area, info):
    ret, conf = detectar(img, p["texto"])
    return ret.translated(area.topLeft()), f"OCR {conf}%"


class Execucao(QObject, Rolagem, Tratamento, Extensoes):
    fim = Signal(bool, str)
    progresso = Signal(str)
    pausa = Signal(int, str, object)

    def __init__(
        self,
        passos,
        dados,
        protecao=None,
        lote=None,
        tabela=None,
        pasta=None,
        *,
        sem_tela=False,
    ):
        super().__init__()
        passos = validar(passos)
        planos = list(iterar(passos))
        self.pasta = pasta
        self.em_janela = False
        self.web = None
        self.elementos = {p["nome"]: p for p in planos if p["tipo"] == "element"}
        self.situacoes = {}
        if protecao and any(
            p["tipo"]
            in ("app", "window", "scope", "browser", "http", "drag", *ARQUIVOS)
            for p in planos
        ):
            raise ValueError(
                "O formulário de teste não permite controlar outros programas."
            )
        if protecao and any(
            p["tipo"] == "scroll" or p.get("busca", {}).get("acao") == ACOES[2]
            for p in planos
        ):
            raise ValueError(
                "Para rolar, desmarque Usar formulário de teste e abra a janela de destino."
            )
        self.lote = lote
        self.xmls = {}
        nfe = next((p for p in planos if p["tipo"] == "nfe"), None)
        if nfe:
            if protecao or not lote:
                raise ValueError(
                    "Para cada NF-e exige uma planilha XLSX fora do formulário de teste."
                )
            dados = lote.dados
            lote.conferir()
            if "xml" in nfe:
                self.xmls = verificar_lote(lote, nfe["xml"])
        self.tabela = tabela
        if tabela is not None:
            if protecao and not tabela.simular:
                raise ValueError(
                    "No formulário de teste, as gravações devem ser simuladas."
                )
            tabela.preparar(passos)
            dados = tabela.dados
        elif any(p["tipo"] in CELULAS for p in planos):
            raise ValueError("Importe a planilha para acessar células.")
        conferir_colunas(passos, dados)
        self.tem_laco_planilha = any(
            p["tipo"] == "each" and p["fonte"] == "planilha" for p in planos
        )
        self.explicito = por_linha(passos)
        if self.explicito and not any(dados):
            raise ValueError("Importe uma planilha para usar Para cada registro.")
        if not any(p["tipo"] in NOVOS and p["tipo"] != "group" for p in planos):
            for row in dados:
                for p in sem_grupos(passos):
                    if p["tipo"] == "smart":
                        resolver_variaveis(p, row)
                    else:
                        expandir(p, row)
        self.numeros = {id(p): i for i, p in enumerate(planos, 1)}
        self.registros = 0
        self.tipos = {}
        self.variaveis = {}
        self.abertos = set()
        self.janelas = None
        self.foco = None
        self.passos, self.dados, self.protecao = passos, dados, protecao
        self.sem_tela = sem_tela
        self.entrada = None if sem_tela else Entrada()
        self.interrompida = False
        self.pool = ThreadPoolExecutor(max_workers=1)
        self.timer = QTimer(self)
        self.timer.setInterval(30)
        self.timer.timeout.connect(self.avancar)
        self.fluxo = self.rodar()
        self.anterior = None
        self.colado = None
        self.pos = "Preparação"
        self.quando = 0
        self.historico = Historico()
        self.iniciar_tratamento()
        self.paradas = set()
        self.guarda_studio = None
        self.motivo_parada = "Depuração interrompida."
        self.passo_a_passo = self.pausado = self.cancelado = False
        self.guarda_retomada = None

    def depurar(self, paradas, primeiro=False):
        self.paradas = set(paradas)
        self.passo_a_passo = primeiro or not self.paradas

    def retomar(self, proximo=False, guarda=None):
        if not self.pausado or self.cancelado:
            return
        self.passo_a_passo = proximo
        self.guarda_retomada = guarda
        self.quando = monotonic() + 0.35
        self.pausado = False

    def antes_do_passo(self, p, row, locais, prefixo):
        n = self.numeros[id(p)]
        if not self.passo_a_passo and n not in self.paradas:
            return
        self.pausado = True
        self.pausa.emit(
            n, prefixo, (publicos(row), publicos(self.variaveis), publicos(locais))
        )
        while self.pausado:
            yield 0
        guarda, self.guarda_retomada = self.guarda_retomada, None
        if guarda:
            try:
                guarda()
            except Exception as exc:
                raise Interrupcao(str(exc)) from exc

    def iniciar(self, espera=3):
        self.quando = monotonic() + espera
        self.timer.start()

    def solicitar_parada(self):
        self.motivo_parada = "Execução interrompida pelo usuário."
        self.cancelado = True

    def avancar(self):
        try:
            if self.cancelado:
                self.finalizar(False, self.motivo_parada)
            elif self.entrada is not None and self.entrada.parar():
                self.interrompida = True
                self.finalizar(False, "Interrompido com Esc.")
            elif not self.pausado and monotonic() >= self.quando:
                intervalo = next(self.fluxo)
                self.quando = monotonic() + intervalo
        except StopIteration:
            if self.lote:
                self.finalizar(
                    True,
                    f"Concluído • {self.registros} nota(s) marcada(s), {len(self.dados) - self.registros} linha(s) ignorada(s).",
                )
                return
            self.finalizar(
                True,
                f"Concluído • {self.registros} registro(s) processado(s)."
                if self.tem_laco_planilha or (not self.explicito and any(self.dados))
                else "Fluxo concluído.",
            )
        except Exception as erro:
            self.finalizar(False, f"{self.pos} • {erro}")

    def finalizar(self, sucesso, msg):
        self.timer.stop()
        if self.tabela and self.tabela.gravacoes:
            n = self.tabela.gravacoes
            acao = "simulada" if self.tabela.simular else "salva"
            msg += (
                f" • 1 alteração {acao}." if n == 1 else f" • {n} alterações {acao}s."
            )

        if sucesso and self.tratados:
            msg += f" • {self.tratados} erro(s) tratado(s). Consulte o Histórico."
        self.pausado = False
        self.guarda_retomada = None
        if self.lote and self.lote.atual is not None:
            msg += f"\nConfira o ID {self.lote.atual['ID']} no ERP e abra Para cada NF-e → Revisar interrupção. Veja {self.lote.aviso.name}."
        self.fluxo.close()
        self.pool.shutdown(wait=False)
        if self.entrada is not None:
            self.entrada.fechar()
            clip = QApplication.clipboard()
            if self.colado is not None and clip.text() == self.colado:
                clip.setText(self.anterior)
        for v in self.variaveis.values():
            if isinstance(v, Senha):
                v.apagar()
        self.variaveis = publicos(self.variaveis)
        self.historico.registrar(
            msg,
            "Info" if sucesso else "Error",
            "" if sucesso else self.passo_atual or "",
        )
        from unisul.dados.registros import proteger
        self.fim.emit(sucesso, proteger(msg))

    def verificar(self, ponto=None):
        self.verificar_foco()
        guarda = self.protecao or self.guarda_studio
        if guarda:
            try:
                guarda(ponto)
            except Exception as exc:
                raise Interrupcao(str(exc)) from exc

    def esperar_texto(self, alvo, segundos=20, area=None, parar=True, leitor=detectar):
        # segundos=None faz uma única captura para Verificar elemento.
        limite = monotonic() + segundos if segundos is not None else None
        while limite is None or monotonic() < limite:
            self.verificar_foco()
            futuro = OCR.submit(leitor, captura(area) if area else captura(), alvo)
            while not futuro.done() and (limite is None or monotonic() < limite):
                yield 0.05
            if limite is not None and monotonic() >= limite:
                futuro.cancel()
                break
            try:
                _, conf = futuro.result()
            except Ausente:
                if limite is None:
                    break
                restante = limite - monotonic()
                if restante <= 0:
                    break
                yield min(0.4, restante)
            else:
                self.pos += f" • Texto encontrado (OCR {conf}%)"
                return "sim"
        if parar:
            raise TimeoutError(f"O texto “{alvo}” não apareceu em {segundos:g} s.")
        self.pos += " • Ausente" if limite is None else " • Tempo esgotado"
        return "não"

    def verificar_foco(self):
        if self.foco is not None and not self.janelas.ativa(self.foco):
            raise Interrupcao(
                "A janela ativada perdeu o foco. O fluxo foi interrompido."
            )

    def janela(self, p, titulo):
        if self.janelas is None:
            self.janelas = controle(self.entrada)
        acao = p["acao"]
        limite = monotonic() + p["segundos"]
        while True:
            h = localizar_janela(self.janelas.listar(), titulo, p["exato"])
            if h is not None:
                break
            if monotonic() >= limite:
                raise TimeoutError(f"Janela não encontrada • {titulo}")
            yield 0.15
        self.pos += " • " + acao
        if acao == "Aguardar":
            return
        self.foco = None
        self.janelas.enviar(h, acao)
        if acao == "Fechar":
            self.pos += " • Fechamento solicitado"
            return
        while not self.janelas.pronto(h, acao):
            if monotonic() >= limite:
                raise TimeoutError(f"A janela não confirmou a ação {acao}.")
            yield 0.1
        if acao != "Minimizar":
            self.foco = h

    def notas(self, p):
        lote = self.lote
        corpo = list(sem_grupos(p["corpo"]))
        for i, row in enumerate(list(lote.pendentes), 1):
            chave = row["ID"]
            self.pos = f"ID {chave} • Preparação"
            alvo = substituir_vars(p["texto"], row).strip()
            if not alvo:
                raise ValueError("Mensagem de confirmação vazia.")
            doc = self.xmls.get(chave)
            if doc:
                verificar_atual(doc)
            lote.iniciar(row)
            if i == 1:
                self.historico.append(f"Cópia anterior • {lote.backup.name}")
            locais = {"indice": str(i)}
            if doc:
                locais["CaminhoXMLValidado"] = str(doc.caminho)
                self.historico.append(f"ID {chave} • XML conferido")
            prefixo = f"ID {chave} • "
            yield from self.bloco(corpo[:-1], row, locais, prefixo)
            # A pausa precisa preceder as duas verificações finais do lote.
            yield from self.antes_do_passo(corpo[-1], row, locais, prefixo)
            self.pos = prefixo + "Verificando a área de confirmação"
            if (
                yield from self.esperar_texto(
                    alvo, None, p["area"], False, confirmar_nota
                )
            ) == "sim":
                raise ValueError(
                    "A mensagem de sucesso já estava visível antes da confirmação."
                )
            lote.conferir()
            if doc:
                verificar_atual(doc)
            yield from self.bloco(corpo[-1:], row, locais, prefixo, ja_pausou=True)
            self.pos = prefixo + "Aguardando confirmação"
            resultado = yield from self.esperar_texto(
                alvo, p["segundos"], p["area"], True, confirmar_nota
            )
            if resultado != "sim":
                raise ValueError("Confirmação ausente.")
            self.pos = prefixo + "Gravando Registro"
            lote.concluir(row, p["marca"])
            self.registros += 1
            self.historico.append(prefixo + "Registro = " + p["marca"])
            yield 0

    def rodar(self):
        if self.lote:
            self.lote.conferir()
            if not self.lote.pendentes:
                return
        for i, row in enumerate(self.dados[:1] if self.explicito else self.dados, 1):
            self.variaveis = {}
            self.tipos = {}
            prefixo = "" if self.explicito else f"Registro {i} • "
            yield from self.bloco(
                self.passos, {} if self.explicito else row, {}, prefixo
            )
            if not self.explicito:
                self.registros += 1

    def posicao_ocr(self, area, valor):
        self.verificar_foco()
        future = OCR.submit(detectar, captura(area), valor)
        while not future.done():
            yield 0.03
        return future.result()

    def bloco(self, passos, row, locais, prefixo, *, ja_pausou=False):
        # Os blocos lógicos preservam os valores externos, inclusive em erro ou break.
        nomes = {p["nome"] for p in sem_grupos(passos)
                 if p["tipo"] == "declare" and p["escopo"] == "Bloco"}
        fora = {k: self.variaveis[k] for k in nomes if k in self.variaveis}
        tipos = {k: self.tipos[k] for k in nomes if k in self.tipos}
        try:
            yield from self.sequencia(passos, row, locais, prefixo, ja_pausou)
        finally:
            for nome in nomes:
                self.variaveis.pop(nome, None)
                self.tipos.pop(nome, None)
            self.variaveis.update(fora)
            self.tipos.update(tipos)

    def sequencia(self, passos, row, locais, prefixo, ja_pausou):
        for p in sem_grupos(passos):
            n = self.numeros[id(p)]
            try:
                yield from self.executar_passo(p, row, locais, prefixo, ja_pausou)
            except ControleLaco:
                self.situacoes[n] = True
                raise
            except Exception:
                self.situacoes[n] = False
                raise
            self.situacoes[n] = True

    def executar_passo(self, p, row, locais, prefixo, ja_pausou):
        j = self.numeros[id(p)]
        t = p["tipo"]
        self.passo_atual, self.tentativa = j, 1
        self.pos = f"{prefixo}Passo {j} • {NOMES[t]}"
        if not ja_pausou:
            yield from self.antes_do_passo(p, row, locais, prefixo)
        from unisul.dados.registros import proteger
        self.progresso.emit(proteger(self.pos))
        contexto = {**row, **self.variaveis, **locais}
        if self.em_janela:
            self.verificar_foco()
            if t in ("window", "app", "scope", "browser"):
                raise Interrupcao("Não troque a janela dentro de Usar janela.")
        if t == "log":
            texto = (
                "[Mensagem privada]"
                if p["privado"]
                else substituir_vars(p["texto"], contexto)
            )
            self.historico.mensagem(texto, p["nivel"], j, prefixo)
            yield 0
            return
        if t in EXTRAS:
            pos = self.pos
            yield from self.extensao(p, row, locais, prefixo, contexto)
            self.historico.append(pos)
            yield 0
            return
        if t in ("continue", "break"):
            self.historico.append(self.pos)
            yield 0
            raise ControleLaco(t)
        if t in CELULAS:
            n, i = self.tabela.endereco(p, row, contexto)
            ref = f"{get_column_letter(i + 1)}{n}"
            if t == "read_cell":
                if p["nome"] in locais:
                    raise ValueError("O nome já está em uso pelo laço atual.")
                self.variaveis[p["nome"]] = self.tabela.ler(n, i)
                resumo = f"{ref} → {p['nome']}"
            else:
                valor = "" if p["limpar"] else substituir_vars(p["texto"], contexto)
                if not valor and not p["limpar"]:
                    raise ValueError(
                        "Resultado vazio. Para apagar, marque Limpar conteúdo."
                    )
                anterior = self.tabela.backup
                try:
                    mudou = self.tabela.escrever(n, i, valor)
                finally:
                    if not anterior and self.tabela.backup:
                        self.historico.append(f"Cópia anterior • {self.tabela.backup}")
                status = (
                    ("simulado" if self.tabela.simular else "salvo")
                    if mudou
                    else "sem alteração"
                )
                resumo = f"{ref} • {status}"
            self.historico.append(f"{self.pos} • {resumo}")
            yield 0
            return
        if t == "try":
            yield from self.tratar(p, row, locais, prefixo)
            return
        if t == "wait_element" and "ref" in p["target"]:
            op = p["options"]
            alvo = self.alvo(p["target"]["ref"], contexto)
            if not op["require_visible"] and alvo["origem"] == "Desktop":
                if (
                    alvo["perfil"] != "Elemento"
                    or alvo["ancora"]
                    or alvo["area"]
                    or alvo["aproximar"]
                ):
                    raise ValueError(
                        "Para incluir ocultos, use um elemento estrito sem âncora ou área."
                    )
                driver = driver_atual()
                seletor = {
                    "app": alvo["aplicativo"],
                    "name": alvo["texto"],
                    "automation_id": alvo["identificador"],
                    "control_type" if driver.platform == "win" else "role": alvo[
                        "papel"
                    ],
                }
                motor = WaitEngine(driver, executor=OCR, guard=self.verificar)
                ok = yield from self.buscar(motor.poll, {driver.platform: seletor}, op)
            else:
                ok = yield from self.aguardar_ref(
                    alvo,
                    "Aparecer" if op["condition"] == "appear" else "Desaparecer",
                    op["timeout_ms"],
                    estavel=op["require_stable"],
                    parar=op["on_timeout"] == "fail",
                    visivel=op["require_visible"],
                    intervalo=op["poll_interval_ms"] / 1000,
                )
        elif t == "wait_element":
            driver = driver_atual()
            alvo = dict(p["target"])
            if driver.platform in alvo:
                alvo[driver.platform] = {
                    k: substituir_vars(v, contexto)
                    for k, v in alvo[driver.platform].items()
                }
            motor = WaitEngine(driver, executor=OCR, guard=self.verificar)
            ok = yield from self.buscar(motor.poll, alvo, p["options"])
        if t == "wait_element":
            chave = "encontrado" if ok else "nao_encontrado"
            self.historico.append(self.pos + " • " + ROTULOS[chave])
            yield 0
            yield from self.bloco(
                p[chave], row, locais, f"{prefixo}{j} • {ROTULOS[chave]} • "
            )
            return
        if t == "nfe":
            try:
                yield from self.notas(p)
            finally:
                self.lote.liberar()
            return
        if t == "each":
            planilha = p["fonte"] == "planilha"
            itens = (
                self.dados
                if planilha
                else [i.strip() for i in expandir(p, contexto).split("|") if i.strip()]
            )
            if not planilha:
                from unisul.motor.logica import VAR

                m = VAR.fullmatch(p["texto"].strip())
                if m and isinstance(contexto.get(m[1].strip()), list):
                    itens = contexto[m[1].strip()]
            if planilha and "filtro" in p:
                filtro = p["filtro"]
                coluna = filtro["coluna"].strip()
                itens = filtrar_linhas(itens, filtro, contexto)
                self.historico.append(
                    f"{self.pos} • Filtro em {coluna} • {len(itens)} de {len(self.dados)} registros"
                )
            else:
                self.historico.append(f"{self.pos} • {len(itens)} itens")
            for indice, item in enumerate(itens, 1):
                sub = {**locais, "indice": str(indice)}
                if not planilha:
                    sub[p["nome"]] = item
                elif self.tabela:
                    sub["linha_planilha"] = str(self.tabela.numeros[id(item)])
                yield 0
                try:
                    yield from self.bloco(
                        p["corpo"],
                        item if planilha else row,
                        sub,
                        f"{prefixo}{j} • Item {indice} • ",
                    )
                except ControleLaco as salto:
                    if salto.args[0] == "break":
                        break
                    continue
                if planilha:
                    self.registros += 1
            return
        if t == "smart":
            alvo = resolver_variaveis(p, contexto) if not p.get("ref") else None
        else:
            valor = expandir(p, contexto)
        if t == "if":
            direito = (
                ""
                if p["operador"] in ("Está vazio", "Não está vazio")
                else substituir_vars(p["valor"], contexto)
            )
            chave = "entao" if comparar(valor, p["operador"], direito) else "senao"
            self.historico.append(self.pos + " • " + ROTULOS[chave])
            yield 0
            yield from self.bloco(
                p[chave], row, locais, f"{prefixo}{j} • {ROTULOS[chave]} • "
            )
            return
        if t in ("until", "exists", "set"):
            if t != "set":
                valor = yield from self.buscar(
                    self.esperar_texto,
                    valor,
                    p.get("segundos"),
                    p["area"],
                    p.get("parar", False),
                )
            if p["nome"] in locais:
                raise ValueError("O nome já está em uso pelo laço atual.")
            if t == "set" and p["nome"] in self.tipos:
                from unisul.motor.expressoes import converter
                valor = converter(valor, self.tipos[p["nome"]])
            self.variaveis[p["nome"]] = valor
            self.historico.append(
                self.pos + " • " + p["nome"] + (" = " + valor if t != "set" else "")
            )
            yield 0
            return
        cond = p.get("depois", "Nenhuma")
        if cond != "Nenhuma":
            destino = self.alvo(p["verificar_ref"], contexto)
            esperado = substituir_vars(p.get("esperado", ""), contexto)
            if cond == "Mudar valor":
                esperado = yield from self.consultar_alvo(destino, "ler", "Automática")
        if t == "window":
            if p["acao"] == "Aguardar":
                yield from self.buscar(self.janela, p, valor)
            else:
                yield from self.janela(p, valor)
        elif t == "app":
            if id(p) in self.abertos and p["uma_vez"]:
                self.historico.append(
                    self.pos + " • Abertura apenas no primeiro registro"
                )
                return
            self.foco = None
            self.pos += " • " + abrir_programa(valor)
            self.abertos.add(id(p))
            yield p["segundos"]
            if p["pronto"].strip():
                yield from self.esperar_texto(p["pronto"].strip())
        elif t == "scroll":
            yield from self.rolar_mouse(p)
        elif t == "smart" and p.get("ref"):
            yield from self.consultar_alvo(
                self.alvo(p["ref"], contexto), "smart", p["modo"]
            )
        elif t == "smart":
            yield from self.procurar_e_clicar(alvo, OCR, localizar_inteligente)
        elif t == "ocr" and p.get("busca"):
            yield from self.procurar_e_clicar(dict(p, texto=valor), OCR, localizar_ocr)
        elif t in ("click", "ocr"):
            if t == "click":
                x, y = p["ponto"]
            else:
                area = p["area"]
                rect, conf = yield from self.buscar(self.posicao_ocr, area, valor)
                x = rect.center().x() + (area[0] if area else 0) + p["dx"]
                y = rect.center().y() + (area[1] if area else 0) + p["dy"]
                self.pos += f" • OCR {conf}% • ({x}, {y})"
            self.verificar((x, y))
            self.entrada.clicar(x, y, p["modo"])
        elif t == "wait":
            yield p["segundos"]
        elif t == "fill":
            yield from self.preencher(p, contexto)
        else:
            self.verificar()
            self.entrada.tecla("Ctrl+A" if t == "select" else p["tecla"])
        if cond != "Nenhuma":
            yield from self.aguardar_ref(destino, cond, p.get("prazo", 5000), esperado)
            self.pos += " • Resultado conferido"
        self.historico.append(self.pos)
        yield 0.28
