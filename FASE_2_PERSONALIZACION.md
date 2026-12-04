# Fase 2: personalización por paquete (logo, sello y fondo)

> **Para:** el agente que trabaja en `~/Projects/hatchway`.
> **Fecha:** 2026-12-03. **Contrato de la API de admin: v1.3**, que agrega el logo. Lo anterior (v1.2) no cambia.
> **Marca:** todo texto visible dice **"Sellito"**.

---

## 0. Estado

| Parte | Sellito | Hatchway |
|---|---|---|
| **1. Logo (paquete Básico)** | ✅ **Disponible:** implementado y probado (13 pruebas, contrato v1.3) | **C.4: empezar ya.** Sección 1 |
| **2. Paquete Pro** | Decisiones tomadas; **sin implementar** | **No empezar** hasta que se publique el contrato v1.4 |
| **3. Premium (métricas)** | Fase 3 | Fase D |

**Producción:** el logo funciona en cuanto el usuario despliegue la versión nueva de Sellito (`subir.sh` + `instalar.sh`). Hasta entonces `PUT /logo` responde `404` con `{"detail": "Not Found"}`, sin `codigo`. Para comprobarlo, la sección 1.6.

**Se puede trabajar ya contra el stub** con este contrato, que no va a cambiar.

---

## 1. Logo: integración a nivel API

**El logo se guarda en Sellito, dentro del VPS. No se usa Cloudinary ni ningún servicio externo.** Hatchway solo
recibe el archivo desde la app de escritorio y lo reenvía a Sellito. Sellito lo valida, lo optimiza, genera los
íconos de la app y lo publica.

```
App Flutter ──multipart──► Hatchway  PUT /api/sellify/negocios/{slug}/logo
                              │ valida tamaño y tipo, reenvía los bytes
                              ▼
                           Sellito   PUT http://127.0.0.1:8050/api/admin/v1/negocios/{slug}/logo
                              │ valida contenido, WebP 512 px, íconos 192/512
                              ▼
                           https://{slug}.sellos.plicdreft.com/logos/{slug}/{hash}.webp
```

### 1.0 Cómo está hecho del lado de Sellito

| Pieza | Archivo en `~/Projects/lealtadProgram/sellify` | Qué hace |
|---|---|---|
| Endpoints | `backend/app/routers/admin.py` (`subir_logo`, `borrar_logo`) | `PUT`/`DELETE /api/admin/v1/negocios/{slug}/logo` con el mismo token Bearer que el resto |
| Procesamiento | `backend/app/services/logos.py` | Valida, optimiza, genera íconos, guarda y borra |
| Pruebas | `backend/tests/test_logos.py` | 13 casos: sirven de ejemplo de peticiones y respuestas para el stub |
| Tarjeta | `frontend/src/tema.ts`, `publico/Publico.tsx` | Muestra el logo y lo usa como ícono de la app |

**Qué pasa en `PUT /logo`, en orden:**

1. Revisa el header `Content-Type`; si no es png, jpeg ni webp, devuelve `415`.
2. Lee el cuerpo por partes y corta en cuanto pasa de 2 MB (`413`). No confía en `Content-Length`.
3. Abre la imagen con Pillow y valida el **formato real** (PNG, JPEG o WebP). Rechaza:
   - las imágenes de más de 25 megapíxeles (protección contra "bombas" de descompresión);
   - las que tienen un lado menor a 64 px;
   - las dañadas.
4. Normaliza: aplica la rotación EXIF de las fotos de celular, quita todos los metadatos (ubicación GPS,
   cámara), conserva la transparencia y reduce a un máximo de 512 px por lado.
5. Guarda tres archivos en `/srv/sellify/logos/{slug}/`:
   - `{hash}.webp`: el logo;
   - `{hash}-192.png` y `{hash}-512.png`: íconos cuadrados para la pantalla de inicio, con el logo al 70 % sobre
     fondo blanco (zona segura de los íconos "maskable" de Android e iOS).

   Los escribe de forma atómica: primero un archivo temporal y luego lo renombra, para que nunca se sirva uno a medias.
6. Borra los archivos del logo anterior de ese negocio.
7. Guarda en `negocio.tema` las claves `logo_url` e `iconos_app` (rutas relativas) y responde con el `Negocio`,
   que incluye `logo` (URL absoluta).

**Cómo llega al público:**
- Nginx sirve `https://{slug}.sellos.plicdreft.com/logos/...` directo de disco, con 30 días de caché. Es seguro
  porque el `{hash}` del nombre cambia con cada logo.
- La tarjeta lo pinta en el encabezado.
- `/api/manifest` (Android) y `apple-touch-icon` (iOS) usan los íconos.

