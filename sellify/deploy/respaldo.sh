#!/usr/bin/env bash
# Respaldo diario de la base de Sellify. Lo ejecuta sellify-respaldo.service.
# Conserva 14 días. Formato custom de pg_dump: se restaura con pg_restore.
set -euo pipefail

DESTINO=/var/backups/sellify
DIAS=14

# SELLIFY_DATABASE_URL viene del EnvironmentFile; pg_dump no entiende "+asyncpg".
URL="${SELLIFY_DATABASE_URL/postgresql+asyncpg:/postgresql:}"
ARCHIVO="$DESTINO/sellify-$(date +%Y%m%d-%H%M).dump"

pg_dump --format=custom --no-owner --dbname="$URL" --file="$ARCHIVO.tmp"
mv "$ARCHIVO.tmp" "$ARCHIVO"
find "$DESTINO" -name 'sellify-*.dump' -mtime +"$DIAS" -delete
echo "Respaldo listo: $ARCHIVO ($(du -h "$ARCHIVO" | cut -f1))"
