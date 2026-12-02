#!/usr/bin/env bash
# Emite los certificados HTTPS que pidió la API de admin (cola en archivos).
# Se instala en /usr/local/sbin/sellify-certificados (root:root 0755) y lo
# dispara sellify-certificados.path cuando aparece un archivo en pendientes/.
#
# Seguridad: corre como root, pero solo usa NOMBRES de archivo (no su contenido)
# y solo si cumplen la regex del slug. estado/ y log/ son de root: el usuario
# sellify no puede plantar symlinks ahí.
set -euo pipefail

COLA=/srv/sellify/certificados
DOMINIO=sellos.plicdreft.com
WEBROOT=/var/www/letsencrypt
RE='^[a-z0-9]([a-z0-9-]{0,40}[a-z0-9])?$'

install -d -o sellify -g sellify -m 0750 "$COLA/pendientes"
install -d -o root -g sellify -m 0750 "$COLA/estado"
install -d -o root -g root -m 0700 "$COLA/log"

escribir() {  # escribir <slug> <listo|error>
  local tmp
  tmp=$(mktemp "$COLA/estado/.tmp.XXXXXX")
  echo "$2" >"$tmp"
  chmod 0644 "$tmp"
  mv -f "$tmp" "$COLA/estado/$1"
}

shopt -s nullglob
for f in "$COLA"/pendientes/*; do
  slug=$(basename -- "$f")
  rm -f -- "$f"
  [[ $slug =~ $RE ]] || { echo "ignorado: nombre inválido"; continue; }
  host="$slug.$DOMINIO"
  echo "→ $host"
  if certbot certonly --webroot -w "$WEBROOT" -d "$host" \
       --non-interactive --agree-tos --keep-until-expiring >"$COLA/log/$slug.log" 2>&1; then
    escribir "$slug" listo
    echo "✓ $host"
  else
    escribir "$slug" error
    echo "✗ $host (ver $COLA/log/$slug.log)"
  fi
done

# Marca como listos los certificados que ya existen (p. ej. los emitidos a mano
# antes de la API de admin, como demo). Lee nombres de carpetas de root.
for d in /etc/letsencrypt/live/*."$DOMINIO"; do
  slug=$(basename -- "$d")
  slug=${slug%."$DOMINIO"}
  [[ $slug =~ $RE ]] && [[ ! -e "$COLA/estado/$slug" ]] && escribir "$slug" listo
done
exit 0
