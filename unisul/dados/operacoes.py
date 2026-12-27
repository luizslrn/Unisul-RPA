"""Operações locais limitadas à pasta indicada durante a execução."""

import json
import shutil
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import build_opener, HTTPRedirectHandler
from defusedxml import ElementTree

ARQUIVOS = {
    "web_upload", "web_download",
    "read_range", "write_range", "new_book",
    "file_exists",
    "list_files",
    "move_file",
    "copy_file",
    "rename_file",
    "xml",
    "pdf",
}


def resolver(pasta, nome):
    if not pasta:
        raise ValueError("Escolha a pasta de trabalho.")
    raiz = Path(pasta).resolve(strict=True)
    arq = Path(nome)
    if arq.anchor or ".." in arq.parts:
        raise ValueError("Use um caminho relativo à pasta.")
    caminho = raiz
    for parte in arq.parts:
        if ":" in parte:
            raise ValueError("Nome de arquivo inválido.")
        caminho /= parte
        if caminho.is_symlink() or getattr(caminho, "is_junction", lambda: False)():
            raise ValueError("Atalhos não são aceitos.")
    if not caminho.resolve().is_relative_to(raiz):
        raise ValueError("Arquivo fora da pasta.")
    return caminho


def operar(pasta, p):
    t = p["tipo"]
    a = resolver(pasta, p["caminho"])
    if t == "file_exists":
        return a.is_file()
    if t == "list_files":
        return sorted(
            str(f.relative_to(Path(pasta).resolve()))
            for f in a.iterdir()
            if not f.is_symlink()
            and f.is_file()
            and f.name.lower().endswith(p["sufixo"].lower())
        )
    if not a.is_file():
        raise ValueError("Arquivo de origem inexistente.")
    if t in ("xml", "pdf"):
        if a.stat().st_size > 16 * 1024**2:
            raise ValueError("Use um documento de até 16 MiB.")
        if t == "xml":
            raiz = ElementTree.parse(a, forbid_dtd=True)
            itens = [x for x in raiz.iter() if x.tag.split("}")[-1] == p["tag"]]
            if len(itens) != 1:
                raise ValueError("A tag precisa ocorrer exatamente uma vez.")
            return (itens[0].text or "").strip()
        try:
            from pypdf import PdfReader
        except ImportError:
            raise ValueError("Leitor de PDF indisponível. Reabra o Studio pelo iniciador para concluir a instalação.")
        pdf = PdfReader(a)
        if pdf.is_encrypted or len(pdf.pages) > 100:
            raise ValueError("Use PDF aberto com até 100 páginas.")
        return "\n".join(x.extract_text() or "" for x in pdf.pages)
    if t not in ("copy_file", "move_file", "rename_file"):
        raise ValueError("Operação desconhecida.")
    nome = p["destino"]
    if t == "rename_file":
        if Path(nome).name != nome:
            raise ValueError("Informe apenas o novo nome.")
        nome = str(Path(p["caminho"]).with_name(nome))
    b = resolver(pasta, nome)
    with a.open("rb") as origem:
        with b.open("xb") as destino:
            shutil.copyfileobj(origem, destino)
    if t != "copy_file":
        a.unlink()


class SemRedirecionamento(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def consultar(url, como_json):
    u = urlsplit(url)
    if u.scheme != "https" or not u.hostname or u.username is not None:
        raise ValueError("Informe um endereço HTTPS sem credenciais.")
    with build_opener(SemRedirecionamento).open(url, timeout=8) as r:
        b = r.read(1048577)
    if len(b) > 1048576:
        raise ValueError("Resposta acima de 1 MiB.")
    s = b.decode("utf-8-sig")
    return json.loads(s) if como_json else s
