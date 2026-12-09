# Sellito ↔ Hatchway: todo lo que el agente de Hatchway necesita saber

> **Para:** el agente que trabaja en `~/Projects/hatchway`.
> **Fecha:** 2026-12-08. **Contrato de la API de admin: v1.5** (usuarios del negocio). v1.4 (paquete Pro) ya está en
> producción; v1.5 está programado y probado, y llega a producción con el siguiente despliegue.
> Este documento junta en uno solo todo lo que se te pasó antes: plan de integración, pendientes, Fase C,
> Fase 2 y contexto. Esos documentos ya no existen. **Si algo de aquí contradice un mensaje viejo, manda este documento.**
> Qué incluye cada paquete y qué hacer en Hatchway para el Pro (C.5): [`SELLITO_PAQUETE_INTERMEDIO.md`](SELLITO_PAQUETE_INTERMEDIO.md).
> **Solo hay dos paquetes, Básico y Pro.** El plan `premium` ya no existe.

---

## 0. Estado actual

| Fase | Qué | Estado |
|---|---|---|
| **A** | Seguridad de la API de Hatchway (API key) | ✅ En producción (verificado 2026-12-02). Ver 3.1 por un pendiente menor |
| **B** | API de admin de Sellito | ✅ En producción desde 2026-12-03 |
| **B.2** | Varias recompensas por negocio (contrato v1.2) | ✅ En producción, probado en celular |
| **C** | Módulo "Sellos" en Hatchway (alta, pagos, accesos, QR y cartel) | ✅ App de escritorio publicada; primer negocio dado de alta (según el usuario) |
| **C.4** | Logo del negocio (contrato v1.3) | ✅ Sellito en producción desde 2026-12-04. Hatchway: en curso (sección 6) |
| **C.5** | Paquete Pro (contrato v1.4) | ⏳ **Sellito listo, falta desplegarlo.** Puedes programarlo ya; pruébalo contra producción cuando el usuario confirme el despliegue ([`SELLITO_PAQUETE_INTERMEDIO.md`](SELLITO_PAQUETE_INTERMEDIO.md), sección 3) |
| **C.6** | Usuarios del negocio: ver dueño y cajeros, poner contraseña, desactivar (contrato v1.5) | ⏳ **Sellito listo, falta desplegarlo.** Hatchway: pendiente (sección 6.5) |
| **D** | Reportes con ingreso recurrente | ❌ Pendiente (sección 8) |

---

## 1. Qué es Sellito

Es una tarjeta de sellos digital para negocios locales, como cafeterías o barberías.

- **Cliente final:** escanea el QR del mostrador y se registra con su celular y un PIN de 4 dígitos. Recibe una tarjeta web (no instala nada) con su QR personal.
- **Cajero:** desde el panel escanea ese QR, da sellos y canjea premios. La tarjeta se actualiza en vivo.
- **Dueño:** ve las métricas del día y resetea el PIN de sus clientes.
- **Cobro:** mensual, por SPEI o en efectivo. Lo registra el usuario en Hatchway (sección 8).

**Nombres:**

| | Nombre |
|---|---|
| Visible para usuarios | **Sellito** |
| Interno: repo, servicios, base, variables `SELLIFY_*` | **Sellify** |
| Dominio de cada negocio | `https://<slug>.sellos.plicdreft.com` |

| | Hatchway | Sellito |
|---|---|---|
| Repo | `~/Projects/hatchway` | `~/Projects/lealtadProgram/sellify` |
| Backend | FastAPI, SQLAlchemy **síncrono** | FastAPI, SQLAlchemy **async** |
| Proceso | `hatchway-api`, `127.0.0.1:8001`, usuario `www-data` | `sellify-api`, `127.0.0.1:8050`, usuario `sellify` |
| Base de datos | Postgres 17, base `hatchway` | Mismo cluster, base `sellify`, aislada (máx. 10 conexiones) |
| Dominio | `api.plicdreft.com` | `sellos.plicdreft.com` y `*.sellos.plicdreft.com` |

