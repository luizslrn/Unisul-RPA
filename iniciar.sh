#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
if [[ -z "${DISPLAY:-}" || "${XDG_SESSION_TYPE:-}" == "wayland" ]]; then
  echo "Abra um terminal em uma sessão gráfica X11/Xorg. Consulte o README.md."
  exit 1
fi
if ! command -v tesseract >/dev/null; then
  echo "Instale o Tesseract e o idioma português conforme o README.md."
  exit 1
fi
if [[ ! -x .venv/bin/python ]]; then
  python3 -m venv .venv
fi
if ! cmp -s requirements.txt .venv/instalado.txt; then
  .venv/bin/python -m pip install -r requirements.txt
  cp requirements.txt .venv/instalado.txt
fi
exec .venv/bin/python unisul_rpa.py
