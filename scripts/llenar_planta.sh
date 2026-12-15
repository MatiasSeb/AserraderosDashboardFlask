#!/usr/bin/env sh
# Llena la base del aserradero con flask-db-datafaker usando datafaker/plan.toml.
# Uso (desde la raíz del repo):
#   scripts/llenar_planta.sh            # llena una vez
#   scripts/llenar_planta.sh --stream   # además manda lecturas nuevas cada 5 s
# La base sale de PLANTA_DATABASE_URL o de la que usa la app
# (por defecto flask-app/instance/planta.db).
set -eu

ROOT=$(cd "$(dirname "$0")/.." && pwd)
PLAN="$ROOT/datafaker/plan.toml"

if ! command -v datafaker >/dev/null 2>&1; then
  echo "Falta datafaker. Instálalo con: pipx install flask-db-datafaker" >&2
  exit 1
fi

cd "$ROOT/flask-app"
flask --app index planta init
DATAFAKER_URL=${PLANTA_DATABASE_URL:-$(flask --app index planta url)}
export DATAFAKER_URL

for tabla in lineas maquinas lecturas produccion alarmas; do
  datafaker fill "$tabla" --plan "$PLAN"
done

if [ "${1:-}" = "--stream" ]; then
  echo "Mandando 12 lecturas cada 5 segundos. Ctrl+C para parar."
  datafaker stream lecturas -n 12 -i 5 --plan "$PLAN"
fi
