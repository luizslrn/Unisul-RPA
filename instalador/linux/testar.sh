#!/usr/bin/env bash
# Apenas em runner Ubuntu descartável, sem instalação anterior.
set -euo pipefail
[[ "${GITHUB_ACTIONS:-}" == true && "${RUNNER_ENVIRONMENT:-}" == github-hosted ]] || exit 1
if dpkg-query -W unisul-rpa 2>/dev/null; then exit 1; fi
export XDG_DATA_HOME="$RUNNER_TEMP/Unisul Dados"
export XDG_CONFIG_HOME="$RUNNER_TEMP/Unisul Config"
sudo apt-get update -qq
sudo apt-get install -y --no-install-recommends desktop-file-utils xvfb xauth "$(realpath "$1")"
for app in studio robot; do
  test -s "/usr/share/icons/hicolor/scalable/apps/unisul-$app.svg"
  grep -Fx "Icon=unisul-$app" "/usr/share/applications/unisul-$app.desktop"
  grep -Fx "Terminal=false" "/usr/share/applications/unisul-$app.desktop"
  desktop-file-validate "/usr/share/applications/unisul-$app.desktop"
done
xvfb-run -a /usr/bin/unisul-rpa --preparar
pushd "$XDG_DATA_HOME/unisul-rpa/$2"
export QT_QPA_PLATFORM=offscreen
.venv/bin/python -B -m unittest testes.unitarios.test_travas
.venv/bin/python -B -m testes.graficos.teste_arquivo
.venv/bin/python -B -m testes.graficos.teste_robot
UNISUL_TESTE_ISOLADO=1 .venv/bin/python -B -m testes.graficos.teste_reabrir_robot
.venv/bin/python -B -m unisul.robot executar exemplos/robot024/conferencia.json --confirmar --sem-log
echo preservar > "meu fluxo.json"
echo preservar > exemplos/robot024/pedidos.csv
xvfb-run -a /usr/bin/unisul-rpa --preparar
sudo apt-get remove -y unisul-rpa
test ! -e /usr/bin/unisul-rpa
test ! -e /usr/share/applications/unisul-robot.desktop
grep -Fx preservar "meu fluxo.json"
grep -Fx preservar exemplos/robot024/pedidos.csv
popd
echo 'OK - instalação, atalhos, Studio, Robot, remoção e dados preservados'
