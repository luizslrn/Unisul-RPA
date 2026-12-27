"""Prepara Web e PDF no Python da instalação portátil, inclusive após atualização."""

import importlib
from importlib import metadata, util
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import NamedTemporaryFile

from unisul.caminhos import RAIZ

REQUISITOS = RAIZ / "instalador" / "web-pdf.txt"
MOTORES = ("chromium", "firefox")


def ambiente_local():
    prefixo = Path(sys.prefix).resolve()
    return (
        sys.prefix != sys.base_prefix
        and prefixo.parent == RAIZ
        and prefixo.name in (".venv", ".venv-unisul")
    )


def pacotes_prontos():
    try:
        for linha in REQUISITOS.read_text(encoding="utf-8").splitlines():
            nome, versao = linha.split("==")
            if metadata.version(nome) != versao or util.find_spec(nome) is None:
                return False
        return all(util.find_spec(n) is not None for n in ("greenlet", "pyee"))
    except (metadata.PackageNotFoundError, OSError, ValueError):
        return False


def contexto():
    return {
        "requisitos": REQUISITOS.read_text(encoding="utf-8"),
        "python": sys.version,
        "cache": os.environ.get("PLAYWRIGHT_BROWSERS_PATH"),
        "usuario": str(Path.home()),
        "xdg": os.environ.get("XDG_CACHE_HOME"),
        "local": os.environ.get("LOCALAPPDATA"),
    }


def marcador():
    return Path(sys.prefix) / "unisul-web-pdf.json"


def executavel(caminho):
    return Path(caminho).is_file() and os.access(caminho, os.X_OK)


def pronto():
    try:
        dados = json.loads(marcador().read_text(encoding="utf-8"))
        return (
            dados["contexto"] == contexto()
            and pacotes_prontos()
            and all(executavel(dados["motores"][m]) for m in MOTORES)
        )
    except (OSError, ValueError, TypeError, KeyError):
        return False


def localizar():
    # O Playwright resolve o caminho por sistema e revisão do navegador.
    from playwright.sync_api import sync_playwright

    with sync_playwright() as api:
        return {m: getattr(api, m).executable_path for m in MOTORES}


def executar(*args):
    subprocess.run(
        [sys.executable, "-I", "-m", *args],
        check=True,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        env={**os.environ, "PLAYWRIGHT_SKIP_BROWSER_GC": "1"},
    )


def preparar(informar):
    if not ambiente_local():
        raise RuntimeError("Abra o Studio pelo iniciador da pasta de instalação.")
    if pronto():
        return
    if not pacotes_prontos():
        informar("Instalando Playwright e leitor de PDF…")
        executar("pip", "install", "--disable-pip-version-check", "-r", str(REQUISITOS))
        importlib.invalidate_caches()
        if not pacotes_prontos():
            raise RuntimeError("Não foi possível confirmar a instalação de Web e PDF.")
    informar("Verificando os navegadores do Playwright…")
    caminhos = localizar()
    faltantes = [m for m in MOTORES if not executavel(caminhos[m])]
    if faltantes:
        informar("Instalando " + " e ".join(m.capitalize() for m in faltantes) + "…")
        # As sessões do Studio são visíveis. Dispensa o Chromium headless separado.
        executar("playwright", "install", "--no-shell", *faltantes)
        caminhos = localizar()
    if not all(executavel(caminhos[m]) for m in MOTORES):
        raise RuntimeError("Instalação dos navegadores incompleta.")
    dados = dict(contexto=contexto(), motores=caminhos)
    with NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=sys.prefix, delete=False
    ) as tmp:
        json.dump(dados, tmp)
    Path(tmp.name).replace(marcador())
