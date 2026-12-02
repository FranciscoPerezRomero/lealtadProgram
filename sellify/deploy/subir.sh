#!/usr/bin/env bash
# Se corre EN TU MÁQUINA. Compila el frontend aquí (el VPS tiene 1 GB de RAM y
# un build de Vite puede pasar de 400 MB) y copia todo a ~/sellify-stage del VPS.
# Uso: deploy/subir.sh usuario@134.199.230.2
# Después, en el VPS: sudo bash ~/sellify-stage/deploy/instalar.sh
set -euo pipefail

DESTINO="${1:?Uso: deploy/subir.sh usuario@host}"
RAIZ="$(cd "$(dirname "$0")/.." && pwd)"

echo "→ Compilando frontend…"
(cd "$RAIZ/frontend" && npm ci --silent && npm run build)

echo "→ Copiando a $DESTINO:~/sellify-stage …"
rsync -az --delete \
  --exclude '.venv/' --exclude 'node_modules/' --exclude '__pycache__/' \
  --exclude '.pytest_cache/' --exclude '.env' --exclude 'frontend/src/' \
  "$RAIZ/" "$DESTINO:sellify-stage/"

echo "Listo. En el VPS: sudo bash ~/sellify-stage/deploy/instalar.sh"
