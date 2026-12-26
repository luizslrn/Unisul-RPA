"""Uma sessão isolada por bloco. Todos os comandos rodam na mesma thread."""

from urllib.parse import urlsplit
from unisul.sistema.tela import Ausente


class Navegador:
    def abrir(self, motor, url, limite):
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            raise ValueError("Instale extras.txt e os navegadores do Playwright.")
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
        self.browser = engine.launch(headless=False, timeout=limite)
        self.page = self.browser.new_page(accept_downloads=False)
        self.page.set_default_timeout(limite)
        self.page.goto(url, wait_until="domcontentloaded")

    def fechar(self):
        try:
            if hasattr(self, "browser"):
                self.browser.close()
        finally:
            if hasattr(self, "api"):
                self.api.stop()

    def localizar(self, p):
        alvo = self.page.locator(p["origem"].lower() + "=" + p["seletor"])
        if alvo.count() > 1:
            raise ValueError("Seletor web ambíguo.")
        if not alvo.is_visible():
            raise Ausente("Elemento web ausente.")
        return alvo

    def executar(self, p, acao, valor="", extra=None):
        if acao == "existe":
            alvo = self.page.locator(p["origem"].lower() + "=" + p["seletor"])
            n = alvo.count()
            if not n:
                raise Ausente("Elemento ausente no DOM.")
            if n > 1:
                raise ValueError("Seletor web ambíguo.")
            return alvo.bounding_box() or (0, 0, 0, 0)
        a = self.localizar(p)
        if acao == "presente":
            return a.bounding_box()
        if acao == "senha":
            protegido = a.and_(self.page.locator('input[type="password"]'))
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
            a.select_option(label=valor)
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
            linhas = a.evaluate(
                "e => Array.from(e.rows, r => Array.from(r.cells,c => c.innerText.trim()))"
            )
            if (
                not linhas
                or not all(linhas[0])
                or len(set(linhas[0])) != len(linhas[0])
            ):
                raise ValueError("Cabeçalhos ausentes ou repetidos.")
            return [dict(zip(linhas[0], r, strict=True)) for r in linhas[1:]]
        else:
            raise ValueError("Operação web não disponível.")
