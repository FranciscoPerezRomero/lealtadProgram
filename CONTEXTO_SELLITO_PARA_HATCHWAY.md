# Contexto: qué existe ya en Sellito (para el agente de Hatchway)

> **Fecha:** 2026-12-03. Estado hasta el commit `8709bf5` en `main` de `~/Projects/lealtadProgram`.
> **Para qué sirve:** saber qué ya está hecho y en producción del lado de Sellito antes de trabajar en la Fase C.
> **Qué leer después:** [`FASE_C.md`](FASE_C.md), con lo que te toca construir, y
> [`PENDIENTES_HATCHWAY.md`](PENDIENTES_HATCHWAY.md). El contrato completo de la API está en
> [`PLAN_INTEGRACION_HATCHWAY.md`](PLAN_INTEGRACION_HATCHWAY.md), sección "Fase B" y los "Cambios v1.1" y "v1.2".

---

## 1. Qué es Sellito

Es una tarjeta de sellos digital para negocios pequeños, como cafeterías o barberías:

- **Cliente final:** escanea el QR del mostrador y se registra con su celular y un PIN. Recibe una tarjeta web con su propio QR personal.
- **Cajero:** desde el panel del negocio, escanea ese QR, da sellos y canjea premios. La tarjeta del cliente se actualiza en vivo.
- **Dueño:** ve las métricas del día y puede resetear el PIN de un cliente.
- **Cobro:** mensual, por transferencia SPEI o en efectivo. Se registra a mano y es lo que va a gestionar Hatchway.

**Nombres:**

| | Nombre |
|---|---|
| Visible para usuarios | **Sellito** |
| Interno: repo, servicios, base de datos, variables `SELLIFY_*`, cookies | **Sellify** |
| Dominio | `sellos.plicdreft.com`; cada negocio es `<slug>.sellos.plicdreft.com` |

**Stack:** FastAPI con SQLAlchemy async y Alembic, Postgres 17 y frontend React + Vite (PWA). El negocio se resuelve por el header `Host` (multi-tenant por subdominio).

---

## 2. Qué está en producción (mismo VPS que Hatchway y el portafolio)

| Pieza | Detalle |
|---|---|
| Servicio `sellify-api` | uvicorn en **`127.0.0.1:8050`**, 1 worker, usuario `sellify`, código en `/srv/sellify` |
| Base de datos | Postgres local, base `sellify`, rol `sellify` limitado a 10 conexiones. **Hatchway nunca se conecta a esta base** |
| Nginx | `sellos.plicdreft.com` solo sirve la landing. `*.sellos.plicdreft.com` sirve la app del negocio y `/api/*` |
| Certificados | Uno por negocio con certbot `--webroot`. Nginx lo elige por `$ssl_server_name` |
| Timers de systemd | Tareas diarias: avisos de vencimiento y limpieza nocturna del `demo` |
| Negocio `demo` | `https://demo.sellos.plicdreft.com`, con 2 recompensas: 3 sellos → galleta y 10 → café. Sus datos se borran cada noche |

Todo lo anterior está probado en un celular real, incluidas las actualizaciones en vivo y el canje de premios intermedios.

---

## 3. Fase B: API de admin (✅ en producción desde 2026-12-03)

Es la API que Hatchway va a consumir.

- **Dirección:** `http://127.0.0.1:8050/api/admin/v1`. Corre en el mismo proceso que el resto de la API de Sellito y no tiene dominio propio.
- **Solo es accesible desde dentro del VPS.** Nginx responde `404` a `/api/admin/` en todos los dominios públicos; esto se verificó desde internet. Hatchway la llama directo por `127.0.0.1`, sin pasar por Nginx.
- **Autenticación:** `Authorization: Bearer <SELLIFY_ADMIN_TOKEN>`.
  - Token incorrecto o ausente → `401 token_invalido`.
  - Sin token configurado en Sellito → `503 admin_deshabilitada`.
- **Token:** está configurado en `/srv/sellify/backend/.env`. Se rotó una vez porque llegó a mostrarse en un chat.
  - El usuario lo copia al `.env` de Hatchway junto con `SELLIFY_ADMIN_URL=http://127.0.0.1:8050/api/admin/v1`.
  - **Nunca** debe ir al repo, a los logs ni a mensajes.
- **Formato de errores:** siempre `{"detail": {"codigo": "...", ...}}`.

### Endpoints

| Método y ruta | Qué hace |
|---|---|
| `GET /salud` | `{"estado":"ok"}` |
| `GET /negocios` · `GET /negocios/{slug}` | Objeto `Negocio` con estado, recompensas, certificado y métricas. `404 negocio_no_encontrado` si no existe |
| `POST /negocios` | Alta. Devuelve `201 {negocio, dueno:{email, password_temporal}}`. `409 slug_ocupado` si el slug ya existe. Pide el certificado HTTPS automáticamente |
| `PATCH /negocios/{slug}` | Edición parcial. `tema` y `datos_legales` se fusionan con lo existente; `recompensas` reemplaza la lista. Puede bajar `pagado_hasta` |
| `POST /negocios/{slug}/pago` | `{pagado_hasta, referencia}`. Es idempotente, nunca reduce la fecha y reactiva el negocio |
| `POST /negocios/{slug}/activar` · `/desactivar` | Desactivar bloquea dar sellos y canjear; los clientes conservan su tarjeta |
| `POST /negocios/{slug}/usuarios` | Crea un cajero o un dueño con contraseña temporal. `409 email_ocupado` si el correo ya existe |
| `POST /negocios/{slug}/usuarios/reset-password` | Genera una contraseña temporal. `404 usuario_no_encontrado` si no existe |
| `POST /negocios/{slug}/certificado` | `202`. Vuelve a pedir el certificado |

