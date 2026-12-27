"""Atualização portátil. Também pode ser usado nas prévias 0.19 a 0.21."""

from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass
from hashlib import sha256
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
from tempfile import mkdtemp
from threading import Event
import time

from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from PySide6.QtCore import QLockFile

from unisul.sistema.versoes import ATUAL, conferir, consultar, extrair, identificar

RAIZ = Path(__file__).resolve().parent
PASTA = ".atualizacoes"
ESSENCIAIS = (
    "iniciar.sh",
    "iniciar.bat",
    "unisul_rpa.py",
    "requirements.txt",
    "unisul/studio/editor.py",
    "unisul/sistema/versoes.py",
)
PASTAS = {
    "unisul",
    "recursos",
    "instalador",
    "docs",
    "testes",
    "exemplos",
    "Laboratorio-NFe",
}
ARQUIVOS = {
    *ESSENCIAIS,
    "atualizar.py",
    "README.md",
    "CHANGELOG.md",
    ".gitignore",
    "extras.txt",
    "LICENSE",
    "LICENSE.md",
    "NOTICE",
}


class AnexoGitHub(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        u = urlsplit(newurl)
        if u.scheme != "https" or u.netloc not in {
            "release-assets.githubusercontent.com",
            "objects.githubusercontent.com",
        }:
            raise ValueError("Destino do anexo fora da distribuição oficial.")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def obter_anexo(nome, limite, cancelar):
    conferir(cancelar)
    url = identificar(nome).notas.replace("/tag/", "/download/") + "/" + nome
    req = Request(url, headers={"User-Agent": "Unisul-RPA"})
    dados = bytearray()
    with build_opener(AnexoGitHub()).open(req, timeout=30) as resposta:
        while True:
            conferir(cancelar)
            bloco = resposta.read(65536)
            if not bloco:
                return bytes(dados)
            dados.extend(bloco)
            if len(dados) > limite:
                raise ValueError("O download excedeu o limite permitido.")


def validar_caminho(local):
    if local.is_symlink() or (
        local.exists()
        and getattr(local.lstat(), "st_file_attributes", 0)
        & stat.FILE_ATTRIBUTE_REPARSE_POINT
    ):
        raise ValueError(f"Link ou redirecionamento na instalação: {local}")


class AcessoAtualizacao(RuntimeError):
    """O perfil não conseguiu registrar a sessão com segurança."""


def sem_acesso(pasta):
    return AcessoAtualizacao(
        f"Sem permissão para gravar os arquivos de controle em {pasta}. "
        "Confira se a sua conta tem permissão de Modificar nessa pasta. "
        "Preserve os backups e consulte o guia de instalação."
    )


def base(raiz):
    pasta = raiz / PASTA
    try:
        validar_caminho(pasta)
        if sys.platform == "win32":
            # Python 3.13+ traduz 0700 em uma ACL especial. Herdar da instalação.
            pasta.mkdir(exist_ok=True)
        else:
            pasta.mkdir(mode=0o700, exist_ok=True)
    except PermissionError as erro:
        raise sem_acesso(pasta) from erro
    return pasta


def travar(arquivo, ocupado, espera=0):
    """Nunca ignore um bloqueio. Só o Qt pode recuperar uma trava órfã."""
    try:
        validar_caminho(arquivo)
        try:
            info = arquivo.lstat()
        except FileNotFoundError:
            info = None
        if info and not stat.S_ISREG(info.st_mode):
            raise RuntimeError(f"Caminho de controle inválido. Confira {arquivo}.")
        trava = QLockFile(str(arquivo))
        # Uma gravação interrompida pode deixar zero bytes, sem PID. Neste
        # caso permita a verificação nativa do Qt só após 30 s. Um registro
        # com dados nunca expira só por idade, mesmo em uma tarefa longa.
        vazio = info and info.st_size == 0 and time.time() - info.st_mtime > 30
        trava.setStaleLockTime(30000 if vazio else 0)
        if trava.tryLock(espera):
            trava.setStaleLockTime(0)
            return trava
        erro = trava.error()
        if erro == QLockFile.LockError.PermissionError:
            raise sem_acesso(arquivo.parent)
        if erro == QLockFile.LockError.LockFailedError:
            pid, _, _ = trava.getLockInfo()
            if pid > 0:
                raise RuntimeError(f"{ocupado} (PID {pid}).")
            try:
                arquivo.lstat()
            except FileNotFoundError:
                raise RuntimeError(
                    f"Não foi possível criar {arquivo}. Confira a permissão de gravação e o espaço livre."
                ) from None
            raise RuntimeError(
                f"Bloqueio sem identificação em {arquivo}. "
                "Feche o Studio e o Robot, aguarde 30 segundos e tente novamente. "
                "Se persistir, confira as permissões da pasta."
            )
        raise RuntimeError(
            f"Falha ao registrar o bloqueio em {arquivo}. Confira o espaço livre e a permissão de gravação."
        )
    except PermissionError as erro:
        raise sem_acesso(arquivo.parent) from erro


@contextmanager
def exclusivo(raiz):
    trava = travar(
        base(raiz) / "troca.lock",
        "A instalação está em uso. Aguarde a liberação do bloqueio",
        espera=1000,
    )
    try:
        yield
    finally:
        trava.unlock()


def sessao(raiz):
    """Cada janela principal sinaliza seu processo. Só a troca exige exclusividade."""
    with exclusivo(raiz):
        return travar(
            raiz / PASTA / f"studio-{os.getpid()}.lock",
            "Já existe uma sessão registrada para este processo",
        )


def conferir_sessoes(raiz):
    for arquivo in base(raiz).glob("studio-*.lock"):
        if arquivo.name == f"studio-{os.getpid()}.lock":
            continue
        trava = travar(
            arquivo,
            "Finalize as execuções e feche as outras janelas do Studio. "
            "No Robot desta pasta, use Sair, inclusive se estiver na bandeja",
        )
        trava.unlock()


def verificar_instalacao(raiz):
    if (raiz / ".git").exists():
        raise ValueError("Pasta Git. Use o Git ou instale em nova pasta.")
    if not all((raiz / nome).is_file() for nome in ESSENCIAIS):
        raise ValueError("Pasta incompleta. Instale em nova pasta.")
    with exclusivo(raiz):
        conferir_sessoes(raiz)


def digest(arquivo):
    return sha256(arquivo.read_bytes()).hexdigest()


def inventario(pasta):
    arquivos = {}
    validar_caminho(pasta)
    for item in pasta.rglob("*"):
        validar_caminho(item)
        if item.is_dir():
            continue
        nome = item.relative_to(pasta)
        if nome.as_posix() not in ARQUIVOS and nome.parts[0] not in PASTAS:
            raise ValueError(f"Arquivo fora da estrutura do Studio: {nome}")
        if not item.is_file():
            raise ValueError(f"Arquivo inválido: {nome}")
        arquivos[nome] = digest(item)
    if not all(Path(n) in arquivos for n in ESSENCIAIS):
        raise ValueError("Pacote incompleto para atualização.")
    return arquivos


def destino(raiz, nome):
    local = raiz
    for parte in nome.parts:
        local /= parte
        validar_caminho(local)
    if local.exists() and not local.is_file():
        raise ValueError(f"O caminho não é um arquivo: {nome}")
    return local


@dataclass
class Plano:
    pasta: Path
    origem: Path
    nova: Path
    alteracoes: dict
    preservados: list

    def resumo_plano(self):
        linhas = [(n.as_posix(), *valores) for n, valores in self.alteracoes.items()]
        return sha256(repr(linhas).encode()).hexdigest()

    def descartar(self):
        shutil.rmtree(self.pasta)


def planejar(raiz, pasta):
    origem, nova = pasta / "origem", pasta / "nova"
    antes, depois = inventario(origem), inventario(nova)
    if Path("atualizar.py") not in depois:
        raise ValueError("Versão sem suporte a atualização no local.")
    if antes[Path("requirements.txt")] != depois[Path("requirements.txt")]:
        raise ValueError("As dependências mudaram. Use Instalar em nova pasta.")
    alteracoes, preservados = {}, []
    for nome in sorted(antes.keys() | depois.keys()):
        local = destino(raiz, nome)
        atual = digest(local) if local.exists() else None
        esperado, novo = antes.get(nome), depois.get(nome)
        if atual == novo:
            continue
        if atual is not None and atual != esperado:
            if nome.parts[0] in (
                "exemplos",
                "Laboratorio-NFe",
                "docs",
            ) and nome.suffix.lower() not in (".py", ".bat", ".sh"):
                preservados.append(nome)
                continue
            raise ValueError(
                f"Arquivo local diferente do original: {nome}. Use uma nova pasta."
            )
        alteracoes[nome] = (atual, novo)
    return Plano(pasta, origem, nova, alteracoes, preservados)


def preparar(raiz, versao, catalogo, cancelar):
    if versao.ordem <= ATUAL.ordem or versao not in catalogo:
        raise ValueError("Escolha uma versão mais recente do catálogo.")
    anterior = next((v for v in catalogo if v.arquivo == ATUAL.arquivo), None)
    if not anterior:
        raise ValueError("A versão em uso não está no catálogo. Instale em nova pasta.")
    verificar_instalacao(raiz)
    pasta = Path(mkdtemp(prefix="versao-", dir=base(raiz)))
    try:
        # Identifique os arquivos originais mesmo nas prévias sem manifesto local.
        for pacote, nome in ((anterior, "origem"), (versao, "nova")):
            dados = obter_anexo(pacote.arquivo, 32 * 1024 * 1024, cancelar)
            if sha256(dados).hexdigest() != pacote.soma:
                raise ValueError("SHA-256 diferente do catálogo. Download descartado.")
            (pasta / nome).mkdir()
            extrair(dados, pasta / nome, cancelar)
        plano = planejar(raiz, pasta)
        conferir(cancelar)
        return plano
    except BaseException:
        shutil.rmtree(pasta)
        raise


def trocar(raiz, plano, resumo_plano):
    if plano.resumo_plano() != resumo_plano:
        raise ValueError("A instalação mudou durante o preparo. Tente novamente.")
    backup = plano.pasta / "backup"
    backup.mkdir()
    registro = plano.pasta / "arquivos.txt"
    registro.write_text(
        "".join(
            ("novo " if antigo is None else "original ") + nome.as_posix() + "\n"
            for nome, (antigo, _) in plano.alteracoes.items()
        )
        + "".join("preservado " + n.as_posix() + "\n" for n in plano.preservados),
        encoding="utf-8",
    )
    # O backup inteiro deve estar pronto antes da primeira substituição.
    for nome, (antigo, _) in plano.alteracoes.items():
        if antigo is not None:
            copia = backup / nome
            copia.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(destino(raiz, nome), copia)
            if digest(copia) != antigo:
                raise ValueError(f"Arquivo alterado durante a cópia: {nome}")
    aplicados = []
    try:
        for nome, (antigo, novo) in plano.alteracoes.items():
            local = destino(raiz, nome)
            if (digest(local) if local.exists() else None) != antigo:
                raise ValueError(f"Arquivo alterado durante a troca: {nome}")
            if novo is None:
                local.unlink()
            else:
                arquivo = plano.nova / nome
                if digest(arquivo) != novo:
                    raise ValueError(f"Arquivo do pacote alterado: {nome}")
                local.parent.mkdir(parents=True, exist_ok=True)
                arquivo.replace(local)
            aplicados.append(nome)
    except BaseException:
        restaurar(raiz, plano, aplicados)
        raise
    return aplicados


def restaurar(raiz, plano, aplicados):
    falhas = []
    for nome in reversed(aplicados):
        try:
            local = destino(raiz, nome)
            antigo, novo = plano.alteracoes[nome]
            if (digest(local) if local.exists() else None) != novo:
                raise ValueError(f"Modificado após a troca: {nome}")
            if antigo is None:
                local.unlink()
            else:
                copia = plano.pasta / "backup" / nome
                if digest(copia) != antigo:
                    raise ValueError(f"Cópia inválida: {nome}")
                temporario = plano.pasta / "restaurando"
                shutil.copy2(copia, temporario)
                temporario.replace(local)
        except (OSError, ValueError) as erro:
            falhas.append(str(erro))
    if falhas:
        raise RuntimeError(f"Restauração incompleta. Consulte {plano.pasta}: {falhas}")


def abrir(raiz, pasta=None):
    ambiente = os.environ.copy()
    if pasta:
        ambiente["UNISUL_REINICIO"] = pasta.name
    host = raiz / "Unisul.Studio.exe"
    if sys.platform == "win32" and host.is_file():
        return subprocess.Popen([str(host)], cwd=raiz, env=ambiente)
    return subprocess.Popen(
        [sys.executable, "-E", "-B", "unisul_rpa.py"],
        cwd=raiz,
        env=ambiente,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )


def aplicar(raiz, pasta, resumo_plano):
    with exclusivo(raiz):
        conferir_sessoes(raiz)
        plano = planejar(raiz, pasta)
        aplicados = trocar(raiz, plano, resumo_plano)
    try:
        processo = abrir(raiz, pasta)
        prazo = time.monotonic() + 45
        while not (pasta / "pronto").exists():
            if processo.poll() is not None:
                raise RuntimeError("A nova versão fechou antes de mostrar o editor.")
            if time.monotonic() >= prazo:
                # Nunca altere arquivos por baixo de um processo que ainda está vivo.
                print(f"Inicialização não confirmada. Confira o Studio e {pasta}.")
                return
            time.sleep(0.15)
    except Exception:
        with exclusivo(raiz):
            conferir_sessoes(raiz)
            restaurar(raiz, plano, aplicados)
        raise
    finally:
        for diretorio in (plano.origem, plano.nova):
            shutil.rmtree(diretorio, ignore_errors=True)


def reiniciar(plano):
    # A substituição do processo libera Qt e os arquivos do Studio anterior.
    comando = [
        sys.executable,
        "-E",
        "-B",
        str(RAIZ / "atualizar.py"),
        "--aplicar",
        plano.pasta.name,
        plano.resumo_plano(),
    ]
    if sys.platform == "win32":
        # subprocess preserva aspas de caminhos com espaços no Windows.
        sys.exit(
            subprocess.call(
                comando, cwd=RAIZ, creationflags=subprocess.CREATE_NO_WINDOW
            )
        )
    os.execv(sys.executable, comando)


def migrar():
    print(f"Unisul RPA {ATUAL.rotulo} • {RAIZ}")
    print("Feche todas as janelas do Studio e salve seus fluxos antes de continuar.")
    catalogo = consultar(Event())
    # As prévias antigas não sabem validar assinaturas. O assistente só migra para 0.21.
    versao = next((v for v in catalogo if v.arquivo == "Unisul-RPA-0.21.zip"), None)
    if not versao:
        raise RuntimeError(
            "A 0.21 ainda não aparece no catálogo. Tente de novo mais tarde."
        )
    if versao.ordem <= ATUAL.ordem:
        print("Abra o Studio e use Procurar atualizações.")
        return
    if (
        input(f"Atualizar para {versao.rotulo} nesta pasta e abrir o Studio? [s/N] ")
        .strip()
        .lower()
        == "s"
    ):
        plano = preparar(RAIZ, versao, catalogo, Event())
        aplicar(RAIZ, plano.pasta, plano.resumo_plano())


if __name__ == "__main__":
    try:
        if len(sys.argv) == 1:
            migrar()
        elif len(sys.argv) == 4 and sys.argv[1] == "--aplicar":
            nome = sys.argv[2]
            if not nome.startswith("versao-") or Path(nome).name != nome:
                raise ValueError("Pasta de atualização inválida.")
            trabalho = base(RAIZ) / nome
            validar_caminho(trabalho)
            aplicar(RAIZ, trabalho, sys.argv[3])
    except Exception as erro:
        print(f"Falha na atualização: {erro}", file=sys.stderr)
        if len(sys.argv) == 4 and "trabalho" in globals() and trabalho.is_dir():
            (trabalho / "erro.txt").write_text(str(erro), encoding="utf-8")
            if not (trabalho / "restaurando").exists():
                print("Consulte o registro e reabra pelo iniciador.", file=sys.stderr)
        sys.exit(1)
