# Sellify — Plan Técnico

> **Marca pública: Sellito** (cambiada el 2026-12-01; "Sellify" chocaba con otras marcas). "Sellify" se
> conserva solo como nombre interno: repo, usuario y servicios del VPS, base de datos, variables `SELLIFY_*` y cookies.
> El dominio `sellos.plicdreft.com` no cambia.

> **Documentos del proyecto (solo hay 3):**
> - **`SELLiFY_PLAN.md`** (este): plan técnico, decisiones, paquetes y fases.
> - **[`SELLITO_HATCHWAY.md`](SELLITO_HATCHWAY.md)**: todo lo que se le ha pasado al agente de Hatchway, con el contrato de la API de admin vigente.
> - **[`SELLITO_PAQUETE_INTERMEDIO.md`](SELLITO_PAQUETE_INTERMEDIO.md)**: qué incluye el paquete Pro de $400 (contrato v1.4) e ideas sin fecha.
>
> La guía operativa del VPS sigue en `sellify/deploy/FASE0_VPS.md`.

> **Tarjetas de lealtad digitales con QR para negocios locales**
> SaaS multi-tenant. Sin app, solo web + QR impreso en el mostrador.
> Genera ingreso recurrente desde el primer cliente.

---

## 📋 Información del Proyecto

| Campo | Detalle |
|-------|---------|
| **Nombre** | Sellify |
| **Categoría** | Fullstack · Producto SaaS |
| **Tiempo MVP vendible** | 2–3 semanas |
| **Puerto interno** | `127.0.0.1:8050` (solo Nginx lo ve, nunca público) |
| **URL por negocio** | `https://<slug>.sellos.plicdreft.com` |
| **Landing / ventas** | `https://sellos.plicdreft.com` |
| **Demo pública** | `https://demo.sellos.plicdreft.com` |
| **Stack** | React + TS (Vite, PWA) · FastAPI · PostgreSQL (LISTEN/NOTIFY) · SSE · Nginx |
| **Costo extra de infraestructura** | $0 — mismo VPS, mismo dominio, certificados Let's Encrypt |
| **Estado** | 🔥 Prioritario — objetivo: vender lo antes posible |

---

## ✅ Decisiones tomadas (diciembre 2026)

| Tema | Decisión | Motivo |
|------|----------|--------|
| Frontend | **React + TypeScript** (scaffold Vite existente) | Una sola app para cliente y panel; el panel se carga con lazy-loading para que la página pública siga ligera |
| Verificación de identidad | **PIN de 4 dígitos** | Sin PIN, cualquiera que escriba un teléfono ajeno ve su QR y canjea su premio. Costo $0 (OTP por SMS/WhatsApp cuesta por mensaje) |
| Tiempo real | **SSE + Postgres LISTEN/NOTIFY** | Cero consultas a la BD mientras nadie da sellos; no compite con Hatchway |
| Base de datos | **Mismo cluster Postgres que Hatchway**, BD y usuario propios con `CONNECTION LIMIT` | Sin costo extra, aislado por límites |
| URLs | **Subdominio por negocio** bajo `*.sellos.plicdreft.com` | Cookies, PWA y Service Worker aislados por negocio; no choca con portafolio ni Hatchway |
| Certificados | **Un certificado Let's Encrypt (HTTP-01) por negocio**, generado por el CLI de alta | El DNS está en Namecheap y su API no está disponible sin saldo; HTTP-01 no la necesita y se renueva solo |
| Dominio propio | Se pospone | Sin presupuesto ahora; migrar después es solo cambiar Nginx |
| Cobro | **Manual** (transferencia/efectivo) + campo `pagado_hasta` | Cero integración, cero comisiones |
| Alta de negocios | **Script CLI** (super admin web en Fase 2) | Ahorra días de desarrollo antes de poder vender |
| Canje | **Se conservan los sellos sobrantes** (12 sellos, meta 10 → quedan 2) | Más justo, evita discusiones en mostrador |
| Datos personales (LFPDPPP) | **Cada negocio es el responsable**; Sellify es encargado | Modelo estándar SaaS; menos carga legal para Sellify |
| Reglas MVP | Roles **dueño / cajero**, **buscar cliente por teléfono**, **negocio demo público** | Operación real de mostrador + herramienta de venta |

---

## 🎯 Problema que resuelve