**Flujo:** App Flutter → API de Hatchway (con API key) → API de admin de Sellito (`127.0.0.1:8050`, con token).

---

## 2. Reglas que no cambian

1. **Hatchway nunca se conecta a la base `sellify`.** Solo habla con la API de admin.
2. **La app Flutter nunca llama a Sellito directo.** La API de admin solo responde desde dentro del VPS; Nginx da `404` desde fuera.
3. **Las contraseñas temporales y el token nunca se guardan** en la base de datos, el repo, los logs ni los mensajes. El token solo vive en `.env`.
4. **Todo texto visible dice "Sellito".**
5. **El QR codifica exactamente `negocio.url`**, en negro sobre blanco. Hatchway no arma la URL a mano.
6. **Sellito es la fuente de verdad** de estado, vencimiento, plan, recompensas, logo y métricas. Hatchway solo guarda lo comercial: cliente, precio y pagos.
7. **Nada se despliega sin que el usuario corra los comandos.** El agente los prepara.

---

## 3. Fase A: seguridad de Hatchway (hecha)

- **Rutas privadas:** quotes, clients, payments, price_catalog, images y sellify exigen `X-API-Key` (`require_api_key`).
- **Rutas públicas que usa el portafolio:** projects y posts, solo publicados y con schema público.
- **CORS:** solo `plicdreft.com`.
- **Swagger:** apagado en producción.
- **App de escritorio:** guarda la llave con `flutter_secure_storage` y la manda en cada petición.

### 3.1 Pendientes

- `GET https://api.plicdreft.com/api/projects/` todavía incluía `client_id` y `requirements` (vacíos) el 2026-12-03. Hay que quitarlos del schema público y verificar:
  ```bash
  curl -s https://api.plicdreft.com/api/projects/ | grep -c -E '"client_id"|"requirements"'   # debe dar 0
  ```
- **Otra app detrás de `api.plicdreft.com`:** había otra API (psicólogos, rutas `/psychologist/*`, `/emergency/panic-button`). Hoy su `openapi.json` ya responde `404`. Confirmar con el usuario si ese servicio sigue en uso; si no, proponer apagarlo (sin hacerlo sin permiso).
- **Limpieza del repo:**
  - sacar `pantalla.pdf` del repo, salvo que el usuario diga lo contrario;
  - borrar copias viejas de planes;
  - dejar en `CLAUDE.md` cómo desplegar y cómo correr los tests.

---

## 4. API de admin de Sellito (contrato v1.5)

### 4.1 Conexión

- **Base:** `http://127.0.0.1:8050/api/admin/v1`.
- **Configuración en el `.env` de Hatchway:**
  - `SELLIFY_ADMIN_URL=http://127.0.0.1:8050/api/admin/v1`;
  - `SELLIFY_ADMIN_TOKEN=<el mismo valor que en /srv/sellify/backend/.env>`.
- **Autenticación:** `Authorization: Bearer <token>`.
  - Token incorrecto o ausente → `401 token_invalido`.
  - Sellito sin token → `503 admin_deshabilitada`.
  - **Hatchway convierte ambos en `502 "Sellify mal configurado"`**, para no confundirlos con su propia API key.
- **Errores:** siempre `{"detail": {"codigo": "...", ...}}`. Un campo inválido o desconocido da `422 datos_invalidos`.
- **Sellito caído o sin responder** (timeout de 10 s; 30 s en el logo): Hatchway responde `502 "Sellify no responde"`.
- **Fechas:** `YYYY-MM-DD`. Los timestamps, en ISO 8601 con zona.

### 4.2 Objeto `Negocio`

