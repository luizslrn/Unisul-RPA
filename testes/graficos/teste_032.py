"""Cenários locais com página descartável. Sem contas de serviços."""

from tempfile import TemporaryDirectory
from pathlib import Path
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from functools import partial
from threading import Thread
from PySide6.QtTest import QTest
from unisul.motor.fluxo import novo
from unisul.robot.plano import carregar
from unisul.sistema.inspetor import Inspetor
from unisul.studio.editor import criar_app, Editor
from unisul.studio.explorador import Explorador
from unisul.studio.formulas import Formula
from testes.graficos.teste_029 import rodar, acao

PAGINA = """<meta charset="utf-8">
<iframe id="compras" src="/grade.html" width="600" height="250"></iframe>
<div id="peca"></div>
<script>document.querySelector('#peca').attachShadow({mode:'open'}).innerHTML =
'<button data-testid="dentro" onclick="this.innerText=42">Enviar</button>';</script>
<button role="combobox" aria-controls="lista" onclick="lista.hidden=false">Escolha</button>
<div role="listbox" id="lista" hidden>
 <div role="option" onclick="document.querySelector('[role=combobox]').innerText=this.innerText;lista.hidden=true">Sul</div>
</div>
<div id="painel" style="height:80px;overflow:auto"><div style="height:410px">A</div>B</div>"""

GRADE = """<table id="pedidos"><tr><th>ID</th><th>UF</th><th>Valor</th><th>Ação</th></tr>
<tr><td>12</td><td>PR</td><td>2</td><td><button>Editar</button></td></tr>
<tr><td>12</td><td>SC</td><td>45</td><td><button onclick="this.innerText='OK'">Editar</button></td></tr>
</table>"""


def exercitar(motor, url):
    w = Inspetor()
    w.sem_tela = True
    try:
        w.abrir(motor, url, 30000)
        w.page.wait_for_load_state("load")
        w.acao_web(
            dict(novo("web_ready"), estado_web="Oculto ou ausente"),
            dict(origem="CSS", seletor="button", quadros="#ausente"),
        )
        arvore = w.explorar()
        assert any(x["quadros"] and x["nome"] == "Editar" for x in arvore)
        el = next(x for x in arvore if x["tag"] == "button" and x["nome"] == "Enviar")
        w.executar(dict(origem="CSS", seletor=el["css"]), "smart", 0)
        assert w.page.get_by_text("42", exact=True).count() == 1
        alvo = dict(
            origem="CSS",
            seletor="#antigo",
            quadros="#compras",
            alternativas=[dict(origem="CSS", seletor="button")],
            recipiente="#pedidos tr",
            rotulos="12 | SC",
        )
        w.executar(alvo, "smart", 0)
        assert w.executar(alvo, "ler") == "OK"
        try:
            w.executar(dict(alvo, rotulos="12"), "smart", 0)
        except ValueError as e:
            assert "ambíguo" in str(e)
        else:
            raise AssertionError("Linha ambígua")
        grade = dict(origem="CSS", seletor="#pedidos", quadros="#compras")
        assert (
            w.acao_web(dict(novo("web_cell"), posicao=2, coluna="Valor"), grade) == "45"
        )
        w.acao_web(novo("web_scroll"), dict(origem="CSS", seletor="#painel"))
        assert w.page.locator("#painel").evaluate("e=>e.scrollTop") > 0
        w.executar(dict(origem="CSS", seletor="[role=combobox]"), "choose", "Sul")
        print(
            "OK",
            motor,
            "• árvore, iframe, duas âncoras, ambiguidade, recuperação, Shadow DOM, menu, rolagem e tabela",
        )
        return arvore
    finally:
        w.fechar()


def testar():
    app = criar_app()
    with TemporaryDirectory() as d:
        raiz = Path(d)
        exemplo = carregar("exemplos/previa032/Conferencia.json")
        pedido = rodar(exemplo.passos, raiz)
        assert pedido.variaveis["total"] == "1234,50", pedido.variaveis
        print("OK • pedido acima de mil com registro vazio")
        (raiz / "index.html").write_text(PAGINA, encoding="utf8")
        (raiz / "grade.html").write_text(GRADE, encoding="utf8")
        servidor = ThreadingHTTPServer(
            ("127.0.0.1", 0), partial(SimpleHTTPRequestHandler, directory=d)
        )
        Thread(target=servidor.serve_forever, daemon=True).start()
        url = f"http://127.0.0.1:{servidor.server_port}/"
        try:
            for motor in ("Chromium", "Firefox"):
                arvore = exercitar(motor, url)
            passos = [
                acao("expression", nome="estado", formula="'SC'"),
                acao(
                    "element",
                    nome="editar",
                    origem="CSS",
                    seletor="button",
                    quadros="#compras",
                    recipiente="#pedidos tr",
                    rotulos="12 | {{estado}}",
                ),
                acao(
                    "smart",
                    ref="editar",
                    depois="Valor igual",
                    verificar_ref="editar",
                    esperado="OK",
                    prazo=3000,
                ),
                acao(
                    "element",
                    nome="grade",
                    origem="CSS",
                    seletor="table",
                    quadros="#compras",
                ),
                acao("web_cell", ref="grade", posicao=2, coluna="Valor"),
                acao("expression", nome="total", formula="valor.ParaDecimal() * 2"),
            ]
            job = rodar([acao("browser", url=url, passos=passos)], raiz)
            assert job.variaveis["total"] == 90
            assert any("Resultado conferido" in x for x in job.historico)
            print("OK • âncora por variável e confirmação do clique no executor")
        finally:
            servidor.shutdown()
            servidor.server_close()
        e = Editor()
        e.show()
        app.processEvents()
        for t in ("smart", "element", "web_scroll", "web_cell", "expression"):
            e.definir("Teste", [novo(t)])
            e.propriedades()
        dlg = Explorador(e, arvore)
        dlg.busca.setText("Editar")
        f = Formula(
            e,
            'linha["Total"].ParaDecimal() > 1000',
            {"linha": {"Total": "1.222,33"}},
            [],
            "Booleano",
        )
        assert "True" in f.resultado.text()
        f.campo.setPlainText("linha[")
        QTest.qWait(400)
        assert not f.aplicar.isEnabled()
        print("OK • executor → célula → cálculo • interface e diagnóstico")


if __name__ == "__main__":
    testar()
