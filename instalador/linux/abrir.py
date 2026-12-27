#!/usr/bin/python3 -I
"""Inicia a cópia gravável da instalação Debian. Nenhuma ação roda como root."""

import fcntl
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile


def preparar(pacote, base):
    versao = pacote.stem.removeprefix("Unisul-RPA-")
    destino = base / versao
    if not destino.exists():
        with (
            tempfile.TemporaryDirectory(dir=base) as pasta,
            zipfile.ZipFile(pacote) as z,
        ):
            z.extractall(pasta)
            origem = Path(pasta) / "Unisul-RPA"
            for script in origem.rglob("*.sh"):
                script.chmod(0o755)
            (origem / ".instalacao-deb").touch()
            origem.rename(destino)
    if not (destino / "iniciar.sh").is_file():
        raise RuntimeError(
            f"Instalação incompleta em {destino}. Preserve a pasta e consulte o guia."
        )
    return destino


def main():
    if os.geteuid() == 0:
        raise RuntimeError("Abra o programa pela sua conta de usuário, sem sudo.")
    pasta = Path(__file__).resolve().parents[1] / "share/unisul-rpa"
    (pacote,) = pasta.glob("Unisul-RPA-*.zip")
    dados = Path(os.getenv("XDG_DATA_HOME") or Path.home() / ".local/share")
    if not dados.is_absolute():
        raise RuntimeError("XDG_DATA_HOME precisa ser um caminho absoluto.")
    base = dados / "unisul-rpa"
    base.mkdir(parents=True, exist_ok=True, mode=0o700)
    with (base / "preparacao.lock").open("a") as trava:
        fcntl.flock(trava, fcntl.LOCK_EX)
        destino = preparar(pacote, base)
        # A segunda janela só usa a venv quando a primeira concluiu o pip.
        comando = ["bash", "iniciar.sh", "--preparar"]
        if "--preparar" in sys.argv[1:]:
            subprocess.run(comando, cwd=destino, check=True)
            return
        log = base / "inicio.log"
        with log.open("w") as saida:
            processo = subprocess.Popen(
                comando, cwd=destino, stdout=saida, stderr=saida
            )
            try:
                codigo = processo.wait(timeout=0.8)
            except subprocess.TimeoutExpired:
                with subprocess.Popen(
                    [
                        "/usr/bin/zenity",
                        "--progress",
                        "--pulsate",
                        "--auto-close",
                        "--no-cancel",
                        "--title=Unisul RPA",
                        "--text=Preparando os componentes. A primeira abertura pode demorar alguns minutos.",
                    ],
                    stdin=subprocess.PIPE,
                ):
                    codigo = processo.wait()
            if codigo:
                raise RuntimeError(f"Consulte o diagnóstico em {log}.")
    os.chdir(destino)
    python = ".venv/bin/python"
    alvo = ["-m", "unisul.robot"] if "--robot" in sys.argv[1:] else ["unisul_rpa.py"]
    if "--robot-login" in sys.argv[1:]:
        alvo = ["unisul_rpa.py", "--robot-login"]
    os.execv(python, [python, "-E", "-B", *alvo])


if __name__ == "__main__":
    try:
        main()
    except Exception as erro:
        print(f"Não foi possível iniciar o Unisul RPA. {erro}", file=sys.stderr)
        if sys.stdin.isatty():
            input("Pressione Enter para fechar.")
        elif "--preparar" not in sys.argv[1:] and os.geteuid() != 0:
            subprocess.run(
                [
                    "/usr/bin/zenity",
                    "--error",
                    "--no-markup",
                    "--title=Unisul RPA",
                    f"--text=Não foi possível iniciar o programa. {erro}",
                ]
            )
        sys.exit(1)
