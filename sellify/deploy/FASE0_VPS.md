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

## 2. Usuario del sistema y carpetas

```bash
sudo useradd --system --home /srv/sellify --shell /usr/sbin/nologin sellify
sudo mkdir -p /srv/sellify/logos /var/www/letsencrypt /var/backups/sellify
sudo chown -R sellify:sellify /srv/sellify /var/backups/sellify
```

## 3. Base de datos (mismo Postgres que Hatchway, aislada)

```bash
PASS=$(openssl rand -base64 32 | tr -d '/+=')
echo "$PASS"   # guárdala, va en el .env del paso 4
sudo -u postgres psql -v pass="'$PASS'" -f deploy/sql/01_crear_bd.sql
```

El script crea el rol `sellify` con `CONNECTION LIMIT 10`, timeouts de seguridad,
y una base a la que ningún otro rol puede conectarse.

## 4. Código y entorno

```bash
# Copiar el repo a /srv/sellify (git clone o rsync) y luego:
cd /srv/sellify/backend
sudo -u sellify cp .env.example .env
sudo -u sellify nano .env          # DATABASE_URL con la contraseña del paso 3,
                                   # JWT_SECRET con: openssl rand -hex 32
sudo chmod 600 .env
sudo -u sellify uv sync --no-dev   # requiere uv; si no está: curl -LsSf https://astral.sh/uv/install.sh | sh
sudo -u sellify .venv/bin/alembic upgrade head
```

## 5. Servicio con límites de recursos

```bash
sudo cp deploy/systemd/sellify-api.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now sellify-api
curl -s http://127.0.0.1:8050/api/salud     # → {"estado":"ok"}
systemctl show sellify-api -p MemoryMax -p CPUQuotaPerSecUSec
```

## 6. Nginx y certificados

Primero solo HTTP, para poder emitir los certificados:

```bash
sudo cp deploy/nginx/sellify-zonas.conf /etc/nginx/conf.d/
sudo cp deploy/nginx/sellify-http.conf deploy/nginx/sellify.conf /etc/nginx/sites-available/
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

```bash
cd /srv/sellify/frontend
# Poner tu número en .env.production: VITE_WHATSAPP=52XXXXXXXXXX
npm ci && npm run build          # genera dist/, que Nginx sirve directamente
```

## 8. Tareas diarias y respaldo

```bash
sudo cp deploy/systemd/sellify-tareas.{service,timer} deploy/systemd/sellify-respaldo.{service,timer} /etc/systemd/system/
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

Otros comandos: `listar`, `marcar-pago --slug X --hasta AAAA-MM-DD`, `crear-usuario`, `reset-password`, `cartel`.

## Checklist

- [ ] Registros DNS `sellos` y `*.sellos` resuelven a 134.199.230.2
- [ ] `sudo -u postgres psql -c "\du sellify"` muestra `10 connections`
- [ ] `curl http://127.0.0.1:8050/api/salud` → ok
- [ ] `https://sellos.plicdreft.com` responde con candado válido
- [ ] `https://demo.sellos.plicdreft.com` muestra la tarjeta y el panel da sellos en vivo
- [ ] `systemctl list-timers | grep sellify` muestra los dos timers
- [ ] Portafolio y Hatchway siguen respondiendo igual que antes