Las tarjetas de lealtad físicas se pierden, se mojan, el cliente nunca las trae. Las plataformas grandes (Stamp Me, Yollty, Loyverse) son caras o demasiado complejas para una cafetería, barbería o tienda local en México.

**Sellify ofrece:** tarjeta de sellos digital sin que el cliente instale nada, personalizada con los colores y logo del negocio, administrada desde el celular del tendero, desplegada con un QR impreso en el mostrador.

---

## 👥 Roles y flujos

### Cliente final

```
1. Escanea el QR del mostrador → https://<slug>.sellos.plicdreft.com
2. Ve la página del negocio (tema personalizado)
3. Estado A — teléfono: escribe su número
      → Si existe: Estado A2 — pide su PIN de 4 dígitos
      → Si no: pasa al registro
4. Estado B — registro: nombre + PIN de 4 dígitos (x2) + acepta aviso de privacidad
5. Estado C — tarjeta: ve sus sellos, QR personal, aviso de premio
      → Cookie HttpOnly de 1 año (por subdominio) → próxima vez entra directo
      → Puede instalar como PWA (ícono y nombre del negocio)
6. Al llegar a la meta: aviso de premio disponible
```

- La página nunca recarga: máquina de estados en React.
- PIN: 5 intentos fallidos → bloqueo de 15 min para ese teléfono.
- ¿Olvidó el PIN? El dueño o el cajero lo reinician desde el panel tras verificar al cliente en persona y le dictan un PIN temporal. Al entrar con él, la tarjeta le pide crear uno propio (`clientes.pin_temporal`, `POST /api/cambiar-pin`). No hay recuperación por correo ni SMS: no se pide correo y los SMS cuestan.

### Cajero (usuario del negocio)

```
1. Login en https://<slug>.sellos.plicdreft.com/panel
2. Escanea el QR del cliente con la cámara
   (o busca por teléfono si el cliente no trae celular / sin batería)
3. Ve nombre del cliente y sellos actuales (confirmación visual de identidad)
4. Opciones:
      → +1 sello (un tap; bloqueado si no pasó el tiempo mínimo)
      → Canjear premio (resta meta_sellos; los sobrantes se conservan)
5. La tarjeta del cliente se actualiza en vivo (SSE)
```

### Dueño del negocio

Todo lo del cajero, más:

```
→ Métricas: clientes nuevos hoy, sellos dados, canjes
→ Alta/baja de cajeros
→ Resetear PIN de un cliente
→ Aviso de vencimiento de pago (5 días antes)
```

### Super admin (tú) — CLI en el MVP

```
sellify crear-negocio   → negocio + usuario dueño + certificado + QR imprimible
sellify marcar-pago     → actualiza pagado_hasta
sellify desactivar      → apaga el negocio
sellify listar          → negocios, plan, estado de pago
```

---

## 🗄️ Modelo de Datos

> Orden de creación corregido: `usuarios_tendero` antes de `movimientos`.
> Todas las fechas en `TIMESTAMPTZ`; los reportes "de hoy" se calculan en `America/Mexico_City`.