```jsonc
{
  "id": 7,
  "slug": "cafeteria-lupita",                     // inmutable (está en los QR impresos)
  "nombre": "Cafetería Lupita",
  "url": "https://cafeteria-lupita.sellos.plicdreft.com",  // lo que codifica el QR
  "plan": "basico",                               // basico | pro ("premium" ya no existe: da 422)
  "funciones": {                                  // v1.4: qué aplica el plan; úsalo para bloquear la interfaz
    "sello_personalizado": false, "metricas_dia": false, "premios_intermedios": false, "doble_sello": false
  },
  "activo": true,
  "pagado_hasta": "2027-01-01",                   // null si nunca ha pagado
  "estado": "al_dia",                             // al_dia | por_vencer | vencido | inactivo | demo
  "premio": "1 refresco",                         // = recompensas[-1].premio
  "meta_sellos": 10,                              // = recompensas[-1].sellos
  "recompensas": [                                // 1–5, ordenadas; la última es la meta. Lo GUARDADO: en Básico
                                                  // los intermedios se conservan pero no se aplican
    { "sellos": 2,  "premio": "1 sticker" },
    { "sellos": 10, "premio": "1 refresco" }
  ],
  "horas_entre_sellos": 4,                        // 0–168
  "doble_sello_dias": [2],                        // v1.4 (Pro): 1 = lunes … 7 = domingo; [] = apagado
  "sello": "https://cafeteria-lupita.sellos.plicdreft.com/logos/cafeteria-lupita/sello-9c1d2e3f4a5b.webp",  // v1.4 (Pro); null si no tiene
  "logo": "https://cafeteria-lupita.sellos.plicdreft.com/logos/cafeteria-lupita/3f9a1c0b7d2e.webp",  // null si no tiene
  "tema": {                                       // todos opcionales
    "color_primario": "#6B3A2A", "color_secundario": "#F5E6D3", "color_texto": "#2C1810",
    "icono_sello": "☕",                           // ≤ 8 caracteres. Pro
    "texto_bienvenida": "...",                    // ≤ 200
    "logo_url": "/logos/...", "iconos_app": {"192": "...", "512": "..."},  // internos, solo lectura
    "sello_url": "/logos/.../sello-....webp"      // interno, solo lectura (v1.4)
  },
  "datos_legales": { "responsable": "...", "domicilio": "...", "contacto": "..." },
  "certificado": "listo",                         // ninguno | pendiente | listo | error
  "es_demo": false,
  "created_at": "2026-12-01T18:00:00-06:00",
  "metricas": { "clientes": 42, "sellos_30d": 310, "canjes_30d": 18 }   // canjes incluye premios intermedios;
                                                  // sellos_30d cuenta sellos (un doble sello suma 2)
}
```

**`estado`** se calcula en la zona `America/Mexico_City`:
- `demo`: es el negocio demo;
- `inactivo`: `activo = false`;
- `vencido`: `pagado_hasta` es `null` o ya pasó;
- `por_vencer`: faltan 5 días o menos;
- `al_dia`: cualquier otro caso.

Sellito desactiva solo un negocio **7 días** después de vencido. Desactivado, los clientes ven su tarjeta pero el panel no da sellos.

### 4.3 Endpoints

