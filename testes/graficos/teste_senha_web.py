"""Teste opcional com Firefox do Playwright e formulário local em memória."""

from unisul.sistema.web import Navegador


def conferir():
    from playwright.sync_api import sync_playwright

    campo = {"origem": "CSS", "seletor": "#campo"}
    comum = {"origem": "XPath", "seletor": "//input[@id='comum']"}
    dado = "EXEMPLO_1042"
    with sync_playwright() as api:
        navegador = Navegador()
        navegador.browser = api.firefox.launch(headless=False)
        try:
            navegador.page = api_page = navegador.browser.new_page()
            api_page.set_default_timeout(5000)
            api_page.set_content('<input id="campo" type="password"><input id="comum">')
            navegador.executar(campo, "senha", dado)
            assert api_page.locator("#campo").input_value() == dado
            for alvo, acao, valor in (
                (comum, "senha", dado),
                (campo, "ler", "Valor"),
                (campo, "attribute", "value"),
            ):
                try:
                    navegador.executar(alvo, acao, valor)
                except ValueError as exc:
                    assert dado not in str(exc)
                else:
                    raise AssertionError("Operação deveria ter sido bloqueada")
            assert not api_page.locator("#comum").input_value()
        finally:
            navegador.browser.close()


if __name__ == "__main__":
    conferir()
    print("OK • senha no Firefox local, recusa de campo comum e de releitura")
