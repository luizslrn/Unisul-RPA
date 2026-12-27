"""Executar somente com perfil descartável. A segunda abertura vem do botão real."""

import os
import sys
from unittest.mock import patch

from PySide6.QtCore import QTimer

from unisul.robot import painel
from unisul.robot.local import diretorio
from unisul.studio.editor import Editor


def main():
    if os.environ.get("UNISUL_TESTE_ISOLADO") != "1":
        raise SystemExit("Use apenas um perfil novo reservado aos testes.")
    eventos = []
    recursos = []
    exibir = painel.Painel.exibir

    def restaurar(w):
        exibir(w)
        eventos.append(w.isVisible())
        QTimer.singleShot(350, w.sair)

    def abrir(w):
        # O instalador já preparou o Python. Não baixar navegadores para este teste.
        w.notificar = False
        if (
            sys.platform == "win32"
            and os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted"
        ):
            from unisul.robot.acesso import reparar

            # Somente no perfil descartável do CI, com banco recém-criado.
            banco = diretorio() / "central.sqlite3"
            antes = banco.read_bytes()
            reparar()
            assert banco.read_bytes() == antes
            print(
                "OK • permissão da pasta do perfil e preservação do banco", flush=True
            )
        eventos.append(w.isVisible())
        w.hide()
        # O antigo sinal por arquivo falharia mesmo com a pasta Robot gravável.
        antigo = diretorio() / "exibir"
        antigo.mkdir(exist_ok=True)
        editor = Editor()
        recursos.append(editor)
        editor.show()
        QTimer.singleShot(150, editor.abrir_robot.click)
        QTimer.singleShot(15000, w.sair)

    def fila_vazia(arquivo):
        if arquivo.exists():
            raise RuntimeError("Teste exige uma pasta de dados sem fila anterior.")
        return fila_real(arquivo)

    fila_real = painel.Fila
    with (
        patch.object(painel, "Fila", side_effect=fila_vazia),
        patch.object(painel.Painel, "exibir", restaurar),
        patch("unisul.studio.preparacao.preparar_studio", abrir),
        patch.object(painel, "perguntar", side_effect=AssertionError),
    ):
        codigo = painel.iniciar()
    assert codigo == 0 and eventos == [True, True], (codigo, eventos)
    assert (diretorio() / "exibir").is_dir()
    assert not (diretorio() / "central.lock").exists()
    print(
        "OK • abertura, janela oculta, botão Robot, sinal entre processos e saída",
        sys.version,
    )


if __name__ == "__main__":
    main()