**Lo que Hatchway no tiene que hacer:**
- redimensionar, convertir a WebP ni quitar metadatos;
- generar íconos;
- guardar el archivo ni su URL en su base de datos;
- usar Cloudinary.

Solo reenvía los bytes y luego lee `negocio.logo`.

**Prueba manual desde el VPS** (después de desplegar). Carga el token sin mostrarlo en pantalla:

```bash
TOKEN=$(grep '^SELLIFY_ADMIN_TOKEN=' /srv/sellify/backend/.env | cut -d= -f2-)
curl -s -X PUT -H "Authorization: Bearer $TOKEN" -H 'Content-Type: image/png' \
  --data-binary @/ruta/al/logo.png \
  http://127.0.0.1:8050/api/admin/v1/negocios/demo/logo | grep -o '"logo":"[^"]*"'
```

### 1.1 Contrato de Sellito (lo que Hatchway llama)

#### `PUT /negocios/{slug}/logo`: subir o reemplazar

- **El cuerpo es la imagen tal cual.** **No** es un formulario multipart.
- **Header `Content-Type`:** `image/png`, `image/jpeg` o `image/webp`. Cualquier otro valor da `415`.
- **Límites:** máximo **2 MB**, lado mínimo **64 px**, máximo **25 megapíxeles**.
- **Validación:** Sellito revisa el contenido real del archivo, no confía en el header. Un SVG enviado con `image/png` da `422`.
- **Respuesta:** `200` con el objeto `Negocio` completo, igual que `GET /negocios/{slug}`. Si había un logo anterior, se borra.

#### `DELETE /negocios/{slug}/logo`: quitar el logo

Devuelve `200` con el `Negocio`. Llamarlo sin logo no es un error.

#### Errores (formato `{"detail": {"codigo": ...}}`)

| Status | `codigo` | Causa |
|---|---|---|
| 415 | `logo_formato_no_soportado` | El `Content-Type` no es png, jpeg ni webp |
| 422 | `logo_formato_no_soportado` | El header dice imagen, pero el contenido es GIF, BMP u otro formato |
| 422 | `logo_invalido` | No es una imagen o está dañada |
| 422 | `logo_muy_chico` | Un lado mide menos de 64 px |
| 413 | `logo_muy_grande` | Pesa más de 2 MB o tiene más de 25 megapíxeles |
| 404 | `negocio_no_encontrado` | — |
| 401 / 503 | `token_invalido` / `admin_deshabilitada` | Configuración: tratar como ya se hace (`502 "Sellify mal configurado"`) |

#### Campos nuevos en el objeto `Negocio` (en **todas** las respuestas)

```jsonc
{
  "logo": "https://cafe.sellos.plicdreft.com/logos/cafe/3f9a1c0b7d2e.webp",  // NUEVO; null si no tiene
  "tema": {
    "logo_url": "/logos/cafe/3f9a1c0b7d2e.webp",                      // relativo (uso interno de Sellito)
    "iconos_app": { "192": "/logos/cafe/3f9a1c0b7d2e-192.png", "512": "/logos/cafe/3f9a1c0b7d2e-512.png" },
    "color_primario": "#6B3A2A"
  }
}
```

- **Hatchway usa `logo`, la URL absoluta.** Las relativas de `tema` son para la tarjeta de Sellito.
- **El nombre del archivo cambia con cada logo:** se puede cachear la imagen por URL sin riesgo de mostrar una vieja.
- **`logo_url` e `iconos_app` no se pueden mandar en `PATCH`:** el `tema` tiene `extra="forbid"` y da `422`.
  - Hatchway **no debe** reenviar el `tema` completo que recibió en un `PATCH`. Debe mandar solo las claves editables: colores, `icono_sello` y `texto_bienvenida`.
  - Un `PATCH` de colores conserva el logo.

### 1.2 Cliente HTTP (`app/services/sellify.py`)

```python
TIPOS_LOGO = {"image/png", "image/jpeg", "image/webp"}
MAX_LOGO = 2 * 1024 * 1024

def subir_logo(slug: str, datos: bytes, content_type: str) -> dict:
    # Ojo: si el httpx.Client tiene "Content-Type: application/json" como header por defecto,
    # este header lo sobrescribe para esta petición. No usar json= ni files= aquí.
    r = cliente.put(
        f"/negocios/{slug}/logo",
        content=datos,
        headers={"Content-Type": content_type},
        timeout=30,  # el procesamiento de la imagen tarda más que una petición normal
    )
    return _respuesta(r)   # misma traducción de errores que el resto de llamadas

def borrar_logo(slug: str) -> dict:
    return _respuesta(cliente.delete(f"/negocios/{slug}/logo"))
```