| Método | Ruta | Cuerpo | Respuesta | Errores |
|---|---|---|---|---|
| GET | `/salud` | — | `{"estado":"ok"}` | |
| GET | `/negocios` | — | `Negocio[]` | |
| GET | `/negocios/{slug}` | — | `Negocio` | 404 `negocio_no_encontrado` |
| POST | `/negocios` | 4.4 | **201** `{negocio, dueno:{email, password_temporal}}` | 409 `slug_ocupado`, 422 |
| PATCH | `/negocios/{slug}` | parcial, 4.5 | `Negocio` | 404, 422 |
| POST | `/negocios/{slug}/pago` | `{"pagado_hasta":"2027-02-01","referencia":"hatchway-payment-123"}` | `Negocio` | 404, 422 |
| POST | `/negocios/{slug}/activar` · `/desactivar` | — | `Negocio` | 404 |
| POST | `/negocios/{slug}/usuarios` | `{"email":"...","rol":"cajero"}` (`dueno` o `cajero`) | **201** `{email, rol, password_temporal}` | 409 `email_ocupado` |
| GET | `/negocios/{slug}/usuarios` | — (v1.5) | `Usuario[]` (sección 6.5), dueño primero | 404 |
| POST | `/negocios/{slug}/usuarios/reset-password` | `{"email":"..."}` o, v1.5, `{"email":"...","password":"..."}` (≥ 8) | `{email, password_temporal, usuario}` | 404 `usuario_no_encontrado`, 422 |
| POST | `/negocios/{slug}/usuarios/desactivar` · `/activar` | `{"email":"..."}` (v1.5) | `Usuario` | 404, 409 `ultimo_dueno` |
| POST | `/negocios/{slug}/certificado` | — | **202** `Negocio` | 404 |
| PUT | `/negocios/{slug}/logo` | **imagen cruda** (sección 6) | `Negocio` | 413, 415, 422, 404 |
| DELETE | `/negocios/{slug}/logo` | — | `Negocio` | 404 |
| PUT | `/negocios/{slug}/sello` | **imagen cruda**, PNG o WebP, ≤ 1 MB (v1.4, Pro) | `Negocio` | 413, 415, 422 (`requiere_plan` en Básico), 404 |
| DELETE | `/negocios/{slug}/sello` | — (funciona en cualquier plan) | `Negocio` | 404 |

### 4.4 Alta: `POST /negocios`

```jsonc
{
  "slug": "cafeteria-lupita",          // ^[a-z0-9]([a-z0-9-]{0,40}[a-z0-9])?$
  "nombre": "Cafetería Lupita",        // 1–120
  "email_dueno": "lupita@correo.mx",
  "recompensas": [ { "sellos": 2, "premio": "1 sticker" }, { "sellos": 10, "premio": "1 refresco" } ],
  // o, en el formato viejo (una sola recompensa): "premio": "1 café", "meta_sellos": 10 (10 por defecto)
  "horas_entre_sellos": 4,             // opcional, 4 por defecto
  "plan": "basico",                    // opcional: basico | pro
  "doble_sello_dias": [2],             // opcional, solo Pro
  "pagado_hasta": "2027-01-01",        // opcional
  "tema": { ... },                     // opcional: colores, texto_bienvenida e icono_sello (este, solo Pro)
  "datos_legales": { ... }             // recomendado (aviso de privacidad)
}
```

- **Lo que hace:** crea el negocio y al dueño (debe cambiar su contraseña al entrar) y **encola el certificado HTTPS**.
- **Certificado:** responde con `certificado: "pendiente"` y pasa a `listo` en unos 10–60 s. **Hasta entonces la URL no abre.** Consultar `GET /negocios/{slug}` cada ~5 s, con un máximo de 2 min.
- **`password_temporal`:** solo viene en esta respuesta y en la de reset.
- **El logo:** se sube **después** del alta, con `PUT /logo`.

### 4.5 Reglas de edición y semántica

- **`PATCH`:**
  - **fusiona** `tema` y `datos_legales`: mandar un solo color no borra los demás;
  - **reemplaza** `recompensas` completa;
  - un campo con `null` da `422`;
  - **solo acepta las claves editables del `tema`** (colores, `icono_sello`, `texto_bienvenida`): `logo_url` e `iconos_app` dan `422`. **No reenvíes el `tema` completo que recibiste.**
- **Funciones del Pro (v1.4).** Fijar una opción que el plan no incluye da
  `422 {"codigo":"requiere_plan","funcion":"<nombre>","plan_minimo":"pro"}`, en `POST` y en `PATCH`:
  - `tema.icono_sello` → `sello_personalizado`; también `PUT /sello`;
  - `recompensas` con premios intermedios → `premios_intermedios`;
  - `doble_sello_dias` con al menos un día → `doble_sello`.

  Se revisa **con el plan ya actualizado**: `PATCH {"plan":"pro","doble_sello_dias":[2]}` funciona en un solo paso.
  **Volver a mandar lo que ya estaba guardado no da error**, así que guardar el formulario completo de un negocio que
  bajó a Básico no falla. **Bajar de plan no borra nada:** Sellito deja de aplicarlo y, al volver a Pro, reaparece.
