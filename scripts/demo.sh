#!/usr/bin/env bash
# Demo local: sirve las fixtures por HTTP, corre dos pasadas y muestra el CSV.
set -euo pipefail
cd "$(dirname "$0")/.."

PY="${PY:-/home/raspberrypi/portfolio/.venv/bin/python}"
PUERTO="${PUERTO:-8765}"

rm -rf datos
mkdir -p datos

"$PY" -m http.server "$PUERTO" --bind 127.0.0.1 >/dev/null 2>&1 &
SERVIDOR=$!
trap 'kill "$SERVIDOR" 2>/dev/null || true' EXIT
sleep 1

export ALERTAS_BASE_URL="http://127.0.0.1:$PUERTO/"

echo "== Primera pasada: histórico de 30 días + medición de hoy =="
"$PY" -m src.main --una-vez --seed --config config.json

echo
echo "== Segunda pasada inmediata: el cooldown evita repetir =="
"$PY" -m src.main --una-vez --config config.json

echo
echo "== datos/alerts.csv =="
cat datos/alerts.csv
