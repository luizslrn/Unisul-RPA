"""Consulta sob demanda e instalação portátil dos pacotes oficiais."""

from dataclasses import dataclass
from hashlib import sha256
from io import BytesIO
import ntpath
from pathlib import Path, PureWindowsPath
import re
import subprocess
import shutil
import stat
from tempfile import TemporaryDirectory
from threading import Event
from urllib.request import HTTPRedirectHandler, Request, build_opener
from zipfile import ZipFile

# Fixar aqui a chave pública Ed25519 quando começar a assinatura em produção.
# Uma chave configurada exige assinatura válida, sem retorno ao modo sem assinatura.
CHAVE_PUBLICA = ""
BASE = "https://raw.githubusercontent.com/luizslrn/Unisul-RPA/pacotes/"
NOME = re.compile(
    r"(?:Unisul-RPA|Trilha(?:-Completo)?)-([0-9]{1,4}\.[0-9]{1,4}(?:\.[0-9]{1,4})?)"
    r"(?:-pre\.([0-9]{1,4}))?\.zip"
)
MB = 1024 * 1024


@dataclass(frozen=True)
class Versao:
    arquivo: str
    numero: str
    previa: int = 0
    soma: str = ""

    @property
    def ordem(self):
        numeros = [int(n) for n in self.numero.split(".")]
        return (
            *numeros[:2],
            numeros[2] if len(numeros) == 3 else 0,
            not self.previa,
            self.previa,
        )

    @property
    def rotulo(self):
        return self.numero + (f" prévia {self.previa}" if self.previa else "")

    @property
    def notas(self):
        tag = self.numero + (f"-preview.{self.previa}" if self.previa else "")
        return "https://github.com/luizslrn/Unisul-RPA/releases/tag/v" + tag


def identificar(nome, soma=""):
    if nome == "Trilha-Completo.zip":
        return Versao(nome, "0.1", 0, soma)
    m = NOME.fullmatch(nome)
    if not m:
        raise ValueError("Nome de pacote inválido.")
    return Versao(nome, m[1], int(m[2] or 0), soma)


ATUAL = identificar("Unisul-RPA-0.23-pre.1.zip")


def catalogo(texto):
    pacotes = {}
    for linha in texto.splitlines():
        if not linha.strip():
            continue
        m = re.fullmatch(r"([a-fA-F0-9]{64})  (\S+)", linha)
        if not m or m[2] in pacotes:
            raise ValueError("Catálogo inválido ou com entradas duplicadas.")
        pacotes[m[2]] = identificar(m[2], m[1].lower())
    if not pacotes:
        raise ValueError("Catálogo vazio.")
    return sorted(pacotes.values(), key=lambda v: v.ordem, reverse=True)