- **`doble_sello_dias`:** días del 1 (lunes) al 7 (domingo); Sellito los ordena y quita repetidos. `[]` lo apaga;
  `null` da `422`. El día se cuenta en hora de México.
- **`PATCH pagado_hasta`** sí puede bajar la fecha: es la vía para corregir errores.
- **`POST /pago`** es **idempotente y nunca reduce la fecha**: `pagado_hasta = max(actual, enviado)`. Además reactiva el negocio.
- **Recompensas:**
  - de 1 a 5, con sellos de 1 a 50 **estrictamente crecientes** y premios de 1 a 80 caracteres;
  - `recompensas` junto con `premio` o `meta_sellos` da `422`;
  - `PATCH {"meta_sellos": n}` con un premio intermedio ≥ n da `422`;
  - `PATCH {"premio": "..."}` cambia solo el premio de la meta.
- **Cómo funcionan las recompensas en la tarjeta:**
  - los premios intermedios **no descuentan sellos** y se canjean una vez por vuelta;
  - la meta descuenta `meta_sellos` y empieza una vuelta nueva;
  - el panel del cajero avisa si al canjear la meta se pierde un intermedio.
- **Cambiar las recompensas de un negocio que ya opera:** mostrar la confirmación *"Los clientes conservan sus sellos. Si bajas la meta, quienes ya la alcanzaron podrán canjear de inmediato."*
- **`certificado: "ninguno"`:** nunca se pidió (negocios creados con el CLI). Mostrar un botón "Activar HTTPS" que llame a `POST /certificado`.
- **No hay `DELETE` de negocios:** se desactivan.

---

## 5. Fase C: módulo "Sellos" en Hatchway (referencia)

Ya está hecha. Esta sección queda como especificación de lo que debe seguir cumpliendo.

### 5.1 Backend

- **Tabla `sellify_negocios`:**
  - `client_id` (FK a `clients`, `RESTRICT`);
  - `slug` (único);
  - `precio_mensual` (NUMERIC);
  - `notas`;
  - `created_at`.
- **Columnas agregadas a `Payment`:**
  - `sellify_negocio_id`;
  - `cubre_hasta`;
  - `metodo` (`transferencia`, `efectivo` u `otro`);
  - `referencia`;
  - `sincronizado` (`false` si Sellito no respondió).
- **Router `/api/sellify`** (con `require_api_key`):
  - listar y ver (une Sellito con los datos locales por `slug`);
  - alta;
  - `vincular` (para negocios que ya existen, como `demo`);
  - `PATCH`;
  - `pagos`, con reintento vía `/pagos/{id}/sincronizar`;
  - activar y desactivar;
  - usuarios y reset;
  - certificado;
  - **logo** (sección 6).
- **Pagos:** al registrar uno se crea `Payment(status="pagado", label="Sellito – <mes año>")` y se llama `POST /pago` con `referencia="hatchway-payment-<id>"`. Si Sellito falla, `sincronizado=false` y se reintenta después.
  - **`cubre_hasta` sugerido:** `max(pagado_hasta, hoy) + 1 mes`.
  - **Borrar un pago ya sincronizado no revierte Sellito.** Hay que advertirlo en la app.
- **Alta a medias:** si Sellito crea el negocio pero falla la escritura local, devolver igual las credenciales y ofrecer "Vincular negocio existente".

### 5.2 QR y cartel (los genera Hatchway; Sellito no tiene endpoints de cartel)

- **Reglas del QR:**
  - corrección de errores **nivel M**;
  - **negro sobre blanco**;
  - zona en blanco de 4 módulos;
  - **sin nada encima**;
  - mínimo 5 cm en el cartel y 3 cm en la calcomanía.
- **Formatos:**
  - cartel A5;
  - calcomanía de 6 × 6 cm;
  - imagen de 1080 × 1350;
  - **QR solo**, en SVG y PNG de 2000 px con fondo blanco. Es para diseños personalizados (los hace la artista que el usuario recomienda, aparte de los paquetes).
