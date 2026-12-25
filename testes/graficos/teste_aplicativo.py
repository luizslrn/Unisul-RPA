"""Execute em uma sessão gráfica Linux isolada com --sessao-isolada."""

import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QFileDialog, QLineEdit, QPushButton

from testes.graficos.teste_tela import esperar
from unisul.studio.editor import EXEMPLO, Editor, criar_app


def testar():
    _app = criar_app()
    with tempfile.TemporaryDirectory() as temp:
        pasta = Path(temp)
        alvo = pasta / "Formulário local"
        if " " in sys.executable:
            raise RuntimeError(
                "Use o Python de um ambiente de teste sem espaços no caminho do interpretador."
            )
        alvo.write_text(
            "#!"
            + sys.executable
            + "\n"
            + r"""
from pathlib import Path
from PySide6.QtWidgets import QApplication,QLineEdit,QLabel,QVBoxLayout,QWidget
from PySide6.QtCore import QTimer
with open("aberturas.txt","a") as f:
    f.write("aberto\n")
app=QApplication([])
w=QWidget()
w.setWindowTitle("Teste externo")
w.setStyleSheet("background:white;color:#152138;font-size:25px")
w.resize(520,240)
layout=QVBoxLayout(w)
label=QLabel("Carregando")
campo=QLineEdit()
layout.addWidget(label)
layout.addWidget(campo)
def iniciar():
    label.setText("Cadastro liberado")
    campo.setFocus()
def gravar():
    with open("resultado.txt","a",encoding="utf-8") as f:
        f.write(campo.text()+"\n")
    campo.clear()
    if len(Path("resultado.txt").read_text(encoding="utf-8").splitlines())==3:
        app.quit()
campo.returnPressed.connect(gravar)
w.show()
w.raise_()
w.activateWindow()
QTimer.singleShot(1500,iniciar)
QTimer.singleShot(30000,app.quit)
app.exec()
""",
            encoding="utf-8",
        )
        alvo.chmod(0o700)
        editor = Editor()
        editor.novo()
        editor.show()
        QTest.qWait(100)

        def clicar(texto):
            botao = next(
                b
                for b in editor.findChildren(QPushButton)
                if b.isVisible() and b.text().strip() == texto
            )
            QTest.mouseClick(botao, Qt.LeftButton)
            QTest.qWait(100)

        clicar("Usar aplicativo")
        with patch.object(QFileDialog, "getOpenFileName", return_value=(str(alvo), "")):
            clicar("Escolher programa")
        assert editor.passos[0]["caminho"] == str(alvo)
        editor.direita.findChildren(QLineEdit)[-1].setText("Cadastro liberado")
        assert editor.passos[0]["pronto"] == "Cadastro liberado"
        editor.atualizar_campo("segundos", 0.1)
        editor.adicionar("fill")
        editor.atualizar_campo("texto", "{{Nome}}")
        editor.adicionar("key")
        editor.atualizar_campo("tecla", "Enter")
        arquivo = str(pasta / "passos.json")
        esperado = editor.passos
        with patch.object(QFileDialog, "getSaveFileName", return_value=(arquivo, "")):
            editor.salvar()
        editor.novo()
        with patch.object(QFileDialog, "getOpenFileName", return_value=(arquivo, "")):
            editor.abrir()
        assert editor.passos == esperado
        assert not (pasta / "aberturas.txt").exists()
        with patch.object(
            QFileDialog, "getOpenFileName", return_value=(str(EXEMPLO), "")
        ):
            editor.importar()
        editor.todos = True

        def confirmar(titulo, msg):
            assert str(alvo) in msg and "1×" in msg
            return True

        editor.confirmar = confirmar
        problemas = []
        editor.aviso = lambda m: problemas.append(str(m))
        clicar("Executar")
        esperar(lambda: editor.logs or problemas, 40)
        print(editor.logs, problemas, flush=True)
        assert not problemas
        assert "Texto encontrado" in editor.logs[0]
        assert (pasta / "aberturas.txt").read_text().splitlines() == ["aberto"]
        assert (pasta / "resultado.txt").read_text(encoding="utf-8").splitlines() == [
            r["Nome"] for r in editor.dados
        ]
        print(
            "OK • edição, JSON, abertura única, espera por OCR e três nomes preenchidos"
        )


if __name__ == "__main__":
    if sys.platform == "linux" and sys.argv[1:] == ["--sessao-isolada"]:
        testar()
    else:
        print("Use --sessao-isolada somente em uma sessão gráfica Linux X11 de teste.")
