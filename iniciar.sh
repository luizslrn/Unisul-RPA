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
unset PYTHONHOME PYTHONPATH
py=.venv/bin/python
if [[ ! -x "$py" ]]; then
  if ! python3 -I -m venv --without-pip --copies .venv; then
    echo "Não foi possível criar a .venv. No Lubuntu, instale python3-venv e use uma pasta local com permissão de escrita." >&2
    exit 1
  fi
fi
if ! "$py" -I -c 'import sys; sys.exit(sys.prefix == sys.base_prefix or not (3,10) <= sys.version_info[:2] <= (3,15))'; then
  echo "Ambiente inválido. Extraia o ZIP em uma pasta nova e use Python 3.10 a 3.15." >&2
  exit 1
fi

reparado=0
if ! "$py" -I -m pip --version >/dev/null 2>&1; then
  echo "Preparando o pip no ambiente local do Unisul RPA…"
  roda=instalador/pip-26.3-py3-none-any.whl
  if [[ -f "$roda" ]]; then
    # Inicialização local equivalente à do ensurepip, inclusive em distribuições sem ele.
    "$py" -I -c '
import runpy, sys
wheel = sys.argv[1]
sys.path.insert(0, wheel)
sys.argv[1:] = ["--isolated", "install", "--no-index", "--no-deps", "--force-reinstall", wheel]
runpy.run_module("pip", run_name="__main__", alter_sys=True)
' "$roda"
  elif ! "$py" -I -m ensurepip --upgrade; then
    echo "Extraia também a pasta instalador do ZIP ou instale python3-venv." >&2
    exit 1
  fi
  "$py" -I -m pip --version
  reparado=1
fi
if [[ $reparado == 1 ]] || ! cmp -s requirements.txt .venv/instalado.txt; then
  "$py" -I -m pip install -r requirements.txt
  cp requirements.txt .venv/instalado.txt
fi
if [[ "${1:-}" == --preparar ]]; then exit 0; fi
if [[ "${1:-}" == --robot ]]; then
  exec "$py" -E -B -m unisul.robot
fi
exec "$py" unisul_rpa.py
