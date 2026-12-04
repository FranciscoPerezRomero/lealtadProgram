#!/usr/bin/env bash
# Se corre EN EL VPS con sudo, después de deploy/subir.sh.
# Copia ~/sellify-stage a /srv/sellify sin tocar .env ni .venv, instala
# dependencias, aplica migraciones y reinicia el servicio (si ya existe).
# Instala también la cola de certificados (script root + unidades systemd).
# No toca Nginx ni Postgres.
set -euo pipefail

[[ $EUID -eq 0 ]] || { echo "Córrelo con sudo"; exit 1; }
id sellify >/dev/null 2>&1 || { echo "No existe el usuario 'sellify': este script se corre EN EL VPS, no en tu máquina."; exit 1; }
STAGE="$(cd "$(dirname "$0")/.." && pwd)"
APP=/srv/sellify

rsync -a --delete \
  --exclude '.env' --exclude '.venv/' --exclude 'logos/' --exclude 'carteles/' \
  --exclude 'certificados/' --exclude '.cache/' \
  "$STAGE/" "$APP/"
# certificados/estado y certificados/log son de root a propósito: no tocarlos.
find "$APP" -path "$APP/certificados" -prune -o -exec chown sellify:sellify {} +
chmod +x "$APP/deploy/respaldo.sh"

# Cola de certificados: el script que corre como root vive fuera de /srv/sellify
# (que es del usuario sellify) para que ese usuario no pueda modificarlo.
install -o root -g root -m 0755 "$APP/deploy/certificados.sh" /usr/local/sbin/sellify-certificados
install -d -o root -g sellify -m 0750 "$APP/certificados"
install -d -o sellify -g sellify -m 0750 "$APP/certificados/pendientes"
install -d -o root -g sellify -m 0750 "$APP/certificados/estado"
# Logos: los escribe la API (sellify) y los lee Nginx (www-data) → 0755 / archivos 0644.
install -d -o sellify -g sellify -m 0755 "$APP/logos"
install -o root -g root -m 0644 "$APP"/deploy/systemd/sellify-certificados.{path,service} /etc/systemd/system/
install -o root -g root -m 0644 "$APP/deploy/systemd/sellify-api.service" /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now sellify-certificados.path >/dev/null
/usr/local/sbin/sellify-certificados >/dev/null   # marca como listos los certificados existentes

cd "$APP/backend"
if [[ ! -f .env ]]; then
  echo "Falta $APP/backend/.env (ver FASE0_VPS.md, paso 4). Lo demás quedó copiado."
  exit 1
fi
chmod 600 .env

# uv usa el Python 3.13 del sistema; no descarga intérpretes.
sudo -u sellify env UV_PYTHON_DOWNLOADS=never UV_CACHE_DIR="$APP/.cache/uv" \
  uv sync --no-dev --frozen
sudo -u sellify .venv/bin/alembic upgrade head

if [[ -f /etc/systemd/system/sellify-api.service ]]; then
  systemctl restart sellify-api
  # La API tarda ~6 s en arrancar en el VPS: esperar hasta 30 s.
  for _ in $(seq 30); do
    curl -fsS http://127.0.0.1:8050/api/salud 2>/dev/null && { echo; break; }
    sleep 1
  done || true
  systemctl is-active --quiet sellify-api || { echo "✗ sellify-api no arrancó: journalctl -u sellify-api -n 30"; exit 1; }
fi
echo "Instalación lista."
