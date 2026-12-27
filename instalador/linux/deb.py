"""Montagem sem privilégios a partir do mesmo ZIP oferecido no Studio."""

import re
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

CONTROLE = """Package: unisul-rpa
Version: {versao}
Architecture: amd64
Section: utils
Priority: optional
Maintainer: Unisul RPA <luizslrn@users.noreply.github.com>
Homepage: https://github.com/luizslrn/Unisul-RPA
Depends: python3 (>= 3.10), python3 (<< 3.16), python3-venv, zenity, python3-gi, python3-pyatspi, at-spi2-core, tesseract-ocr, tesseract-ocr-por, libgl1, libegl1, libxkbcommon-x11-0, libxcb-cursor0, libxcb-icccm4, libxcb-keysyms1, libxcb-image0, libxcb-render-util0, libxcb-xinerama0, libnss3, libgtk-3-0t64 | libgtk-3-0, libasound2t64 | libasound2, libgbm1, libxcomposite1, libxdamage1, libxrandr2, libxfixes3, libxtst6
Description: Studio e Robot para automação de tarefas em X11
 Instala atalhos e uma base local do Unisul RPA.
 Requer internet para preparar o ambiente do usuário na primeira abertura.
"""
ATALHO = """[Desktop Entry]
Type=Application
Name=Unisul {nome}
Exec=/usr/bin/unisul-rpa{argumento}
Icon=unisul-{id}
Terminal=false
Categories=Utility;
"""


def criar(pacote):
    pacote = Path(pacote).resolve()
    m = re.fullmatch(r"Unisul-RPA-([0-9.]+(?:-pre\.[0-9]+)?)\.zip", pacote.name)
    if not m:
        raise ValueError("Nome de pacote incompatível.")
    versao = m[1].replace("-pre.", "~pre")
    saida = pacote.with_name(pacote.stem + "-amd64.deb")
    with TemporaryDirectory() as tmp, ZipFile(pacote) as zipfile:
        raiz = Path(tmp) / "deb"

        def incluir(nome, dados, modo=0o644):
            local = raiz / nome
            local.parent.mkdir(exist_ok=True, parents=True)
            local.write_bytes(dados)
            local.chmod(modo)
            return local

        incluir("DEBIAN/control", CONTROLE.format(versao=versao).encode())
        incluir(
            "usr/bin/unisul-rpa",
            zipfile.read("Unisul-RPA/instalador/linux/abrir.py"),
            0o755,
        )
        incluir("usr/share/unisul-rpa/" + pacote.name, pacote.read_bytes())
        for nome, arg in [("Studio", ""), ("Robot", " --robot")]:
            simbolo = "robot" if nome == "Robot" else "unisul"
            incluir(
                f"usr/share/icons/hicolor/scalable/apps/unisul-{nome.lower()}.svg",
                zipfile.read(f"Unisul-RPA/recursos/icones/{simbolo}.svg"),
            )
            atalho = incluir(
                "usr/share/applications/unisul-" + nome.lower() + ".desktop",
                ATALHO.format(nome=nome, argumento=arg, id=nome.lower()).encode(),
            )
            if shutil.which("desktop-file-validate"):
                subprocess.run(["desktop-file-validate", atalho], check=True)
        for item in [raiz, *raiz.rglob("*")]:
            if item.is_dir():
                item.chmod(0o755)
        subprocess.run(
            ["dpkg-deb", "--root-owner-group", "-Zxz", "-z4", "--build", raiz, saida],
            check=True,
        )
    return saida


if __name__ == "__main__":
    criar(sys.argv[1])