### 1.3 Endpoints de Hatchway (`app/routers/sellify.py`)

Los dos van protegidos con `require_api_key`, como el resto del router.

**`PUT /api/sellify/negocios/{slug}/logo`**

- **Entrada:** multipart con un campo `archivo`. Es lo más natural para Flutter (Dio `FormData` + `MultipartFile`). Requiere `python-multipart`; si Hatchway no lo tiene, agregarlo a `requirements.txt`.
- **Validaciones locales antes de llamar a Sellito**, para no reenviar basura:
  1. Determinar el tipo: primero `archivo.content_type`; si viene vacío o como `application/octet-stream`, deducirlo de la extensión (`.png`, `.jpg`, `.jpeg`, `.webp`). Si no es uno de los 3 tipos, responder `415` con `{"detail": {"codigo": "logo_formato_no_soportado"}}`.
  2. Leer como máximo `MAX_LOGO + 1` bytes. Si se pasa, responder `413` con `{"detail": {"codigo": "logo_muy_grande"}}`, **sin llamar a Sellito**.
- **Después:** `sellify.subir_logo(slug, datos, tipo)`.
- **Respuesta:** igual que `GET /api/sellify/negocios/{slug}`, es decir, el `Negocio` de Sellito más los datos locales (`client`, `precio_mensual`). **No guardar nada del logo en la base de Hatchway.** Sellito es la fuente de verdad y `logo` llega en cada `GET`.
- **Errores de Sellito:** se reenvían con el mismo status y `detail` (`413`, `415`, `422`, `404`). Si Sellito está caído, `502`.

```python
@router.put("/negocios/{slug}/logo")
def subir_logo(slug: str, archivo: UploadFile = File(...), db: Session = Depends(get_db)):
    tipo = _tipo_logo(archivo)                      # 415 local si no es png/jpeg/webp
    datos = archivo.file.read(MAX_LOGO + 1)
    if len(datos) > MAX_LOGO:
        raise HTTPException(413, {"codigo": "logo_muy_grande"})
    negocio = sellify.subir_logo(slug, datos, tipo)  # reenvía 4xx de Sellito tal cual
    return _con_datos_locales(db, negocio)
```

**`DELETE /api/sellify/negocios/{slug}/logo`**

Llama a `sellify.borrar_logo(slug)` y responde con el negocio y sus datos locales.

### 1.4 Tests (con `respx` o `httpx.MockTransport` simulando Sellito)

1. **Subida feliz.** Sellito recibe **exactamente los mismos bytes** y el `Content-Type` correcto (verificar `request.content` y `request.headers` en el mock), y la respuesta trae `logo`.
2. **Tipo deducido de la extensión** cuando el multipart llega como `application/octet-stream`.
3. **Archivo `.gif` o `.svg`:** `415` local, **sin** llamada a Sellito (el mock no debe recibir nada).
4. **Archivo de 2 MB + 1 byte:** `413` local, sin llamada a Sellito.
5. **`422 logo_invalido` de Sellito:** se reenvía con su `codigo`.
6. **Sellito caído:** `502`.
7. **`DELETE`:** responde con `logo: null`.
8. **Sin API key de Hatchway:** `401`.

### 1.5 Lo que la app Flutter recibe (la interfaz la diseñas tú)

**Lo que la app manda y recibe:**

| Acción | Llamada | Respuesta |
|---|---|---|
| Subir | `PUT /api/sellify/negocios/{slug}/logo`, `FormData` con `archivo` | Negocio con `logo` (URL) |
| Quitar | `DELETE /api/sellify/negocios/{slug}/logo` | Negocio con `logo: null` |

**Mensajes de error sugeridos**, según el `codigo`:

| `codigo` | Mensaje |
|---|---|
| `logo_formato_no_soportado` | "Usa una imagen PNG, JPG o WebP" |
| `logo_invalido` | "El archivo no es una imagen válida" |
| `logo_muy_chico` | "La imagen es muy chica (mínimo 64 px)" |
| `logo_muy_grande` | "La imagen pesa más de 2 MB" |

**Requisitos (no de diseño):**
- El logo se sube **después** de crear el negocio. El `slug` tiene que existir en Sellito.
- **Vista previa:** con `negocio.logo`. Sellito lo entrega en WebP, que Flutter desktop muestra sin problema.
- **Texto de ayuda:** *"PNG con fondo transparente, cuadrado, mínimo 512 px. Máximo 2 MB."*
- **Cartel (C.3):** si `negocio.logo` no es null, va arriba del nombre del negocio, **nunca encima del QR ni dentro de su zona en blanco**.
  - El paquete `pdf` no dibuja WebP directamente: descargar la imagen y decodificarla con el paquete `image` (convertir a PNG) antes de `pw.MemoryImage`.
  - Si la descarga falla, generar el cartel sin logo; nunca debe fallar por eso.