```sql
CREATE TABLE negocios (
    id                  SERIAL PRIMARY KEY,
    slug                TEXT UNIQUE NOT NULL
                        CHECK (slug ~ '^[a-z0-9]([a-z0-9-]{0,40}[a-z0-9])?$'),
    nombre              TEXT NOT NULL,
    plan                TEXT NOT NULL DEFAULT 'basico'
                        CHECK (plan IN ('basico','pro')),
    activo              BOOLEAN NOT NULL DEFAULT true,
    pagado_hasta        DATE,                          -- cobro manual
    meta_sellos         INT NOT NULL DEFAULT 10 CHECK (meta_sellos BETWEEN 1 AND 50),
    premio              TEXT NOT NULL,                 -- "1 café gratis"
    horas_entre_sellos  INT NOT NULL DEFAULT 4,        -- antifraude
    tema                JSONB NOT NULL DEFAULT '{}',   -- solo apariencia (ver abajo)
    datos_legales       JSONB NOT NULL DEFAULT '{}',   -- responsable, domicilio, contacto (aviso de privacidad)
    es_demo             BOOLEAN NOT NULL DEFAULT false,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE usuarios_tendero (
    id              SERIAL PRIMARY KEY,
    negocio_id      INT NOT NULL REFERENCES negocios(id),
    email           TEXT NOT NULL,
    password_hash   TEXT NOT NULL,                     -- argon2
    rol             TEXT NOT NULL CHECK (rol IN ('dueno','cajero')),
    activo          BOOLEAN NOT NULL DEFAULT true,
    debe_cambiar_password BOOLEAN NOT NULL DEFAULT true, -- contraseña inicial del CLI
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (negocio_id, email)
);

CREATE TABLE clientes (
    id                    SERIAL PRIMARY KEY,
    negocio_id            INT NOT NULL REFERENCES negocios(id),
    telefono              TEXT NOT NULL,               -- normalizado E.164: +52XXXXXXXXXX
    nombre                TEXT NOT NULL,
    pin_hash              TEXT NOT NULL,
    pin_intentos          INT NOT NULL DEFAULT 0,
    pin_bloqueado_hasta   TIMESTAMPTZ,
    privacidad_aceptada_at TIMESTAMPTZ NOT NULL,       -- evidencia de consentimiento
    created_at            TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (negocio_id, telefono)
);

CREATE TABLE tarjetas (
    id              SERIAL PRIMARY KEY,
    cliente_id      INT NOT NULL UNIQUE REFERENCES clientes(id) ON DELETE CASCADE,
    negocio_id      INT NOT NULL REFERENCES negocios(id),
    token           TEXT UNIQUE NOT NULL,              -- secrets.token_urlsafe(24); va en el QR
    sellos          INT NOT NULL DEFAULT 0 CHECK (sellos >= 0),
    canjes_total    INT NOT NULL DEFAULT 0,
    ultimo_sello_at TIMESTAMPTZ,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE movimientos (
    id          SERIAL PRIMARY KEY,
    tarjeta_id  INT NOT NULL REFERENCES tarjetas(id) ON DELETE CASCADE,
    negocio_id  INT NOT NULL REFERENCES negocios(id),   -- para métricas sin JOIN
    tipo        TEXT NOT NULL CHECK (tipo IN ('sello','canje','reset_pin','ajuste')),
    cantidad    INT NOT NULL,                            -- +1 sello, -meta en canje
    tendero_id  INT REFERENCES usuarios_tendero(id),
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX ON movimientos (negocio_id, created_at);
```

### Operaciones atómicas (evitan doble-tap y condiciones de carrera)

```sql
-- +1 sello: solo si pasó el tiempo mínimo
UPDATE tarjetas t SET sellos = sellos + 1, ultimo_sello_at = NOW()
FROM negocios n
WHERE t.token = :token AND n.id = t.negocio_id AND n.id = :negocio_id
  AND (t.ultimo_sello_at IS NULL
       OR t.ultimo_sello_at < NOW() - make_interval(hours => n.horas_entre_sellos))
RETURNING t.*;

-- Canje: resta la meta, conserva sobrantes
UPDATE tarjetas t SET sellos = sellos - n.meta_sellos, canjes_total = canjes_total + 1
FROM negocios n
WHERE t.token = :token AND n.id = t.negocio_id AND n.id = :negocio_id
  AND t.sellos >= n.meta_sellos
RETURNING t.*;

-- En la misma transacción (se entrega al hacer COMMIT):
SELECT pg_notify('sellify_tarjeta', :tarjeta_id::text);
```

---

## 🔒 Seguridad y antifraude

| Riesgo | Solución |
|--------|----------|
| Alguien escribe el teléfono de otro y canjea su premio | PIN de 4 dígitos (hash argon2), 5 intentos → bloqueo 15 min; el cajero ve el nombre antes de canjear |
| Fuerza bruta / enumeración de teléfonos | Rate limit en Nginx (`limit_req`) para `/api/identificar` y `/api/entrar`: ~10 req/min por IP |
| Cliente inventa QR o token | Token aleatorio de 192 bits (`secrets.token_urlsafe(24)`), nunca IDs |
| Cliente se da sellos solo | Solo el panel autenticado suma sellos; el negocio del JWT debe coincidir con el subdominio |
| Varios sellos en una visita / captura de pantalla compartida | `horas_entre_sellos` por negocio + el cajero ve el nombre; el dueño puede regenerar el token |
| Token filtrado en logs o historial | El token del cliente viaja en cookie HttpOnly, no en la URL (solo dentro del QR) |
| Robo de sesión del panel | JWT en cookie HttpOnly + `Secure` + `SameSite=Strict`, expira en 12 h |
| Contraseñas | argon2 (`pwdlib`); contraseña inicial generada por el CLI, el dueño la cambia al entrar |
| Cámara y Service Worker | Requieren HTTPS → certificado por subdominio desde el día 1 |
| Privacidad (LFPDPPP) | Aviso por negocio generado desde plantilla + `datos_legales`; casilla obligatoria; se guarda `privacidad_aceptada_at`; derechos ARCO: el dueño puede eliminar un cliente |