- **Texto de recompensas:**
  - con una sola: "Junta **10** sellos y llévate **X**";
  - con varias: una línea por premio, con la meta destacada;
  - **nunca achicar el QR por debajo de 9 cm** para que quepa el texto.
- **Logo en el cartel:** arriba del nombre, nunca sobre el QR. El paquete `pdf` no dibuja WebP: conviértelo a PNG con el paquete `image`. Si la descarga falla, el cartel sale sin logo.
- **Protecciones:**
  - si `certificado != "listo"`, mostrar un aviso y deshabilitar Imprimir;
  - si el negocio está inactivo, avisar antes de imprimir;
  - un test que decodifique el QR del PDF;
  - imprimir y escanear con un iPhone y un Android barato antes de entregar el primer cartel.

---

## 6. C.4: logo del negocio (en curso)

**El logo se guarda en Sellito, dentro del VPS. Sin Cloudinary ni ningún servicio externo.** Hatchway recibe el archivo de la app y reenvía los bytes. Sellito valida, optimiza, genera los íconos y lo publica.

```
App Flutter ──multipart──► Hatchway  PUT /api/sellify/negocios/{slug}/logo
                              │ valida tipo y tamaño, reenvía los bytes
                              ▼
                           Sellito   PUT http://127.0.0.1:8050/api/admin/v1/negocios/{slug}/logo
                              │ valida contenido, WebP 512 px, íconos 192/512
                              ▼
                           https://{slug}.sellos.plicdreft.com/logos/{slug}/{hash}.webp
```

### 6.1 Cómo está hecho en Sellito

**Archivos:**
- `backend/app/routers/admin.py`: los endpoints `subir_logo` y `borrar_logo`;
- `backend/app/services/logos.py`: el procesamiento;
- `backend/tests/test_logos.py`: 13 casos, útiles de ejemplo para el stub.

**Qué hace `PUT /logo`, en orden:**
1. Revisa el `Content-Type`: si no es `image/png`, `image/jpeg` ni `image/webp`, da `415`.
2. Lee el cuerpo por partes y corta en cuanto pasa de 2 MB (`413`).
3. Pillow valida el **formato real**. Rechaza las imágenes de más de 25 megapíxeles o con un lado menor a 64 px, y los archivos dañados o disfrazados.
4. Normaliza la imagen:
   - aplica la rotación EXIF;
   - quita todos los metadatos (GPS, cámara);
   - conserva la transparencia;
   - la reduce a un máximo de 512 px.
5. Guarda en `/srv/sellify/logos/{slug}/` tres archivos: `{hash}.webp` y los íconos `{hash}-192.png` y `{hash}-512.png` (cuadrados, fondo blanco, logo al 70 %). La escritura es atómica.
6. Borra los archivos del logo anterior.
7. Responde con el `Negocio`, ya con `logo`.

**Cómo llega al público:**
- Nginx sirve `/logos/` con 30 días de caché. El `{hash}` cambia con cada logo, así que nunca se ve uno viejo.
- La tarjeta lo muestra en el encabezado.
- Android (manifest) e iOS (`apple-touch-icon`) lo usan como ícono de la app.

### 6.2 Contrato

- **`PUT /negocios/{slug}/logo`:** el cuerpo es **la imagen tal cual, no multipart**, con el header `Content-Type` de imagen. Responde `200` con el `Negocio`.
- **`DELETE /negocios/{slug}/logo`:** responde `200` con el `Negocio`. Llamarlo sin logo no es un error.

**Errores y mensajes sugeridos:**

| Status | `codigo` | Mensaje sugerido |
|---|---|---|
| 415 / 422 | `logo_formato_no_soportado` | "Usa una imagen PNG, JPG o WebP" |
| 422 | `logo_invalido` | "El archivo no es una imagen válida" |
| 422 | `logo_muy_chico` | "La imagen es muy chica (mínimo 64 px)" |
| 413 | `logo_muy_grande` | "La imagen pesa más de 2 MB" |

