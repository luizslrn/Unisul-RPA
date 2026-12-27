#!/usr/bin/env bash
# Apenas em runner Ubuntu descartável, sem instalação anterior.
set -euo pipefail
[[ "${GITHUB_ACTIONS:-}" == true && "${RUNNER_ENVIRONMENT:-}" == github-hosted ]] || exit 1
if dpkg-query -W unisul-rpa 2>/dev/null; then exit 1; fi
export XDG_DATA_HOME="$RUNNER_TEMP/Unisul Dados"
export XDG_CONFIG_HOME="$RUNNER_TEMP/Unisul Config"
echo "fc3f083bc829bc4176e70ee374ce4e2ef841a656fd1c624e6b36eb9ae8c23a92  $3" | sha256sum -c -
sudo apt-get update -qq
sudo apt-get install -y --no-install-recommends desktop-file-utils xvfb xauth "$(realpath "$3")"
for app in studio robot; do
  test -s "/usr/share/icons/hicolor/scalable/apps/unisul-$app.svg"
  grep -Fx "Icon=unisul-$app" "/usr/share/applications/unisul-$app.desktop"
  grep -Fx "Terminal=false" "/usr/share/applications/unisul-$app.desktop"
  desktop-file-validate "/usr/share/applications/unisul-$app.desktop"
done
xvfb-run -a /usr/bin/unisul-rpa --preparar
base="$XDG_DATA_HOME/unisul-rpa"
local_antigo="$base/0.24-pre.8"
echo manter > "$local_antigo/.venv/sentinela"
echo manter > "$local_antigo/meu fluxo.json"
echo manter > "$local_antigo/exemplos/usuario.csv"
antes=$(stat -c '%i %y' "$local_antigo/.venv/instalado.txt")
sudo apt-get install -y --no-install-recommends "$(realpath "$1")"
mkdir -p "$local_antigo/.atualizacoes"
touch "$local_antigo/.atualizacoes/studio-1234.lock"
if xvfb-run -a /usr/bin/unisul-rpa --preparar </dev/null; then exit 1; fi
unlink "$local_antigo/.atualizacoes/studio-1234.lock"
xvfb-run -a /usr/bin/unisul-rpa --preparar
test ! -e "$base/aplicativo"
test ! -e "$base/$2"
pushd "$local_antigo"
grep -F "$2.zip" unisul/sistema/versoes.py
for item in .venv/sentinela "meu fluxo.json" exemplos/usuario.csv; do grep -Fx manter "$item"; done
test "$antes" = "$(stat -c '%i %y' .venv/instalado.txt)"
echo 'OK - atualização preservou o diretório e o ambiente'
export QT_QPA_PLATFORM=offscreen
.venv/bin/python -B -m unittest testes.unitarios.test_travas
.venv/bin/python -B -m testes.graficos.teste_arquivo
.venv/bin/python -B -m testes.graficos.teste_robot
UNISUL_TESTE_ISOLADO=1 .venv/bin/python -B -m testes.graficos.teste_reabrir_robot
.venv/bin/python -B -m unisul.robot executar exemplos/robot024/conferencia.json --confirmar --sem-log
echo preservar > "meu fluxo.json"
echo preservar > exemplos/robot024/pedidos.csv
xvfb-run -a /usr/bin/unisul-rpa --preparar
test "$antes" = "$(stat -c '%i %y' .venv/instalado.txt)"
popd
xvfb-run -a /usr/bin/unisul-rpa --padronizar --preparar
test ! -e "$local_antigo"
pushd "$base/aplicativo"
test "$antes" = "$(stat -c '%i %y' .venv/instalado.txt)"
.venv/bin/python -B -m testes.graficos.teste_arquivo
sudo apt-get remove -y unisul-rpa
test ! -e /usr/bin/unisul-rpa
test ! -e /usr/share/applications/unisul-robot.desktop
grep -Fx preservar "meu fluxo.json"
grep -Fx preservar exemplos/robot024/pedidos.csv
popd
echo 'OK - instalação, atalhos, Studio, Robot, remoção e dados preservados'