---

## 🖥️ Recursos del VPS (convivencia con portafolio y Hatchway)

**Cómo funciona SSE + NOTIFY:**
1. El cliente abre su tarjeta → el navegador abre `GET /api/sse` y la conexión se queda abierta.
2. Cada proceso uvicorn tiene **una sola** conexión `LISTEN sellify_tarjeta` a Postgres.
3. Al dar un sello, la transacción hace `pg_notify('sellify_tarjeta', id)`.
4. El listener despierta solo la cola de esa tarjeta y le manda el evento al navegador.

**Consumo estimado:** ~20–50 KB de RAM por tarjeta abierta (Python + Nginx). 200 tarjetas abiertas a la vez ≈ 10 MB y casi 0 CPU. Consultas a la BD en reposo: **0**.

**Protecciones obligatorias:**

| Medida | Dónde |
|--------|-------|
| `MemoryMax=300M`, `CPUQuota=50%` | `sellify-api.service` (systemd) |
| `ALTER ROLE sellify CONNECTION LIMIT 10` | Postgres — nunca puede agotar conexiones de Hatchway |
| El endpoint SSE **no** retiene conexión del pool mientras espera | Código: lee la tarjeta, suelta la sesión, luego espera en la cola |
| Heartbeat cada 25 s (`: ping`) | Código SSE |
| Cierre del servidor a los 5 min; el navegador cierra el SSE al ocultar la pestaña (`visibilitychange`) | Código SSE + frontend |
| `proxy_buffering off`, `proxy_read_timeout 360s` en `/api/sse` | Nginx |
| `limit_conn` 5 conexiones SSE por IP | Nginx |
| 2 workers de uvicorn | systemd `ExecStart` |

---

## 🌐 DNS, Nginx y certificados

**DNS (Namecheap, una sola vez):**

| Tipo | Host | Valor |
|------|------|-------|
| A | `sellos` | `134.199.230.2` |
| A | `*.sellos` | `134.199.230.2` |

**Certificados:** HTTP-01 con `certbot --webroot`, uno por subdominio. El CLI `crear-negocio` ejecuta:
```
certbot certonly --webroot -w /var/www/letsencrypt -d <slug>.sellos.plicdreft.com
```
Renovación automática con el timer de certbot que ya trae el sistema. Límite de Let's Encrypt: 50 certificados/semana por dominio — de sobra.

**Nginx (un solo `server` para todos los negocios):**
```nginx
server {
    listen 443 ssl;
    http2 on;
    server_name ~^(?<slug>[a-z0-9-]+)\.sellos\.plicdreft\.com$;

    ssl_certificate     /etc/letsencrypt/live/$ssl_server_name/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/$ssl_server_name/privkey.pem;

    root /srv/sellify/frontend/dist;           # build de React
    location / { try_files $uri /index.html; }

    location /api/ {
        proxy_pass http://127.0.0.1:8050;
        proxy_set_header Host $host;           # la API obtiene el negocio del Host
        proxy_set_header X-Forwarded-For $remote_addr;
    }
    location /api/sse {
        proxy_pass http://127.0.0.1:8050;
        proxy_set_header Host $host;
        proxy_buffering off;
        proxy_read_timeout 360s;
        limit_conn sse_por_ip 5;
    }
    location = /manifest.webmanifest { proxy_pass http://127.0.0.1:8050/api/manifest; proxy_set_header Host $host; }
    location /logos/ { alias /srv/sellify/logos/; expires 30d; }
}
```
> Los subdominios que no existen en la BD responden 404 desde la API. Un subdominio sin certificado todavía falla en TLS: por eso el CLI genera el certificado antes de entregar el QR.

**Migración futura a dominio propio:** nuevo `server_name` + certificados; el código no cambia.