### 6.3 Qué implementar en Hatchway

**Cliente HTTP:**
```python
def subir_logo(slug: str, datos: bytes, content_type: str) -> dict:
    # content= (no json= ni files=); este header sobrescribe el Content-Type por defecto del cliente
    r = cliente.put(f"/negocios/{slug}/logo", content=datos,
                    headers={"Content-Type": content_type}, timeout=30)
    return _respuesta(r)

def borrar_logo(slug: str) -> dict:
    return _respuesta(cliente.delete(f"/negocios/{slug}/logo"))
```

**Router:** `PUT` y `DELETE /api/sellify/negocios/{slug}/logo`, con `require_api_key`.
- El `PUT` recibe multipart con un campo `archivo`. Necesita `python-multipart`.
- **Antes de llamar a Sellito:**
  - **Tipo:** toma el `content_type` del archivo. Si viene vacío o como `octet-stream`, dedúcelo de la extensión. Si no es png, jpg, jpeg ni webp, responde **`415` local**.
  - **Tamaño:** lee como máximo 2 MB + 1 byte. Si se pasa, responde **`413` local**.
- **Errores de Sellito:** se reenvían con el mismo status y `detail`.
- **Respuesta:** igual que `GET /api/sellify/negocios/{slug}`.
- **No guardar nada del logo** en la base de Hatchway.

**Tests:**
1. Sellito recibe los mismos bytes y el `Content-Type` correcto.
2. El tipo se deduce de la extensión.
3. Un `.gif` o `.svg` da `415` sin llamar a Sellito.
4. 2 MB + 1 byte da `413` sin llamar a Sellito.
5. Un `422` de Sellito se reenvía.
6. Con Sellito caído, `502`.
7. `DELETE` devuelve `logo: null`.
8. Sin API key, `401`.

**App Flutter** (el diseño de la interfaz es tuyo):
- botones subir y quitar, con vista previa usando `negocio.logo`;
- el logo se sube después del alta;
- texto de ayuda: *"PNG con fondo transparente, cuadrado, mínimo 512 px. Máximo 2 MB."*

> **El logo es del paquete Básico:** cualquier negocio lo puede tener. El paquete Pro (v1.4) restringe el sello
> personalizado, las métricas, los premios intermedios y el doble sello, con `422 requiere_plan`.

### 6.4 Probar contra producción

Hasta que el usuario despliegue Sellito, `PUT /logo` responde `404 {"detail":"Not Found"}`, sin `codigo`.

Después del despliegue:
1. Sube un logo.
2. `GET` debe traer `logo` con `https://{slug}.sellos.plicdreft.com/logos/...`.
3. Abre esa URL: se debe ver el logo.
4. Abre la tarjeta en un celular: el logo aparece en el encabezado.

### 6.5 C.6: usuarios del negocio (contrato v1.5)

**Por qué:** con el primer cliente real se reinició por error la contraseña de una cuenta que no era. Hatchway no
podía ver qué usuarios tiene un negocio ni a quién le estaba cambiando la contraseña.

**Objeto `Usuario`:**
```jsonc
{ "email": "cajero@cafe.mx", "rol": "cajero", "activo": true, "debe_cambiar_password": false,
  "created_at": "2026-12-08T10:00:00-06:00" }
```

**Endpoints** (tabla 4.3):
- `GET /negocios/{slug}/usuarios`: todos, activos e inactivos; el dueño primero.
- `POST /usuarios/reset-password`:
  - **sin `password`** (como antes): genera una temporal; al entrar se le pide cambiarla;
  - **con `password`** (v1.5, mínimo 8): queda esa contraseña, sin pedir cambiarla, y `password_temporal` viene `null`;
  - en los dos casos **reactiva al usuario y cierra todas sus sesiones abiertas**.