### 1.6 Probar contra producción (después de que el usuario despliegue)

1. Desde la app, subir un logo al negocio de prueba.
2. `GET /api/sellify/negocios/{slug}` debe traer `logo` con una URL `https://{slug}.sellos.plicdreft.com/logos/...`.
3. Abrir esa URL en el navegador: debe verse el logo.
4. Abrir `https://{slug}.sellos.plicdreft.com` en un celular: el logo aparece en el encabezado de la tarjeta.

Si el paso 1 da `404` con `{"detail": "Not Found"}`, sin `codigo` (a diferencia de `negocio_no_encontrado`), la versión nueva
de Sellito todavía no está desplegada.

---

## 2. Paquete Pro: decisiones tomadas (sin implementar)

> **Hatchway: no implementar nada de esta parte todavía.** El agente de Sellito publicará el contrato **v1.4**
> cuando el backend esté listo. Los nombres de campos de abajo son tentativos.

### 2.1 Decisiones del usuario (2026-12-03)

1. **Quién edita la apariencia:** **solo el usuario, desde Hatchway.** El dueño del negocio no la edita desde su panel.
2. **Formas y fondos:** el set completo, **más un fondo con patrón propio** subido como imagen.
3. **Qué va en cada paquete:**

| | Básico | Pro |
|---|---|---|
| Logo | ✅ | ✅ |
| Emoji del sello (`icono_sello`) | ✅ (se mueve a Básico) | ✅ |
| Colores, premios, texto de bienvenida | ✅ | ✅ |
| Forma del sello | — | ✅ |
| Logo como sello | — | ✅ |
| Fondo degradado, patrón o **imagen propia** | — | ✅ |
| Textos propios (premio ganado, cartel) | — | ✅ |

### 2.2 Qué va a incluir v1.4 (tentativo)

- **`tema.forma_sello`:** `circulo` (por defecto), `cuadrado`, `estrella`, `corazon` o `hexagono`.
- **`tema.contenido_sello`:** `icono` (por defecto) o `logo`. Elegir `logo` requiere tener logo.
- **`tema.fondo`:**
  - `{tipo: "liso"}`, que usa `color_secundario`;
  - `{tipo: "degradado", color_2: "#RRGGBB"}`;
  - `{tipo: "patron"}`, el ícono del sello repetido muy tenue;
  - `{tipo: "imagen"}`, el patrón propio.
- **Fondo con imagen propia:** `PUT` y `DELETE /negocios/{slug}/fondo`, mismo mecanismo que el logo:
  - cuerpo = la imagen, en JPEG, PNG o WebP;
  - máximo 2 MB y contenido validado;
  - se convierte a WebP de máximo 1024 px, con nombre nuevo en cada subida.
  - Sellito pone encima una capa semitransparente del color de fondo, para que los sellos y el texto sigan leyéndose sobre cualquier imagen.
- **`tema.texto_premio_ganado`** y **`tema.texto_cartel`**.
- **Restricción por paquete:** si el negocio es `basico` y se intentan fijar opciones de Pro, Sellito responde `422 requiere_plan` con `{"plan_minimo": "pro"}`. Bajar de paquete no borra nada; las opciones de Pro simplemente dejan de aplicarse.

**Estimado de Sellito:** de 3 a 4 días. El fondo con imagen propia suma alrededor de 1 día a los 2–3 originales: reutiliza la validación del logo, pero necesita la capa de legibilidad y su propio test visual.

### 2.3 Qué hará Hatchway después (C.5, cuando salga v1.4)

- **Editor de apariencia con vista previa de la tarjeta:**
  - forma del sello;
  - "Usar el logo como sello";
  - fondo, incluido "Subir imagen";
  - textos.
- **Opciones bloqueadas** con *"Disponible en Pro"* cuando `negocio.plan == "basico"`.

---

## 3. Orden

| Paso | Quién | Estado |
|---|---|---|
| 1. Logo en Sellito (v1.3) | Sellito | ✅ Hecho |
| 2. Desplegar Sellito con el logo | Usuario | **Pendiente** |
| 3. **C.4: logo en Hatchway** (secciones 1.2–1.5) | Hatchway | **Empezar ya**, con el stub |
| 4. Probar C.4 contra producción (sección 1.6) | Hatchway + usuario | Después de 2 y 3 |
| 5. Pro en Sellito (v1.4) | Sellito | Siguiente, 3–4 días |
| 6. C.5: editor de apariencia | Hatchway | Después de 5 |