---

## 🎨 Personalización multi-tenant

`negocios.tema` (JSONB) guarda **solo apariencia**; las reglas (meta, premio, horas) son columnas:

```json
{
  "logo_url": "/logos/cafeteria-lupita.webp",
  "color_primario": "#6B3A2A",
  "color_secundario": "#F5E6D3",
  "color_texto": "#2C1810",
  "icono_sello": "☕",
  "texto_bienvenida": "¡Acumula tus sellos y gana tu café!"
}
```

- Validado con Pydantic (colores hex, contraste mínimo WCAG AA entre texto y fondo).
- React aplica el tema con variables CSS en `:root`.
- `manifest.webmanifest` dinámico por subdominio (nombre, `theme_color`, íconos 192/512 generados del logo con Pillow).
- Logos: subida → Pillow → WebP; Nginx los sirve estáticos.

---

## 📡 Endpoints de la API

> El negocio **siempre** se toma del header `Host` (`<slug>.sellos.plicdreft.com`), nunca de la URL ni del body.

### Públicos (cliente final)

```
GET  /api/tema                → apariencia + meta + premio + nombre
POST /api/identificar         → { telefono } → { existe: bool }               [rate limit]
POST /api/registrar           → { telefono, nombre, pin, acepta_privacidad } → cookie
POST /api/entrar              → { telefono, pin } → cookie                    [rate limit + bloqueo]
GET  /api/tarjeta             → estado de la tarjeta (por cookie)
GET  /api/sse                 → Server-Sent Events (por cookie)
POST /api/salir               → borra cookie
GET  /api/manifest            → manifest PWA del negocio
GET  /api/privacidad          → aviso de privacidad del negocio
```

### Panel (cookie JWT; `rol` = cajero | dueño)

```
POST   /api/auth/login                → { email, password } → cookie JWT
POST   /api/auth/logout
POST   /api/auth/cambiar-password
GET    /api/panel/tarjeta/{token}     → cliente + sellos (tras escanear)
GET    /api/panel/buscar?telefono=    → cliente + tarjeta (sin celular / sin batería)
POST   /api/panel/sello/{token}       → +1 sello (409 si no pasó el tiempo mínimo)
POST   /api/panel/canjear/{token}     → canje (409 si no llega a la meta)
GET    /api/panel/estado              → plan, pagado_hasta, aviso de vencimiento
# Solo dueño
GET    /api/panel/metricas            → hoy: clientes nuevos, sellos, canjes
GET    /api/panel/usuarios            → cajeros
POST   /api/panel/usuarios            → alta de cajero
DELETE /api/panel/usuarios/{id}       → baja (desactiva)
POST   /api/panel/clientes/{id}/reset-pin   → dueño o cajero; el cliente debe crear su PIN al entrar
POST   /api/panel/tarjeta/{token}/regenerar
DELETE /api/panel/clientes/{id}       → derecho de cancelación (ARCO)
```

### Super admin → CLI (`python -m app.cli ...`) en el MVP; endpoints web en Fase 2.

---

## 💳 Cobro manual

- `negocios.pagado_hasta` se actualiza con `sellify marcar-pago --slug X --hasta 2027-01-31`.
- 5 días antes del vencimiento: aviso visible en el panel del dueño.
- 7 días después de vencido (gracia): tarea diaria (systemd timer) pone `activo = false`.
- Negocio inactivo: la página pública muestra "Programa temporalmente no disponible" y **los sellos no se pierden**; al pagar se reactiva tal cual.

---

## 🧪 Negocio demo (herramienta de venta)

- `demo.sellos.plicdreft.com` con tema de cafetería de ejemplo (`es_demo = true`).
- En la landing se muestran credenciales de un cajero demo para probar el panel.
- Tarea diaria (03:00) que borra clientes, tarjetas y movimientos del demo.
- En el demo, `horas_entre_sellos = 0` para poder enseñar el flujo completo en una visita.

---

## 💾 Respaldos y monitoreo

- `pg_dump sellify` diario (systemd timer) → `/var/backups/sellify/`, retención 14 días.
- Copia fuera del VPS (pendiente decidir destino gratuito).
- `GET /api/salud` para verificar que la API y la BD responden.
- Logs vía `journalctl -u sellify-api`.

---

## 📁 Estructura del Proyecto