- `POST /usuarios/desactivar` y `/activar`: desactivar le impide entrar y cierra su sesión; no se borra.
  No se puede desactivar al único dueño activo (`409 ultimo_dueno`).

**Cambio de comportamiento (v1.5):** cambiar, reiniciar o desactivar **cierra las sesiones abiertas** de ese usuario.
Antes, una sesión abierta seguía funcionando hasta 12 horas aunque se reiniciara la contraseña.

**App Flutter** (el diseño es tuyo):
- en el detalle del negocio, una sección **"Usuarios"** con la lista (correo, rol, activo, si la contraseña es temporal);
- por usuario: **"Poner contraseña"** (campo opcional; vacío = generar temporal), **"Desactivar"** / **"Activar"**;
- **siempre mostrar a qué correo y rol se aplica antes de confirmar**: *"¿Cambiar la contraseña de cajero@cafe.mx (cajero)?"*;
- después de cambiarla, avisar: *"Se cerró su sesión en todos sus dispositivos."*;
- la contraseña elegida no se guarda en Hatchway ni en sus logs: solo viaja en la petición.

---

## 7. Lo que no existe en Sellito (no buscarlo)

- Endpoints de cartel o de QR: los hace Hatchway.
- Webhooks o avisos de Sellito hacia Hatchway: Hatchway consulta cuando lo necesita.
- Borrado de negocios o de clientes finales por la API.
- Historial de pagos: Sellito solo guarda `pagado_hasta`. Los pagos viven en Hatchway.
- Que los dueños de negocio usen Hatchway: es solo para el administrador.
- Facturación CFDI.

---

## 8. Cobro y reportes (Fase D, pendiente)

**Cobro**, sin pasarela por ahora (presupuesto $0):
- **SPEI:** es el método principal. El negocio pone su slug como concepto, y el usuario registra el pago con la clave de rastreo como `referencia`.
- **Efectivo:** `metodo="efectivo"`.
- **A futuro**, con más de 15 negocios: ligas de Mercado Pago con webhook. `metodo` es texto libre para dejar esa puerta abierta.
- **Avisos:** Sellito le avisa al dueño en su panel 5 días antes de vencer.

**Fase D:** sección "Sellos" en reportes, con:
- **MRR:** suma de `precio_mensual` de los negocios `al_dia` o `por_vencer`;
- conteo por estado;
- listas de **por vencer** y **vencidos**, para cobrar;
- lo cobrado en el mes (pagos con `sellify_negocio_id`).

**Precios de referencia:** Básico $300 y Pro $400 al mes, sin costo de instalación. Solo hay esos dos paquetes (detalle en [`SELLITO_PAQUETE_INTERMEDIO.md`](SELLITO_PAQUETE_INTERMEDIO.md)).

---

## 9. Historial del contrato

| Versión | Fecha | Cambio |
|---|---|---|
| v1.0 | 2026-12-01 | Contrato inicial |
| v1.1 | 2026-12-02 | Cambios de nombre:<br>• `tema.icono` → `icono_sello`<br>• `bienvenida` → `texto_bienvenida`<br>Novedades:<br>• certificado `ninguno`<br>• `PATCH` acepta `pagado_hasta` y fusiona<br>• errores `401` y `503`<br>• ya no hay endpoints de cartel |
| v1.2 | 2026-12-03 | `recompensas` (varias por negocio) |
| v1.3 | 2026-12-03 | `PUT`/`DELETE /logo` y campo `logo` |
| v1.4 | 2026-12-07 | Paquete Pro:<br>• `funciones`, `doble_sello_dias` y `sello` en el `Negocio`<br>• `PUT`/`DELETE /sello`<br>• `422 requiere_plan`<br>• el plan `premium` ya no existe |
| v1.5 | 2026-12-08 (falta desplegar) | Usuarios del negocio:<br>• `GET /usuarios`<br>• `reset-password` acepta `password` y devuelve `usuario`<br>• `POST /usuarios/desactivar` y `/activar`<br>• cambiar o reiniciar contraseña cierra las sesiones abiertas |