class SemRedirecionamento(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise ValueError(
            "O endereço dos pacotes mudou. Confira a publicação no GitHub."
        )


def conferir(cancelar):
    if cancelar.is_set():
        raise InterruptedError("Operação cancelada.")


def obter(nome, limite, cancelar):
    conferir(cancelar)
    if nome.endswith(".zip"):
        from atualizar import obter_anexo

        return obter_anexo(nome, limite, cancelar)
    req = Request(
        BASE + nome, headers={"User-Agent": "Unisul-RPA", "Cache-Control": "no-cache"}
    )
    dados = bytearray()
    with build_opener(SemRedirecionamento()).open(req, timeout=15) as resposta:
        while True:
            conferir(cancelar)
            bloco = resposta.read(65536)
            if not bloco:
                return bytes(dados)
            dados.extend(bloco)
            if len(dados) > limite:
                raise ValueError("O download excedeu o limite permitido.")


def verificar_assinatura(dados, assinatura, chave):
    if (
        not chave.startswith("ssh-ed25519 ")
        or len(chave.split()) != 2
        or not assinatura
    ):
        raise ValueError("Chave pública ou assinatura inválida.")
    with TemporaryDirectory() as tmp:
        permitidos = Path(tmp) / "assinantes"
        arquivo = Path(tmp) / "catalogo.sig"
        permitidos.write_text("unisul " + chave.strip() + "\n", encoding="ascii")
        arquivo.write_bytes(assinatura)
        try:
            subprocess.run(
                [
                    "ssh-keygen",
                    "-Y",
                    "verify",
                    "-f",
                    str(permitidos),
                    "-I",
                    "unisul",
                    "-n",
                    "unisul-rpa",
                    "-s",
                    str(arquivo),
                ],
                input=dados,
                capture_output=True,
                check=True,
                timeout=10,
            )
        except (OSError, subprocess.SubprocessError) as exc:
            raise ValueError(
                "Não foi possível autenticar o catálogo. Confira o OpenSSH e a assinatura."
            ) from exc


def consultar(cancelar: Event):
    dados = obter("SHA256SUMS", MB, cancelar)
    if CHAVE_PUBLICA:
        verificar_assinatura(
            dados, obter("SHA256SUMS.sig", 16384, cancelar), CHAVE_PUBLICA
        )
    conferir(cancelar)
    return catalogo(dados.decode("utf-8-sig"))


def reservado(nome):
    if hasattr(ntpath, "isreserved"):
        return ntpath.isreserved(nome)
    return PureWindowsPath(nome).is_reserved()


def extrair(dados, pasta, cancelar):
    with ZipFile(BytesIO(dados)) as z:
        itens = z.infolist()
        if len(itens) > 3000 or sum(i.file_size for i in itens) > 128 * MB:
            raise ValueError("O pacote excedeu o limite de instalação.")
        raizes = set()
        for i in itens:
            conferir(cancelar)
            raiz, _, caminho = i.filename.partition("/")
            raizes.add(raiz)
            partes = caminho.rstrip("/").split("/")
            if (
                raiz not in ("Trilha", "Unisul-RPA")
                or len(raizes) != 1
                or stat.S_ISLNK(i.external_attr >> 16)
                or "\\" in caminho
                or ":" in caminho
                or any(
                    p in ("", ".", "..") or p.endswith((" ", ".")) or reservado(p)
                    for p in partes
                    if caminho
                )
            ):
                raise ValueError("Caminho inválido no pacote.")
            if i.is_dir():
                continue
            if not caminho:
                raise ValueError("Arquivo sem nome.")
            destino = pasta.joinpath(*partes)
            destino.parent.mkdir(parents=True, exist_ok=True)
            with z.open(i) as origem, destino.open("xb") as saida:
                shutil.copyfileobj(origem, saida)
        if not all((pasta / f).is_file() for f in ("iniciar.sh", "iniciar.bat")):
            raise ValueError("Pacote sem os iniciadores do Studio.")
        (pasta / "iniciar.sh").chmod(0o755)


def baixar(versao, pasta, instalar, cancelar: Event):
    nome = versao.arquivo
    identificar(nome)
    destino = Path(pasta) / (nome[:-4] if instalar else nome)
    if destino.exists() or destino.is_symlink():
        raise FileExistsError(f"{destino.name} já existe. Escolha outra pasta.")
    dados = obter(nome, 32 * MB, cancelar)
    conferir(cancelar)
    if sha256(dados).hexdigest() != versao.soma:
        raise ValueError("SHA-256 diferente do catálogo. Download descartado.")
    if instalar:
        with TemporaryDirectory(dir=pasta) as tmp:
            nova = Path(tmp) / "studio"
            nova.mkdir()
            extrair(dados, nova, cancelar)
            conferir(cancelar)
            if destino.exists() or destino.is_symlink():
                raise FileExistsError("A pasta de destino já existe.")
            nova.rename(destino)
    else:
        with destino.open("xb") as saida:
            try:
                saida.write(dados)
                saida.flush()
            except OSError:
                saida.close()
                destino.unlink(missing_ok=True)
                raise
    return destino