```
sellify/
├── backend/
│   ├── app/
│   │   ├── models/           # negocio, usuario_tendero, cliente, tarjeta, movimiento
│   │   ├── routers/
│   │   │   ├── publico.py    # cliente final
│   │   │   ├── auth.py       # login / logout / cambiar password
│   │   │   ├── panel.py      # cajero + dueño
│   │   │   └── sse.py        # SSE + listener LISTEN/NOTIFY
│   │   ├── services/
│   │   │   ├── sellos.py     # sello y canje atómicos + notify
│   │   │   ├── tenant.py     # resolver negocio desde Host
│   │   │   ├── temas.py      # validación de tema y contraste
│   │   │   ├── logos.py      # Pillow → WebP + íconos PWA
│   │   │   └── privacidad.py # aviso de privacidad desde plantilla
│   │   ├── core/             # config, security (JWT, argon2), database (async)
│   │   ├── cli.py            # crear-negocio, marcar-pago, desactivar, listar, reset-demo
│   │   └── main.py
│   ├── alembic/
│   ├── tests/
│   └── requirements.txt
│
├── frontend/                 # (mover aquí el scaffold Vite + React actual)
│   ├── src/
│   │   ├── publico/          # estados: teléfono → PIN / registro → tarjeta
│   │   ├── panel/            # login, escáner, búsqueda, métricas (lazy-loaded)
│   │   └── landing/          # sellos.plicdreft.com
│   └── vite.config.ts        # + vite-plugin-pwa
│
├── deploy/
│   ├── nginx/sellify.conf
│   ├── systemd/sellify-api.service
│   ├── systemd/sellify-tareas.{service,timer}   # vencimientos, reset demo, backup
│   └── plantillas/qr-mostrador.html             # cartel imprimible
│
└── README.md
```

> Limpieza: el `package.json` / `node_modules` en la raíz de `lealtadProgram/` (solo trae `vite`) sobra y se puede borrar.

---

## 🛠️ Stack Completo

| Tecnología | Propósito |
|-----------|-----------|
| **FastAPI** + uvicorn | API + SSE |
| **PostgreSQL** (cluster existente) | BD `sellify` + LISTEN/NOTIFY |
| **SQLAlchemy 2 async + asyncpg + Alembic** | ORM, conexión LISTEN, migraciones |
| **PyJWT** | Tokens del panel (python-jose está sin mantenimiento) |
| **pwdlib[argon2]** | Hash de contraseñas y PINs |
| **Pillow** + **qrcode** | Logos WebP, íconos PWA, QR del mostrador |
| **React 19 + TypeScript + Vite** | Frontend público, panel y landing |
| **vite-plugin-pwa** | Service Worker |
| **qr-scanner** (nimiq) | Escaneo con cámara en el panel |
| **Nginx** + **certbot** | Proxy, estáticos, TLS por subdominio |
| **systemd** | Servicio, límites de recursos, tareas programadas |

---

## 💰 Modelo de Venta

Paquetes tal como se le explicaron al vendedor (2026-12-04). Detalle y estado en
[`SELLITO_PAQUETE_INTERMEDIO.md`](SELLITO_PAQUETE_INTERMEDIO.md).

| Plan | Mensualidad | Incluye |
|------|:-----------:|---------|
| **Básico** | $300/mes | Página con los colores del negocio, **logo**, **mensaje de bienvenida**, **6 estilos de tarjeta**, panel para escanear, tarjeta digital con **sello predefinido**, **un premio** (la meta), QR impreso, ícono de la app con su logo |
| **Pro** | $400/mes | Todo lo básico + **premios intermedios**, **doble sello** en días elegidos, **sello personalizado** (imagen PNG), **métricas del negocio** y **tarjeta en español e inglés** |

**Instalación:** no se cobra (decisión del 2026-12-04). La landing lo dice: "Sin costo de instalación y sin contrato forzoso".

**Proyección conservadora:**
- 5 negocios básicos = $1,500/mes recurrente
- 10 negocios mixtos (6 básicos y 4 Pro) = $3,400/mes recurrente
- El VPS actual soporta holgadamente decenas de negocios con los límites descritos

---

## 🗺️ Fases de Desarrollo

