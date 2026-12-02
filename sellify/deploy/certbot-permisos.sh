#!/bin/sh
# /etc/letsencrypt/renewal-hooks/deploy/sellify-permisos.sh
# Los subdominios de negocio cargan el certificado con una variable
# ($ssl_server_name), así que lo lee el worker de Nginx (www-data) en cada
# handshake, no el master (root). Sin esto: "permission denied" y TLS falla.
# Certbot lo ejecuta tras cada emisión o renovación.
set -e
for d in /etc/letsencrypt/live /etc/letsencrypt/archive; do
  chgrp www-data "$d"
  chmod 0750 "$d"
done
find /etc/letsencrypt/archive -name 'privkey*.pem' -exec chgrp www-data {} + -exec chmod 0640 {} +
systemctl reload nginx
