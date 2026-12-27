"""Ensaio local de indicação no Firefox e edição no Studio."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from unittest.mock import patch
from PySide6.QtWidgets import QMessageBox, QApplication
from unisul.studio.editor import Editor, criar_app
from unisul.studio.inspetor import PainelWeb, abrir, navegador_dono
from unisul.motor.fluxo import novo, validar
from testes.graficos.teste_tela import esperar

HTML = b"""<meta charset="utf-8">
<style>body{margin:50px}button,input{padding:12px}button{background:#c52439;color:white;border:0}</style>
<form onsubmit="event.preventDefault();this.dataset.confirmado='sim'">
<div><label>First Name</label><input ng-reflect-name="labelFirstName"></div>
<input type=password value='FICTICIO'>
<button type=submit><span>Enviar</span></button></form>
<script>const campo=document.querySelector("input");campo.id=campo.name='x'+Math.random().toString().slice(2,8)</script>"""


class Form(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.end_headers()
        self.wfile.write(HTML)


def indicar(web, css):
    p = web.page
    r = p.locator(css).bounding_box(timeout=3000)
    x, y = r["x"] + r["width"] / 2, r["y"] + r["height"] / 2
    p.mouse.move(x, y)
    p.mouse.click(x, y)


def conferir(web, el):
    p = web.page
    p.locator("input").first.evaluate("e=>e.removeAttribute('ng-reflect-name')")
    web.executar(el, "fill", "Lia", dict(substituir=True))
    assert web.executar(el, "ler", "Valor") == "Lia"
    web.iniciar()
    p.keyboard.press("Escape")
    assert web.ler_indicacao() is False
    web.iniciar()
    indicar(web, "input[type=password]")
    senha = web.ler_indicacao()
    assert not senha["imagem"] and "FICTICIO" not in str(senha)
    web.iniciar()
    indicar(web, "span")
    botao = web.ler_indicacao()
    assert botao["tag"] == "button" and botao["imagem"]
    assert not p.locator("form").get_attribute("data-confirmado")
    p.mouse.move(0, 0)
    visual = dict(
        alternativas=[], origem="CSS", seletor="#inexistente", imagem=botao["imagem"]
    )
    web.executar(visual, "smart", 0)
    assert p.locator("form").get_attribute("data-confirmado") == "sim"
    p.locator("button").evaluate("b=>b.after(b.cloneNode(true))")
    try:
        web.executar(visual, "smart", 0)
    except ValueError as exc:
        assert "repetido" in str(exc)
    else:
        raise AssertionError("Recorte duplicado aceito")


def ensaio(url):
    e = Editor()
    fill = dict(novo("fill"), texto="Lia")
    bloco = dict(novo("browser"), motor="Firefox", url=url, passos=[fill])
    e.definir("Teste", [bloco])
    e.escolher(0, bloco["passos"])
    assert navegador_dono(e.passos, fill) is bloco
    e.show()
    preferencia = e.controles.manter.isChecked()
    abrir(e, fill)
    d = QApplication.activeModalWidget()
    assert isinstance(d, PainelWeb)
    try:
        d.abrir.click()
        esperar(lambda: d.futuro is None, 45)
        assert d.conectado, d.aviso.text()
        for manter in [True, False]:
            e.controles.manter.setChecked(manter)
            d.indicar.click()
            assert not d.isVisible() and not e.isVisible()
            d.pool.submit(lambda: d.web.page.keyboard.press("Escape")).result(6)
            esperar(lambda: not d.capturando)
            assert (
                e.isVisible()
                and d.isVisible()
                and QApplication.activeModalWidget() is d
            )
        e.controles.manter.setChecked(True)
        d.indicar.click()
        assert not d.isVisible() and not e.isVisible()
        d.pool.submit(indicar, d.web, "div input").result(6)
        esperar(lambda: not d.capturando, 10)
        assert d.isVisible() and e.isVisible()
        assert d.aplicar.isEnabled(), d.aviso.text()
        assert d.linhas[0][2].text() == 'input[ng-reflect-name="labelFirstName"]'
        d.destacar.click()
        esperar(lambda: d.futuro is None)
        assert "Alvo destacado" in d.aviso.text(), d.aviso.text()
        assert (
            d.pool.submit(lambda: d.web.page.locator("div input").input_value()).result(
                5
            )
            == ""
        )
        with patch.object(QMessageBox, "question", return_value=QMessageBox.Yes):
            d.recarregar.click()
            esperar(lambda: d.futuro is None, 12)
        assert all(r[3].text() == "Reencontrado" for r in d.linhas)
        d.linhas[0][2].setText("input")
        assert not d.aplicar.isEnabled()
        d.testar.click()
        esperar(lambda: d.futuro is None)
        assert d.linhas[0][3].text() == "2 alvos"
        d.destacar.click()
        esperar(lambda: d.futuro is None)
        assert "ambíguo" in d.aviso.text(), d.aviso.text()
        d.linhas[0][2].setText('input[ng-reflect-name="labelFirstName"]')
        d.testar.click()
        esperar(lambda: d.futuro is None)
        assert d.aplicar.isEnabled()
        cabecalho = d.tabela.verticalHeader()
        cabecalho.moveSection(1, 0)
        assert d.selecionados()[0][1].currentText() == "XPath"
        cabecalho.moveSection(0, 1)
        itens = [
            dict(origem=m.currentText(), seletor=v.text())
            for _, m, v, _ in d.selecionados()
        ]
        d.pool.submit(conferir, d.web, dict(**itens[0], alternativas=itens[1:])).result(
            30
        )
        d.aplicar.click()
        validar(e.passos)
        assert fill["ref"] == "first_name"
        e.historico_edicao.navegar()
        assert len(e.passos) == 1 and not e.passos[0]["passos"][0].get("ref")
        # A janela do navegador pode ser fechada pelo usuário durante a indicação.
        abrir(e, e.passos[0]["passos"][0])
        d = QApplication.activeModalWidget()
        d.abrir.click()
        esperar(lambda: d.futuro is None, 45)
        assert d.conectado, d.aviso.text()
        d.indicar.click()
        d.pool.submit(lambda: d.web.page.close()).result(8)
        esperar(lambda: not d.capturando, 12)
        assert e.isVisible() and d.isVisible() and d.abrir.isEnabled()
        d.reject()
    finally:
        e.controles.manter.setChecked(preferencia)
        if QApplication.activeModalWidget() is d:
            d.reject()
        e.hide()


if __name__ == "__main__":
    app = criar_app()
    with ThreadingHTTPServer(("127.0.0.1", 0), Form) as servidor:
        Thread(target=servidor.serve_forever, daemon=True).start()
        try:
            ensaio(f"http://127.0.0.1:{servidor.server_port}/")
        finally:
            servidor.shutdown()
    print("OK • captura, edição, recarga, senha, âncora, recorte, duplicata e desfazer")
