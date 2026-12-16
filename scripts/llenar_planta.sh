#!/usr/bin/env sh
# Llena la base del aserradero con flask-db-datafaker usando datafaker/plan.toml.
# Uso (desde la raíz del repo):
#   scripts/llenar_planta.sh            # llena una vez
#   scripts/llenar_planta.sh --stream   # además manda lecturas nuevas cada 5 s
#   scripts/llenar_planta.sh --si-vacia # llena solo si todavía no hay máquinas
# La base sale de PLANTA_DATABASE_URL o de la que usa la app
# (por defecto flask-app/instance/planta.db).
set -eu

STREAM=0
SI_VACIA=0
for arg in "$@"; do
  case "$arg" in
    --stream) STREAM=1 ;;
    --si-vacia) SI_VACIA=1 ;;
    *) echo "Opción desconocida: $arg" >&2; exit 2 ;;
  esac
done

ROOT=$(cd "$(dirname "$0")/.." && pwd)
PLAN="$ROOT/datafaker/plan.toml"

if ! command -v datafaker >/dev/null 2>&1; then
  echo "Falta datafaker. Instálalo con: pipx install 'flask-db-datafaker>=1.2'" >&2
  exit 1
fi

cd "$ROOT/flask-app"
flask --app index planta init
DATAFAKER_URL=${PLANTA_DATABASE_URL:-$(flask --app index planta url)}
export DATAFAKER_URL

if [ "$SI_VACIA" = 1 ] && [ "$(flask --app index planta contar | tail -n 1)" != "0" ]; then
  echo "La base del aserradero ya tiene datos; no se vuelve a llenar."
else
  for tabla in lineas maquinas lecturas produccion alarmas; do
    datafaker fill "$tabla" --plan "$PLAN"
  done
fi

if [ "$STREAM" = 1 ]; then
  echo "Mandando 12 lecturas cada 5 segundos. Ctrl+C para parar."
  datafaker stream lecturas -n 12 -i 5 --plan "$PLAN"
fi