### Fase 0 — Infraestructura (día 1)
- [x] Reorganizar repo: `backend/`, `frontend/` (mover scaffold), `deploy/`
- [x] Backend base: config, BD async, modelos, migración inicial, tests del esquema
- [x] Archivos de despliegue: SQL de rol/BD, systemd con límites, Nginx, guía `sellify/deploy/FASE0_VPS.md`
- [x] Registros DNS `sellos` y `*.sellos` en Namecheap
- [x] BD `sellify` + rol con `CONNECTION LIMIT 10` en el VPS
- [x] Servicio `sellify-api` corriendo en el VPS
- [x] Certificado para `sellos.plicdreft.com` y `demo.sellos.plicdreft.com`

### Fase 1 — MVP vendible (2–3 semanas)
- [x] Modelos + migraciones Alembic
- [x] Resolución de negocio por `Host`
- [x] Endpoints públicos con PIN, cookie y rate limit
- [x] Auth panel (dueño / cajero) con cookie JWT
- [x] Sello y canje atómicos + antifraude por horas
- [x] SSE + LISTEN/NOTIFY con heartbeat y cierre
- [x] Frontend público: teléfono → PIN / registro → tarjeta (con QR)
- [x] Panel: escáner QR, búsqueda por teléfono, sello, canje
- [x] Aviso de privacidad desde plantilla
- [x] CLI: crear-negocio (con certbot y QR imprimible), marcar-pago, desactivar, listar
- [x] Negocio demo + reset diario
- [x] Landing de ventas con botón de WhatsApp
- [x] systemd con límites, Nginx, backup diario
- [x] Tests de sello/canje/PIN/aislamiento entre negocios
- [x] Desplegar en el VPS y probar en celulares reales (demo en vivo verificado el 2026-12-01)
- [ ] Número de WhatsApp en `frontend/.env.production`
- [ ] Primer negocio real

### Fase 2 — Autogestión (1–2 semanas)
- [x] (adelantado a Fase 1) Métricas del día y reset de PIN para el dueño
- [ ] Panel del dueño: cajeros, regenerar token, borrar cliente
- [x] Subida de logo (API de admin v1.3: valida, WebP, íconos de la app); el botón va en Hatchway
- [x] **Paquete Pro (v1.4, falta desplegar):** restricción por plan; premios intermedios, doble sello por día, sello con imagen propia (PNG) y métricas solo en Pro; el emoji del sello es de todos los planes desde v1.8 (ver SELLITO_PAQUETE_INTERMEDIO.md)
- [ ] Extras aprobados sin fecha: formas del sello y fondos (incl. imagen propia)
- [x] Manifest PWA dinámico con íconos del logo (+ apple-touch-icon)
- [x] Super admin: API de admin (`/api/admin/v1`) + cola de certificados; la interfaz es Hatchway (ver SELLITO_HATCHWAY.md)
- [x] Desplegar la API de admin en el VPS (FASE0_VPS.md, sección 10)

### Fase 3 — Ideas sin fecha (no hay tercer paquete; ver SELLITO_PAQUETE_INTERMEDIO.md, sección 4)
- [ ] Más promociones: doble sello por horario, sello de bienvenida, premio de cumpleaños
- [ ] Métricas avanzadas: últimos 30 días, nuevos vs. recurrentes, horas pico, premios por tipo, clientes inactivos
- [ ] Exportar CSV de clientes

### Fase 4 — Escala (cuando haya demanda/presupuesto)
- [ ] Dominio propio de Sellify y dominio propio por negocio
- [ ] Google Wallet (y Apple Wallet si hay demanda)
- [ ] Notificaciones WhatsApp al llegar al premio
- [ ] Caducidad de sellos por inactividad (configurable)

---

## ❓ Pendientes por definir

- [ ] Destino gratuito para la copia de respaldos fuera del VPS
- [x] Varios premios por negocio (escalera: intermedios sin descontar sellos + meta), hasta 5
- [ ] Texto base del aviso de privacidad (revisar con alguien de confianza)

---

## 📞 Contacto

**Desarrollador:** José Francisco Pérez Romero (Cisco)
**Email:** plicdreft@gmail.com
**Portafolio:** plicdreft.com

---

**Proyecto:** Sellify
**Versión:** 1.1.0 — Plan técnico revisado
**Fecha:** Diciembre 2026
**Estado:** 🔥 Prioritario — Fase 1 lista en local; falta desplegar (pasos del VPS)
