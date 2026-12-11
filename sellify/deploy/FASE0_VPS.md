# Fase 0 — Puesta en marcha en el VPS

Pasos manuales, en orden. Todo es gratis: mismo VPS, mismo dominio, Let's Encrypt.
Ninguno de estos pasos toca la configuración del portafolio ni de Hatchway.

## 1. DNS en Namecheap (una sola vez)

Namecheap → Domain List → `plicdreft.com` → **Advanced DNS** → Add New Record:

| Type | Host | Value | TTL |
|------|------|-------|-----|
| A Record | `sellos` | `134.199.230.2` | Automatic |
| A Record | `*.sellos` | `134.199.230.2` | Automatic |

Comprobar (puede tardar unos minutos):
```bash
getent hosts sellos.plicdreft.com prueba.sellos.plicdreft.com
```

## 2. Swap, herramientas, usuario y carpetas

El VPS tiene 1 GB de RAM y ~200 MB libres: sin swap, un pico puede hacer que el
kernel mate a Postgres o a Hatchway. 1 GB de swap en disco es gratis:

```bash
swapon --show                       # si ya hay swap, saltar estas 5 líneas
sudo fallocate -l 1G /swapfile && sudo chmod 600 /swapfile
sudo mkswap /swapfile && sudo swapon /swapfile
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
echo 'vm.swappiness=10' | sudo tee /etc/sysctl.d/99-swappiness.conf && sudo sysctl --system >/dev/null

curl -LsSf https://astral.sh/uv/install.sh | sudo env UV_INSTALL_DIR=/usr/local/bin UV_NO_MODIFY_PATH=1 sh   # uv (no usar el snap: no funciona con home en /srv)
python3 --version                         # debe ser 3.12 o 3.13
sudo useradd --system --home /srv/sellify --shell /usr/sbin/nologin sellify
sudo mkdir -p /srv/sellify/logos /var/www/letsencrypt /var/backups/sellify
sudo chown -R sellify:sellify /srv/sellify /var/backups/sellify
```

## 3. Subir el código (desde tu máquina)

El frontend se compila en tu máquina, no en el VPS (Vite puede usar >400 MB):

```bash
# En tu máquina, dentro de sellify/:
deploy/subir.sh usuario@134.199.230.2
```

Copia todo a `~/sellify-stage` del VPS, sin `.env`, `.venv` ni `node_modules`.

## 4. Base de datos y .env (en el VPS)

```bash
PASS=$(openssl rand -base64 32 | tr -d '/+=')
sudo -u postgres psql -v ON_ERROR_STOP=1 -v pass="'$PASS'" < ~/sellify-stage/deploy/sql/01_crear_bd.sql
sudo mkdir -p /srv/sellify/backend
sudo tee /srv/sellify/backend/.env >/dev/null <<ENV
SELLIFY_DATABASE_URL=postgresql+asyncpg://sellify:$PASS@127.0.0.1:5432/sellify
SELLIFY_JWT_SECRET=$(openssl rand -hex 32)
SELLIFY_DOMINIO_BASE=sellos.plicdreft.com
ENV
sudo chown sellify:sellify /srv/sellify/backend/.env && sudo chmod 600 /srv/sellify/backend/.env
unset PASS
sudo bash ~/sellify-stage/deploy/instalar.sh   # copia a /srv/sellify, uv sync, migraciones
```

Para actualizaciones futuras basta con `subir.sh` + `instalar.sh`.

## 5. Servicio con límites de recursos

```bash
sudo cp /srv/sellify/deploy/systemd/sellify-api.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now sellify-api
curl -s http://127.0.0.1:8050/api/salud     # → {"estado":"ok"}
systemctl show sellify-api -p MemoryMax -p CPUQuotaPerSecUSec
```

## 6. Nginx y certificados

Primero solo HTTP, para poder emitir los certificados:

```bash
sudo cp /srv/sellify/deploy/nginx/sellify-zonas.conf /etc/nginx/conf.d/
sudo cp /srv/sellify/deploy/nginx/sellify-http.conf /srv/sellify/deploy/nginx/sellify.conf /etc/nginx/sites-available/
sudo ln -s /etc/nginx/sites-available/sellify-http.conf /etc/nginx/sites-enabled/
sudo nginx -t && sudo systemctl reload nginx

sudo certbot certonly --webroot -w /var/www/letsencrypt -d sellos.plicdreft.com
sudo certbot certonly --webroot -w /var/www/letsencrypt -d demo.sellos.plicdreft.com

# Ya con certificados, habilitar HTTPS:
sudo ln -s /etc/nginx/sites-available/sellify.conf /etc/nginx/sites-enabled/
sudo nginx -t && sudo systemctl reload nginx
```

La renovación automática la hace el timer de certbot: `systemctl list-timers | grep certbot`.

## 7. Frontend

Ya viene compilado por `subir.sh` (`frontend/dist`). Para el botón de WhatsApp,
poner `VITE_WHATSAPP=52XXXXXXXXXX` en `frontend/.env.production` antes de subir.

