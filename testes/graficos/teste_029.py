"""Integração local do Studio, executor, XLSX e Chromium. Sem ERP ou dados reais."""
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from functools import partial
from tempfile import TemporaryDirectory
from pathlib import Path
from threading import Thread

from PySide6.QtCore import QEventLoop, QTimer
from unisul.motor.executar import Execucao
from unisul.motor.fluxo import novo, validar
from unisul.robot.plano import carregar
from unisul.studio.editor import criar_app, Editor


def acao(t, **dados):
    return {**novo(t), **dados}


def rodar(passos, pasta):
    job = Execucao(passos, [{}], pasta=pasta, sem_tela=True)
    loop = QEventLoop()
    resultado = []
    job.fim.connect(lambda ok, msg: (resultado.append((ok, msg)), loop.quit()))
    timer = QTimer()
    timer.setSingleShot(True)
    timer.timeout.connect(job.solicitar_parada)
    timer.start(60000)
    job.iniciar(0)
    loop.exec()
    timer.stop()
    assert resultado and resultado[0][0], resultado
    return job


def testar(pasta):
    editor = Editor()
    editor.show()
    for t in ("declare", "invoke", "web_ready", "web_tab", "web_back",
              "web_download", "web_upload", "read_range", "write_range",
              "new_book", "sort_rows", "find_row", "filter_rows", "add_row",
              "remove_row", "unique_rows", "merge_rows", "row_count"):
        editor.definir("Teste", [novo(t)], False, None, False)
        editor.i = 0
        editor.propriedades()
    editor.hide()
    print("OK • 18 painéis de propriedades")
    rotina = carregar("exemplos/projeto029/Principal.json")
    job = rodar(rotina.passos, pasta)
    assert job.variaveis["total"] == 42 and "dobro" not in job.variaveis
    print("OK • Chamar fluxo, saída 42, sem vazamento da variável interna")
    escopo = [
        acao("declare", nome="valor", formato="Inteiro", formula="21"),
        acao("subflow", passos=[
            acao("declare", escopo="Bloco", nome="valor", formula="'interno'", formato="Texto")
        ]),
        acao("expression", nome="valor", formula="valor * 2")
    ]
    assert rodar(escopo, pasta).variaveis["valor"] == 42
    print("OK • restauração de escopo e tipo")
    etapas = [
        acao("declare", nome="tabela", formato="Tabela", formula="'[]'"),
        acao("add_row", linha_json='{"ID":1}'),
        acao("add_row", linha_json='{"ID":2}'),
        acao("write_range", caminho="resultado.xlsx"),
        acao("read_range", caminho="resultado.xlsx", intervalo="A1:A3", nome="retorno"),
        acao("row_count", tabela="retorno"),
    ]
    job = rodar(etapas, pasta)
    assert job.variaveis["quantidade"] == 2
    print("OK • ida e volta de duas linhas XLSX pelo executor")
    (pasta / "entrada.txt").write_text("simulado", encoding="utf8")
    (pasta / "index.html").write_text("""
    <title>Painel</title>
    <input id="arquivo" type="file" onchange="document.querySelector('a').hidden=false">
    <a hidden target="_blank" href="/outra.html">Abrir</a>
    """, encoding="utf8")
    (pasta / "outra.html").write_text("""
    <title>Relatorio</title><a id="baixar" download href="/entrada.txt">Salvar</a>
    """, encoding="utf8")
    servidor = ThreadingHTTPServer(("127.0.0.1", 0), partial(SimpleHTTPRequestHandler, directory=str(pasta)))
    Thread(target=servidor.serve_forever, daemon=True).start()
    try:
        itens = [acao("element", nome=n, origem="CSS", seletor=s)
                 for n, s in (("arquivo", "#arquivo"), ("abrir", "a"), ("baixar", "#baixar"))]
        itens.extend([
            acao("web_upload", caminho="entrada.txt"),
            acao("web_ready", ref="abrir"),
            acao("smart", ref="abrir"),
            acao("web_tab", texto="Relatorio"),
            acao("web_download", caminho="copia.txt"),
            acao("web_back", fechar=True),
            acao("web_ready", ref="arquivo", estado_web="Habilitado"),
        ])
        fluxo = [acao("browser", url=f"http://127.0.0.1:{servidor.server_port}/", passos=itens)]
        rodar(fluxo, pasta)
        assert (pasta / "copia.txt").read_text() == "simulado"
        print("OK • Chromium, upload, estabilidade, nova aba, download e retorno")
    finally:
        servidor.shutdown()
        servidor.server_close()


if __name__ == "__main__":
    app = criar_app()
    with TemporaryDirectory() as pasta:
        testar(Path(pasta))
