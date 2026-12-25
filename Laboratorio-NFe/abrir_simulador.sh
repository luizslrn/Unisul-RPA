#!/usr/bin/env bash
set -eu
cd -- "$(dirname -- "$0")"
unset PYTHONHOME PYTHONPATH
if [[ -z "${DISPLAY:-}" || "${XDG_SESSION_TYPE:-}" == "wayland" ]]; then
  echo "Use uma sessão gráfica X11/Xorg."
  exit 1
fi
if [[ ! -x ../.venv/bin/python ]]; then
  echo "Extraia Laboratorio-NFe dentro da pasta do Unisul 0.15 e rode iniciar.sh primeiro."
  exit 1
fi
py="$(cd .. && pwd -P)/.venv/bin/python"
exec "$py" -I simulador.py