**Contraseñas temporales:** se muestran una sola vez. El usuario debe cambiarla al entrar. **Hatchway no debe guardarla.**

### Campos clave del objeto `Negocio`

- **`estado`**, uno de estos valores:
  - `demo`
  - `inactivo`
  - `vencido`: no hay `pagado_hasta` o ya pasó
  - `por_vencer`: faltan 5 días o menos
  - `al_dia`
- **`certificado`**: `ninguno`, `pendiente`, `listo` o `error`.
- **`url`**: `https://<slug>.sellos.plicdreft.com`. Es lo que debe codificar el QR del cartel.
- **`tema`**: `color_primario`, `color_secundario`, `color_texto`, `icono_sello` y `texto_bienvenida`.
- **`recompensas`**: ver la sección 4.
- **`metricas`**: `clientes`, `sellos_30d` y `canjes_30d`.

### Certificados HTTPS automáticos

Funcionan como una cola de archivos, porque la API no corre como root:

1. La API crea `/srv/sellify/certificados/pendientes/<slug>`.
2. Una unidad `.path` de systemd lanza un script de root que valida el slug y corre certbot.
3. El script escribe `listo` o `error` en `estado/<slug>`.
4. La API lee ese estado y lo reporta en el campo `certificado`.

En la práctica tarda unos segundos. Hatchway solo tiene que consultar `GET /negocios/{slug}` hasta ver `listo`.

---

## 4. Fase B.2: varias recompensas (✅ en producción desde 2026-12-03)

Funcionan como una **escalera**: premios intermedios en el camino y la meta al final, todo en una misma tarjeta.

- **Lista:** `recompensas: [{sellos, premio}, ...]`, de 1 a 5 elementos, con sellos estrictamente crecientes entre 1 y 50 y premios de 1 a 80 caracteres. **La última recompensa es la meta.**
- **Intermedios:** **no descuentan sellos** y se canjean una vez por vuelta.
- **Meta:** al canjearla se descuentan `meta_sellos` y empieza una vuelta nueva.
- **Compatibilidad:** `premio` y `meta_sellos` siguen existiendo y equivalen a la última recompensa. El formato viejo (`premio` + `meta_sellos`) sigue funcionando como una sola recompensa. Mandar `recompensas` junto con `premio` o `meta_sellos` da `422`.
- **Ya implementado en Sellito:**
  - la tarjeta del cliente marca los sellos con premio;
  - el panel del cajero muestra un botón por premio disponible y avisa si al canjear la meta se pierde un intermedio;
  - el historial guarda qué premio se entregó;
  - el CLI tiene `--intermedio "2:1 sticker"`.

Lo que le falta a Hatchway, que es el editor de recompensas y el cartel con la lista de premios, está en `FASE_C.md`.

---

## 5. Lo que **no** existe en Sellito (no buscarlo)

- **No hay endpoints de cartel ni de QR en la API.** El cartel oficial lo genera Hatchway, según la sección C.3 de `FASE_C.md`. El CLI de Sellito tiene un cartel de respaldo con el QR en negro sobre blanco.
- **No hay webhooks ni avisos de Sellito hacia Hatchway.** Hatchway consulta cuando lo necesita.
- **No hay borrado de negocios por API.** Se desactivan.
- **No hay gestión de pagos dentro de Sellito.** Solo guarda `pagado_hasta`. El historial de pagos (`Payment`) vive en Hatchway.

---

## 6. Estado de Hatchway visto desde fuera (verificado 2026-12-02/03)

- **Fase A desplegada:** `/api/clients/`, `/api/payments/`, `/api/price-catalog/` y `/api/quotes/` responden `401`. `/docs` y `/openapi.json` responden `404`.
- **Pendiente:** `/api/projects/` público todavía incluye `client_id` y `requirements`. Hoy van vacíos, pero hay que quitarlos del schema público. Es el paso 0 de `FASE_C.md`.

---

## 7. Reglas que no cambian

1. Hatchway habla con Sellito **solo por la API de admin**. Nunca por la base de datos `sellify`.
2. **No guardar** contraseñas temporales ni el token. El token solo vive en `.env`.
3. Todo texto visible dice **"Sellito"**.
4. El QR codifica exactamente `negocio.url`, en negro sobre blanco.
5. Nada se despliega a producción sin que el usuario corra los comandos. El agente los prepara.

---

## 8. Mapa de documentos (en `~/Projects/lealtadProgram`)

| Archivo | Contenido |
|---|---|
| `FASE_C.md` | **Lo que te toca construir** (C.1 backend, C.2 Flutter, C.3 QR y cartel) y el orden |
| `PENDIENTES_HATCHWAY.md` | Checklist de pendientes de Hatchway |
| `PLAN_INTEGRACION_HATCHWAY.md` | Plan general, contrato de la Fase B, cambios v1.1 y v1.2, y proceso de cobro |
| `sellify/backend/app/routers/admin.py` | Implementación real de la API de admin (si hay duda, manda el código) |
| `sellify/backend/tests/test_admin.py`, `test_recompensas.py` | Ejemplos de llamadas y respuestas esperadas, útiles para armar el stub |