## 8. Tareas diarias y respaldo

```bash
sudo cp /srv/sellify/deploy/systemd/sellify-tareas.{service,timer} /srv/sellify/deploy/systemd/sellify-respaldo.{service,timer} /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now sellify-tareas.timer sellify-respaldo.timer
sudo systemctl start sellify-respaldo.service && ls -lh /var/backups/sellify/   # prueba inmediata
```

## 9. Negocio demo y primer cliente

```bash
cd /srv/sellify/backend
sudo -u sellify .venv/bin/python -m app.cli crear-negocio --slug demo --nombre "Café Demo" \
  --premio "1 café americano gratis" --email-dueno <tu-correo> --demo \
  --color-primario "#6B3A2A" --color-secundario "#F5E6D3" --color-texto "#2C1810" --icono "☕"
# (el certificado de demo ya se emitió en el paso 6)

# Para cada negocio real (emite su certificado con --certbot):
sudo -u sellify .venv/bin/python -m app.cli crear-negocio --slug cafeteria-lupita \
  --nombre "Cafetería Lupita" --premio "1 capuchino gratis" --email-dueno dueno@correo.mx \
  --pagado-hasta 2027-01-01 --responsable "Guadalupe ..." --contacto "55 ..." --carteles /srv/sellify/carteles
sudo certbot certonly --webroot -w /var/www/letsencrypt -d cafeteria-lupita.sellos.plicdreft.com --non-interactive
```

**Después de desplegar los estilos de tarjeta (v1.6), una sola vez:** saca los colores de los logos que ya estaban subidos,
para que Hatchway pueda sugerirlos como fondo:
```bash
cd /srv/sellify/backend && sudo -u sellify .venv/bin/python -m app.cli colores-logo
```

Otros comandos: `listar`, `marcar-pago --slug X --hasta AAAA-MM-DD`, `crear-usuario`, `reset-password`, `cartel`.

**Usuarios del panel de un negocio** (dueño y cajeros):
```bash
cd /srv/sellify/backend
sudo -u sellify .venv/bin/python -m app.cli usuarios --slug X                    # quiénes son
sudo -u sellify .venv/bin/python -m app.cli fijar-password --slug X --email Y    # una contraseña elegida
sudo -u sellify .venv/bin/python -m app.cli fijar-password --slug X --todos --rol cajero   # a todos los cajeros
sudo -u sellify .venv/bin/python -m app.cli desactivar-usuario --slug X --email Y         # ya no puede entrar
```
`fijar-password` pide la contraseña sin mostrarla (no queda en el historial) y cierra las sesiones abiertas.
Con `--temporal`, se les pide cambiarla al entrar.

## 10. API de admin para Hatchway (Fase B)

`instalar.sh` ya instala la cola de certificados (script root en `/usr/local/sbin/sellify-certificados`,
`sellify-certificados.path`) y la nueva unidad de `sellify-api`. Falta, **una sola vez**:

```bash
# 1. Token compartido con Hatchway (guárdalo: va también en el .env de Hatchway)
TOKEN=$(openssl rand -hex 32)
echo "SELLIFY_ADMIN_TOKEN=$TOKEN" >> /srv/sellify/backend/.env
systemctl restart sellify-api

# 2. Nginx: bloquear /api/admin desde internet
cp /srv/sellify/deploy/nginx/sellify.conf /etc/nginx/sites-available/sellify.conf
nginx -t && systemctl reload nginx

# 3. Verificar
sleep 6
curl -s -H "Authorization: Bearer $TOKEN" http://127.0.0.1:8050/api/admin/v1/negocios | head -c 300; echo
curl -s -o /dev/null -w '%{http_code}\n' https://demo.sellos.plicdreft.com/api/admin/v1/salud   # 404
systemctl status sellify-certificados.path --no-pager | head -3
```

En Hatchway: `SELLIFY_ADMIN_TOKEN=<el mismo>` y `SELLIFY_ADMIN_URL=http://127.0.0.1:8050/api/admin/v1`.

Si un certificado queda en `error`: `cat /srv/sellify/certificados/log/<slug>.log` (normalmente DNS o
el límite de Let's Encrypt: 5 fallos por hora por dominio).

## Checklist

- [ ] Registros DNS `sellos` y `*.sellos` resuelven a 134.199.230.2
- [ ] `sudo -u postgres psql -c "\du sellify"` muestra `10 connections`
- [ ] `curl http://127.0.0.1:8050/api/salud` → ok
- [ ] `https://sellos.plicdreft.com` responde con candado válido
- [ ] `https://demo.sellos.plicdreft.com` muestra la tarjeta y el panel da sellos en vivo
- [ ] `systemctl list-timers | grep sellify` muestra los dos timers
- [ ] Portafolio y Hatchway siguen respondiendo igual que antes
- [ ] API de admin: responde con token desde el VPS y `404` desde internet
