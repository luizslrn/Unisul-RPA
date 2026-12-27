#!/usr/bin/python3 -I
"""Inicia a cópia gravável da instalação Debian. Nenhuma ação roda como root."""

from contextlib import contextmanager
import fcntl
import re
import shutil
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile


PADRAO = re.compile(r"(\d+)\.(\d+)(?:\.(\d+))?(?:-pre\.(\d+))?")


def ordem(versao):
    m = PADRAO.fullmatch(versao)
    if not m:
        raise ValueError("Versão inválida.")
    return int(m[1]), int(m[2]), int(m[3] or 0), not m[4], int(m[4] or 0)


def instalada(pasta):
    fonte = pasta / "unisul/sistema/versoes.py"
    match = re.search(
        r'^ATUAL = identificar\("Unisul-RPA-([^"]+)\.zip"\)',
        fonte.read_text(encoding="utf-8"), re.M
    )
    if not match:
        raise RuntimeError(f"Não foi possível identificar a versão em {pasta}.")
    return ordem(match[1])


def escolher(base):
    fixa = base / "aplicativo"
    if fixa.is_symlink():
        raise RuntimeError("Destino redirecionado.")
    if fixa.exists():
        if not (fixa / ".instalacao-deb").is_file():
            raise RuntimeError(f"Pasta não reconhecida. Confira {fixa}.")
        return fixa
    # Manter o caminho da venv e de referências absolutas em instalações antigas.
    anteriores = [p for p in base.iterdir() if PADRAO.fullmatch(p.name)
                  and not p.is_symlink() and (p / ".instalacao-deb").is_file()]
    return max(anteriores, key=lambda p: ordem(p.name), default=fixa)


@contextmanager
def reservar(destino, migracao=None):
    controle = destino / ".atualizacoes"
    if controle.is_symlink():
        raise RuntimeError("Pasta de controle redirecionada.")
    controle.mkdir(exist_ok=True, mode=0o700)
    trava = controle / "troca.lock"
    try:
        arquivo = trava.open("xb")
    except FileExistsError as erro:
        raise RuntimeError("Outra atualização está em andamento ou existe um bloqueio pendente.") from erro
    with arquivo:
        try:
            fcntl.flock(arquivo, fcntl.LOCK_EX | fcntl.LOCK_NB)
            if any(controle.glob("studio-*.lock")):
                raise RuntimeError("Feche o Studio e escolha Sair na bandeja do Robot antes de atualizar.")
            yield
        finally:
            if migracao and not destino.exists():
                trava = migracao / ".atualizacoes/troca.lock"
            if os.path.samestat(os.fstat(arquivo.fileno()), trava.lstat()):
                trava.unlink()


def sincronizar(origem, destino, backup):
    # Trocar por arquivo, sem mover a pasta de trabalho, venv, dados ou backups.
    versoes = Path("unisul/sistema/versoes.py")
    itens = sorted((p.relative_to(origem) for p in origem.rglob("*") if p.is_file()),
                   key=lambda p: (p == versoes, p))
    alterados = []
    try:
        for nome in itens:
            novo, atual = origem / nome, destino / nome
            if any((destino / p).is_symlink() for p in [nome, *nome.parents]):
                raise RuntimeError(f"Destino redirecionado em {nome}.")
            existe = atual.exists()
            if existe and nome.parts[0] in ("exemplos", "Laboratorio-NFe"):
                continue
            if existe and atual.read_bytes() == novo.read_bytes():
                continue
            atual.parent.mkdir(parents=True, exist_ok=True)
            if existe:
                copia = backup / nome
                copia.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(atual, copia)
            novo.replace(atual)
            alterados.append((nome, existe))
    except BaseException:
        for nome, existia in reversed(alterados):
            if existia:
                (backup / nome).replace(destino / nome)
            else:
                (destino / nome).unlink()
        raise


def preparar(pacote, base):
    versao = ordem(pacote.stem.removeprefix("Unisul-RPA-"))
    destino = escolher(base)
    if destino.exists() and instalada(destino) >= versao:
        if not (destino / "iniciar.sh").is_file():
            raise RuntimeError(f"Instalação incompleta em {destino}. Preserve a pasta e consulte o guia.")
        return destino
    with tempfile.TemporaryDirectory(dir=base) as pasta, zipfile.ZipFile(pacote) as z:
        z.extractall(pasta)
        origem = Path(pasta) / "Unisul-RPA"
        if instalada(origem) != versao or not (origem / "iniciar.sh").is_file():
            raise RuntimeError("Versão incorreta ou pacote incompleto.")
        for script in origem.rglob("*.sh"):
            script.chmod(0o755)
        if destino.exists():
            with reservar(destino):
                if instalada(destino) < versao:
                    sincronizar(origem, destino, Path(pasta) / "backup")
        else:
            (origem / ".instalacao-deb").touch()
            origem.rename(destino)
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
        if "--padronizar" in sys.argv[1:] and destino != base / "aplicativo":
            novo = base / "aplicativo"
            if novo.exists() or novo.is_symlink():
                raise RuntimeError("A pasta de destino já existe.")
            with reservar(destino, novo):
                destino.rename(novo)
            destino = novo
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
