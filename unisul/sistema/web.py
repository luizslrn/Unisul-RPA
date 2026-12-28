"""Uma sessão isolada por bloco. Todos os comandos rodam na mesma thread."""

from urllib.parse import urlsplit
from unisul.sistema.estrutura_web import localizar_em, GRADE, opcao_customizada
from unisul.sistema.tela import Ausente


class SemCorrespondencia(Ausente):
    """Nenhum seletor encontrou um nó no DOM."""


class Navegador:
    def abrir(self, motor, url, limite):
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            raise ValueError(
                "Playwright indisponível. Reabra o Studio pelo iniciador para concluir a instalação."
            )
        u = urlsplit(url)
        if (
            not u.hostname
            or u.username is not None
            or (
                u.scheme != "https"
                and not (
                    u.scheme == "http" and u.hostname in ("127.0.0.1", "localhost")
                )
            )
        ):
            raise ValueError("Use HTTPS ou um servidor de teste local.")
        self.api = sync_playwright().start()
        engine = getattr(self.api, motor.lower())
        oculto = getattr(self, "sem_tela", False)
        opcoes = (
            {"channel": "chromium"} if oculto and motor.lower() == "chromium" else {}
        )
        self.browser = engine.launch(headless=oculto, timeout=limite, **opcoes)
        self.contexto = self.browser.new_context(accept_downloads=True)
        self.contexto.set_default_timeout(limite)
        self.inicial = self.page = self.contexto.new_page()
        self.page.goto(url, wait_until="domcontentloaded")

    def acao_web(self, p, alvo=None, pasta=None):
        from time import monotonic
        from pathlib import Path
        from tempfile import TemporaryDirectory
        import os
        from unisul.dados.operacoes import resolver

        tipo = p["tipo"]
        if tipo == "web_cell":
            tabela = self.executar(alvo, "table")
            if not 1 <= p["posicao"] <= len(tabela) or p["coluna"] not in tabela[0]:
                raise ValueError("Confira a posição e o cabeçalho da tabela web.")
            return tabela[p["posicao"]-1][p["coluna"]]
        if tipo == "web_scroll":
            item = self.localizar(alvo)
            sentido = p["deslocamento"]
            delta = p["pixels"] * (-1 if sentido == "Para cima" else 1)
            mudou = item.evaluate("""(e, [modo, delta]) => {
                if (e.scrollHeight <= e.clientHeight) return false;
                e.scrollTo({top:modo==="Até o início"?0:modo==="Até o fim"?e.scrollHeight:e.scrollTop+delta,
                            behavior:"instant"});
                return true;
            }""", [sentido, delta])
            if not mudou:
                raise ValueError("O componente não tem rolagem vertical.")
            return
        if tipo == "web_back":
            if self.inicial.is_closed():
                raise ValueError("A aba inicial foi fechada.")
            anterior = self.page
            self.inicial.bring_to_front()
            self.page = self.inicial
            if p["fechar"] and anterior != self.inicial and not anterior.is_closed():
                anterior.close()
            return
        fim = monotonic() + p["limite"] / 1000
        anterior = None

        def restante():
            return max(1, int(1000 * (fim - monotonic())))

        while True:
            if tipo == "web_tab":
                texto = p["texto"].strip().casefold()
                if not texto:
                    raise ValueError("Informe um trecho do título ou URL.")
                candidatas = []
                for aba in self.contexto.pages:
                    if aba.is_closed():
                        continue
                    campo = aba.url if p["buscar_aba"] == "URL" else aba.title()
                    if texto in campo.casefold():
                        candidatas.append(aba)
                if len(candidatas) > 1:
                    raise ValueError("Mais de uma aba corresponde à busca.")
                if candidatas:
                    candidatas[0].bring_to_front()
                    self.page = candidatas[0]
                    return
            else:
                try:
                    item = self.localizar(alvo, False)
                except SemCorrespondencia:
                    item = None
                if tipo == "web_ready":
                    estado = p["estado_web"]
                    visivel = item is not None and item.is_visible()
                    if estado == "Oculto ou ausente" and not visivel:
                        return
                    if estado == "Habilitado" and visivel and item.is_enabled(timeout=restante()):
                        return
                    atual = item.bounding_box(timeout=restante()) if visivel else None
                    if estado == "Visível e estável" and atual and atual == anterior:
                        return
                    anterior = atual
                elif item is not None:
                    arq = resolver(pasta, p["caminho"])
                    if tipo == "web_upload":
                        if not arq.is_file() or not item.evaluate(
                            "e => e.matches('input[type=file]')", timeout=restante()
                        ):
                            raise ValueError("Selecione um arquivo e um campo de upload.")
                        item.set_input_files(str(arq), timeout=restante())
                        return
                    if tipo != "web_download" or arq.exists() or not arq.parent.is_dir():
                        raise ValueError("Indique um destino novo em uma pasta existente.")
                    with self.page.expect_download(timeout=restante()) as evento:
                        item.click(timeout=restante())
                    with TemporaryDirectory(dir=arq.parent) as temp:
                        parcial = Path(temp) / "download"
                        evento.value.save_as(str(parcial))
                        os.link(parcial, arq)
                    return
            if monotonic() >= fim:
                raise TimeoutError("Tempo esgotado ao aguardar a aba ou o elemento web.")
            if self.page.is_closed():
                from time import sleep
                sleep(min(0.1, restante() / 1000))
            else:
                self.page.wait_for_timeout(min(100, restante()))

    def fechar(self):
        try:
            if hasattr(self, "browser"):
                self.browser.close()
        finally:
            if hasattr(self, "api"):
                self.api.stop()

    def localizar(self, p, visivel=True):
        reserva = None
        for indice, item in enumerate((p, *p.get("alternativas", []))):
            alvo = localizar_em(self.page, item, p)
            n = alvo.count()
            if n > 1:
                raise ValueError("Seletor web ambíguo. Revise o elemento no inspetor.")
            if n == 1:
                if visivel and not alvo.is_visible():
                    raise Ausente("Elemento web oculto.")
                if indice == 0:
                    return alvo
                if reserva is not None and not alvo.evaluate(
                    "(el, outro) => el === outro", reserva.element_handle(timeout=1500), timeout=1500
                ):
                    raise ValueError("Seletores de reserva indicam controles diferentes.")
                reserva = alvo
        if reserva is not None:
            return reserva
        raise SemCorrespondencia("Elemento web ausente.")

    def clique_visual(self, p, modo):
        from PySide6.QtGui import QImage
        from unisul.sistema.inteligente import imagens

        def buscar():
            tela = QImage.fromData(self.page.screenshot(scale="css"))
            achados = imagens(tela, p["imagem"])
            if len(achados) != 1:
                raise ValueError("Recorte web ausente ou repetido na área visível.")
            centro = achados[0].center()
            return [centro.x(), centro.y()]

        ponto = buscar()
        alvo = self.page.evaluate_handle(
            """([x,y])=>document.elementFromPoint(x,y)?.closest(
            'button,a[href],[role="button"],input[type="button"],input[type="submit"]')""",
            ponto,
        ).as_element()
        if (
            not alvo
            or buscar() != ponto
            or not alvo.evaluate(
                "(e,[x,y])=>e.contains(document.elementFromPoint(x,y))", ponto
            )
        ):
            raise ValueError("O recorte não identifica um botão ou link estável.")
        alvo.click(
            button="right" if modo == 2 else "left", click_count=2 if modo == 1 else 1
        )

    def executar(self, p, acao, valor="", extra=None):
        if acao == "existe":
            return self.localizar(p, False).bounding_box() or (0, 0, 0, 0)
        try:
            a = self.localizar(p)
        except SemCorrespondencia:
            if acao == "smart" and "alternativas" in p and p.get("imagem") and not any(p.get(k) for k in ("quadros", "recipiente", "rotulos")):
                return self.clique_visual(p, valor)
            raise
        if acao == "presente":
            return a.bounding_box()
        if acao == "senha":
            from unisul.sistema.estrutura_web import contexto
            protegido = a.and_(contexto(self.page, p).locator('input[type="password"]'))
            if protegido.count() != 1:
                raise ValueError("Campo de senha esperado.")
            protegido.fill(valor)
            return
        if acao == "smart":
            a.click(
                button="right" if valor == 2 else "left",
                click_count=2 if valor == 1 else 1,
            )
        elif acao == "hover":
            a.hover()
        elif acao == "drag":
            a.drag_to(self.localizar(extra))
        elif acao == "choose":
            if a.evaluate("e => e.matches('select')"):
                a.select_option(label=valor)
                if not a.evaluate("(e,t)=>[...e.selectedOptions].some(o=>o.label===t)", valor):
                    raise ValueError("Opção não confirmada no campo.")
            else:
                opcao_customizada(self.page, a, valor, p)
        elif acao == "attribute":
            if valor.lower() in ("value", "valor"):
                return self.executar(p, "ler", "Valor")
            return a.get_attribute(valor)
        elif acao == "ler":
            if a.evaluate("e => e.type === 'password'"):
                raise ValueError("Campo protegido.")
            if valor == "Nome":
                return a.get_attribute("aria-label") or a.inner_text()
            if valor == "Valor" or a.evaluate(
                "e => e.matches('input,textarea,select')"
            ):
                return a.input_value()
            return a.inner_text()
        elif acao == "fill":
            if extra.get("clicar", True):
                a.click()
            if extra.get("entrada") == "Digitar" or not extra["substituir"]:
                if extra["substituir"]:
                    a.fill("")
                else:
                    a.press("End")
                a.press_sequentially(valor, delay=20)
            else:
                a.fill(valor)
        elif acao == "final":
            a.press(valor)
        elif acao == "table":
            linhas = a.evaluate(GRADE)
            if (
                not linhas
                or not all(linhas[0])
                or len(set(linhas[0])) != len(linhas[0])
            ):
                raise ValueError("Cabeçalhos ausentes ou repetidos.")
            return [dict(zip(linhas[0], r, strict=True)) for r in linhas[1:]]
        else:
            raise ValueError("Operação web não disponível.")
