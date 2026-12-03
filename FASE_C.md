# Fase C — Módulo "Sellos" en Hatchway (v2, con varias recompensas)

> **Para:** el agente que trabaja en `~/Projects/hatchway`.
> **Fecha:** 2026-12-03. Este documento **reemplaza** la sección "Fase C" de
> `PLAN_INTEGRACION_HATCHWAY.md`. El resto del plan (Fase A, contrato de la Fase B, Fase D, cobro) sigue vigente.
> **Marca:** todo texto visible dice **"Sellito"**. "Sellify" es solo el nombre interno (código, variables, rutas).

---

## 0. Estado y qué cambió respecto al plan

| # | Tema | Estado / impacto en Hatchway |
|---|---|---|
| 1 | **Fase B (API de admin) + B.2 (recompensas)** | ✅ **En producción desde 2026-12-03**, probada en celular con el negocio `demo`. Ya se puede probar la Fase C contra la API real |
| 2 | Contrato **v1.2** (sección 2): campo `recompensas` | Usarlo desde el inicio; el formato viejo (`premio` + `meta_sellos`) también funciona |
| 3 | Contrato v1.1: `tema.icono_sello`, `tema.texto_bienvenida`, certificado `ninguno`, errores `401 token_invalido` / `503 admin_deshabilitada`, `PATCH` acepta `pagado_hasta` | Usar estos nombres |
| 4 | Fase A en producción (verificado 2026-12-02: `401` en clients/payments/price-catalog/quotes, `/docs` en `404`) | Ya no bloquea la Fase C |
| 5 | Pendiente de la Fase A: `/api/projects/` público todavía **incluye** `client_id` y `requirements` (vacíos hoy) | Quitarlos del schema público antes de desplegar la Fase C |

**Token:** `SELLIFY_ADMIN_TOKEN` ya está configurado en Sellify. El usuario lo copia al `.env` de Hatchway en el
VPS. **Nunca** escribirlo en el repo, en logs ni en mensajes.

---

## 1. Recompensas escalonadas

### Cómo funciona para el cliente final

Una sola tarjeta, con premios en el camino. Ejemplo de "Cafetería Lupita":

```
 ●  ●  ○  ○  ○  ○  ○  ○  ○  ○
       ▲                    ▲
  2 sellos: sticker    10 sellos: refresco   ← la última es la "meta"
```

- Al llegar a **2** sellos, el sticker queda **disponible**. El cajero lo entrega y lo marca como
  canjeado. **No se descuentan sellos**: el cliente sigue sumando hacia el 10.
- Al llegar a **10** (la meta), canjea el refresco: se descuentan 10 sellos y empieza una vuelta nueva,
  con todos los premios intermedios disponibles otra vez.
- Cada premio intermedio se puede canjear **una vez por vuelta**.
- Si el cliente canjea la meta sin haber reclamado un premio intermedio, ese premio se pierde en esa
  vuelta. El panel del cajero (en Sellify) avisa antes de canjear la meta.

### Reglas (las valida Sellify; Hatchway debe validarlas también en el formulario)

- De **1 a 5** recompensas por negocio.
- `sellos`: enteros de **1 a 50**, **estrictamente crecientes**, sin repetidos.
- `premio`: texto de **1 a 80** caracteres.
- La **última** recompensa es la meta: su `sellos` **es** `meta_sellos` y su `premio` **es** `premio`.
- Un negocio con una sola recompensa funciona exactamente igual que antes.

### Cambiar las recompensas de un negocio que ya opera

Se puede, pero afecta a tarjetas que ya están a medias. La app debe mostrar esta confirmación antes de
guardar: *"Los clientes conservan sus sellos. Si bajas la meta, quienes ya la alcanzaron podrán canjear de
inmediato."*

---

## 2. Contrato de la API de admin v1.2 (en producción)

### Objeto `Negocio` (campos nuevos o cambiados)

```jsonc
{
  "slug": "cafeteria-lupita",
  "meta_sellos": 10,                       // = recompensas[-1].sellos
  "premio": "1 refresco",                  // = recompensas[-1].premio
  "recompensas": [                         // NUEVO, siempre presente, ordenado por sellos
    { "sellos": 2,  "premio": "1 sticker" },
    { "sellos": 10, "premio": "1 refresco" }
  ],
  "metricas": { "clientes": 41, "sellos_30d": 220, "canjes_30d": 18 }  // canjes incluye intermedios
  // ...resto igual que v1.1
}
```

### `POST /negocios` y `PATCH /negocios/{slug}`

- Aceptan `recompensas` (lista completa; en el `PATCH` **reemplaza** la lista, no se fusiona).
- Siguen aceptando `premio` + `meta_sellos` sin `recompensas` (= una sola recompensa; en el alta,
  `meta_sellos` vale 10 si no se manda). Mandar `recompensas` **junto con** `premio` o `meta_sellos` →
  `422 datos_invalidos`.
- Lista inválida (vacía, más de 5, no creciente, fuera de 1–50, premio vacío o de más de 80, campos extra) →
  `422 datos_invalidos`. `"recompensas": null` en el `PATCH` → `422`.
- `PATCH {"premio": "..."}` cambia solo el premio de la meta y conserva los intermedios.
- `PATCH {"meta_sellos": n}` cuando hay un premio intermedio con `sellos >= n` → `422 datos_invalidos`.

**Ejemplo de alta:**
```json
{
  "slug": "cafeteria-lupita",
  "nombre": "Cafetería Lupita",
  "email_dueno": "lupita@correo.mx",
  "recompensas": [
    { "sellos": 2,  "premio": "1 sticker" },
    { "sellos": 10, "premio": "1 refresco" }
  ],
  "horas_entre_sellos": 4,
  "tema": { "color_primario": "#6B3A2A", "icono_sello": "☕" }
}
```

### Lo que ya hace Sellify (no lo implementa Hatchway)

- La tarjeta del cliente marca cada sello con premio (🎁 / ✓) y lista los premios con su estado.
- El panel del cajero muestra un botón por premio disponible y avisa si canjear la meta hace perder un intermedio.
- Cada canje queda en el historial con el premio entregado.
- La página pública y el cartel del CLI listan todas las recompensas.

---

## 3. C.1 Backend de Hatchway

**Config** (`.env`): `SELLIFY_ADMIN_URL=http://127.0.0.1:8050/api/admin/v1` y `SELLIFY_ADMIN_TOKEN=...`.

**Cliente HTTP** `app/services/sellify.py`: `httpx.Client` **síncrono** (Hatchway es síncrono),
timeout 10 s, header `Authorization: Bearer <token>`. Traducción de errores:
- Sellify caído o timeout → `502 {"detail": "Sellify no responde"}`.
- `4xx` de Sellify → mismo status y mismo `detail` (la app muestra el `codigo`).
- `401`/`503` de Sellify → loguear como error de configuración (token mal copiado o no puesto) y responder
  `502 {"detail": "Sellify mal configurado"}`. No reenviar un `401` a la app de escritorio: lo
  confundiría con su propia API key.

**Modelo nuevo** `app/models/sellify_negocio.py` (migración Alembic):
```
sellify_negocios
  id               PK
  client_id        FK clients.id, ON DELETE RESTRICT, NOT NULL
  slug             TEXT UNIQUE NOT NULL     -- llave hacia Sellify
  precio_mensual   NUMERIC(10,2) NOT NULL   -- lo que se le cobra a ESTE negocio
  notas            TEXT NULL
  created_at       TIMESTAMP
```
Hatchway guarda solo lo **comercial**. Estado, vencimiento, plan, recompensas y métricas son de Sellify y se
leen en vivo; **no duplicarlos**.

**Cambios a `Payment`** (misma migración):
```
  sellify_negocio_id   FK sellify_negocios.id, ON DELETE SET NULL, NULL
  cubre_hasta          DATE NULL      -- hasta qué fecha extiende el servicio este pago
  metodo               TEXT NULL      -- transferencia | efectivo | otro
  referencia           TEXT NULL      -- p. ej. clave de rastreo SPEI
  sincronizado         BOOLEAN NOT NULL DEFAULT true   -- false si Sellify no respondió
```

**Router** `app/routers/sellify.py`, prefix `/api/sellify`, **protegido con `require_api_key`**:

| Método | Ruta | Hace |
|---|---|---|
| GET | `/negocios` | Lista de Sellify + datos locales (`client`, `precio_mensual`) unidos por `slug` |
| GET | `/negocios/{slug}` | Igual, un negocio + sus `Payment` |
| POST | `/negocios` | Body: datos de Sellify (con `recompensas`) + `client_id` (o `nuevo_cliente`) + `precio_mensual`. Llama a Sellify; si da 201, guarda `sellify_negocios`. Devuelve `{negocio, dueno}` **sin persistir la contraseña** |
| POST | `/negocios/vincular` | `{slug, client_id, precio_mensual}`: vincula un negocio que ya existe en Sellify (p. ej. `demo`) |
| PATCH | `/negocios/{slug}` | Campos de Sellify → se reenvían; `precio_mensual`, `notas`, `client_id` → local |
| POST | `/negocios/{slug}/pagos` | `{amount, date, cubre_hasta, metodo, referencia}`. Crea `Payment(status="pagado", label="Sellito – <mes año>")` y llama `POST /pago` con `referencia="hatchway-payment-<id>"`. Si Sellify falla → `sincronizado=false`, responde 200 con aviso |
| POST | `/pagos/{payment_id}/sincronizar` | Reintenta un pago con `sincronizado=false` |
| POST | `/negocios/{slug}/activar` · `/desactivar` | Reenvía |
| POST | `/negocios/{slug}/usuarios` · `/usuarios/reset-password` | Reenvía (devuelve contraseña temporal; **no persistir**) |
| POST | `/negocios/{slug}/certificado` | Reenvía |

**Alta con falla a medias:** si Sellify crea el negocio pero falla la escritura local, devolver igualmente
las credenciales (no se pueden recuperar después) y loguear el error. Un reintento daría `409 slug_ocupado`:
la app ofrece entonces "Vincular negocio existente".

**Regla de `cubre_hasta`:** la app sugiere `max(pagado_hasta actual, hoy) + 1 mes` (mismo día del mes
siguiente); el usuario puede editarla (p. ej. pago de 3 meses). Sellify nunca reduce la fecha con `/pago`.

**Borrar o editar un pago ya sincronizado no revierte Sellify.** La app lo advierte. Para corregir:
`PATCH` con `pagado_hasta`.

**Tests** (`httpx.MockTransport` o `respx` simulando Sellify):
- alta feliz con 2 recompensas y alta con `premio`/`meta_sellos` (formato viejo);
- `409 slug_ocupado` → la respuesta permite vincular;
- `422` de recompensas inválidas se reenvía con su `codigo`;
- Sellify caído en un pago → `sincronizado=false`, y el reintento lo pasa a `true`;
- Sellify responde `401` → Hatchway responde `502 "Sellify mal configurado"`;
- sin API key de Hatchway → `401`.

---

## 4. C.2 App Flutter

Seguir los patrones existentes: `lib/api/*_api.dart` (Dio), `lib/state/*_store.dart` (provider),
`lib/screens/`, `lib/models/`.

1. `lib/api/sellify_api.dart`, `lib/models/sellify_negocio.dart` (con `List<Recompensa> recompensas`),
   `lib/state/sellify_store.dart`.
2. **Sidebar:** nuevo ítem **"Sellos"**.
3. **Lista (`sellos_screen.dart`):** nombre, cliente, chip de estado (al día verde, por vencer ámbar,
   vencido rojo, inactivo gris, demo azul), `pagado_hasta`, precio, clientes y sellos de 30 días.
   Filtro por estado. Botón **"Nuevo negocio"**.
4. **Asistente "Nuevo negocio"** (3 pasos):
   1. **Cliente:** elegir uno existente o crearlo (nombre, teléfono, correo).
   2. **Negocio:** nombre → slug autogenerado (minúsculas, sin acentos, espacios → `-`, validar con la regex,
      vista previa `https://<slug>.sellos.plicdreft.com`), **editor de recompensas**, horas entre sellos (4),
      plan, precio mensual, colores (3 selectores) + emoji, texto de bienvenida, datos legales.
   3. **Primer pago (opcional):** monto, método, referencia, `cubre_hasta`.
5. **Editor de recompensas** (widget reutilizable, `recompensas_editor.dart`):
   - Arranca con **una fila**: `10 sellos → [premio]`.
   - Cada fila: número de sellos + texto del premio + botón quitar. Botón **"Agregar premio intermedio"**
     (oculto al llegar a 5).
   - Se ordena solo por número de sellos. Errores en línea: repetido, fuera de 1–50, premio vacío o > 80.
   - Debajo, **vista previa de la tarjeta**: `meta_sellos` círculos con 🎁 y el nombre del premio en
     cada sello que tiene recompensa. Es lo que convence al dueño en la venta.
   - Atajos opcionales (plantillas): "Solo meta (10)", "Cada 5 (5 y 10)", "Bienvenida (2 y 10)".
6. **Resultado del alta** (pantalla clave para la venta):
   - URL del negocio + estado del certificado (spinner "Activando HTTPS…" consultando cada 5 s hasta
     `listo`; si `error`, botón **Reintentar**).
   - Credenciales del dueño: correo + contraseña temporal, botón **Copiar** y botón **"Enviar por WhatsApp"**
     (`https://wa.me/52<tel>?text=...` con la URL del panel `/panel`, el correo y la contraseña).
   - Aviso visible: *"Esta contraseña no se volverá a mostrar."*
   - Vista previa del QR y botón **Cartel** (pantalla de C.3), habilitado cuando `certificado == "listo"`.
7. **Detalle (`sello_detail_screen.dart`)**, con pestañas:
   - **Resumen:** estado, vencimiento, métricas, recompensas, URL (abrir), activar/desactivar con confirmación.
   - **Configuración:** campos de Sellify (con el mismo editor de recompensas y la confirmación de la
     sección 1) + precio y notas.
   - **Pagos:** historial, **"Registrar pago"** (monto prellenado con `precio_mensual`, `cubre_hasta`
     sugerido), badge "No sincronizado" con reintento.
   - **Accesos:** crear cajero y resetear contraseña (misma pantalla de credenciales que el alta).
   - **QR y cartel:** ver C.3.
8. **`client_detail_screen.dart`:** si el cliente tiene negocios de Sellito, sección "Sellos" con enlace al detalle.

---

## 5. C.3 QR y cartel (se generan en Hatchway, sin llamar a Sellify)

Reutilizar `pdf` y `printing` (ya los usa `lib/services/quote_pdf_service.dart`). El QR se dibuja con
`pw.BarcodeWidget(barcode: Barcode.qrCode(...))`: **no agregar dependencias** para el PDF.

**Servicio** `lib/services/sellify_cartel_service.dart`:
`Future<Uint8List> generarCartel(SellifyNegocio n, FormatoCartel f)`.

**Reglas del QR (no se pueden romper):**
- Codifica **exactamente** `negocio.url`, sin ruta, query ni parámetros. Si cambia, todos los carteles
  impresos dejan de servir.
- Corrección de errores **nivel M**.
- **Negro sobre blanco** siempre. Los colores del negocio van en el marco y los textos, nunca en el QR.
- **Zona en blanco de 4 módulos** alrededor, sin nada encima. **Sin logo** sobre el QR.
- Tamaño mínimo impreso: **5 cm** en el cartel y **3 cm** en la calcomanía.

**Formatos:**

| Formato | Medida | Uso |
|---|---|---|
| Cartel | A5 vertical (148 × 210 mm) | Mostrador o pared. QR de 9–10 cm |
| Calcomanía | 6 × 6 cm, 6 por hoja carta | Caja, mesas |
| Imagen | PNG 1080 × 1350 px (`Printing.raster`) | Estados de WhatsApp, Instagram |
| **QR solo** | **SVG** + **PNG 2000 × 2000 px** | Diseños propios (Canva, Illustrator, imprenta) |

**QR solo:** fondo **blanco** (no transparente), con la zona en blanco ya incluida. SVG con
`Barcode.qrCode().toSvg(url, ...)` del paquete `barcode` (declararlo explícito en `pubspec.yaml`).
Archivos: `qr-<slug>.svg` y `qr-<slug>.png`. Nota junto a los botones: *"Al diseñar: no cambies los colores
del QR, no le pongas nada encima, imprímelo de al menos 3 cm."*

**Texto de recompensas en el cartel y la imagen:**
- **Una** recompensa: "Junta **10** sellos y llévate **1 refresco**".
- **Varias:** título "Junta sellos y gana" y una línea por premio: "**2** sellos → 1 sticker",
  "**10** sellos → 1 refresco" (la meta más grande y en el color primario). Con 4–5 premios, reducir la
  fuente; **nunca** achicar el QR por debajo de 9 cm para que quepa el texto. (Referencia: el cartel del CLI
  de Sellify ya lo hace así y con 5 premios cabe en A5.)
- Calcomanía: solo el QR, el nombre y "Escanea para tu tarjeta" (no caben las recompensas).

**Diseño del cartel A5** (de arriba abajo): emoji + nombre del negocio (color primario) · bloque de
recompensas · QR centrado · "Escanea con la cámara de tu celular" · URL en texto pequeño · pie:
"Tarjeta digital por Sellito". Fondo `color_secundario`, textos `color_texto`, recuadro blanco del QR intacto.

**Acciones:** Imprimir (`Printing.layoutPdf`), Guardar PDF/PNG (`file_picker`), Compartir PNG por WhatsApp.

**Protecciones:**
- `certificado != "listo"` → aviso *"El HTTPS aún no está activo: el QR abrirá un error."* e Imprimir
  deshabilitado (la vista previa sí se permite).
- Negocio `inactivo` → aviso antes de imprimir.
- **Test** `test/sellify_cartel_test.dart`: generar el PDF de un negocio con **1** y con **5** recompensas,
  rasterizar y decodificar el QR (`zxing2` en `dev_dependencies`): debe dar exactamente `negocio.url`, y
  con 5 recompensas el QR no debe medir menos de 9 cm.
- **Prueba manual obligatoria** antes del primer cartel entregado: imprimir y escanear con un iPhone y un
  Android de gama baja.

---

## 6. Orden de trabajo

| Paso | Quién | Estado |
|---|---|---|
| 0. Quitar `client_id`/`requirements` de `/api/projects/` público | Hatchway | Pendiente |
| 1. C.3 QR y cartel (con 1 y con varias recompensas) | Hatchway | Pendiente |
| 2. C.1 modelo, migración, cliente HTTP, router y tests con stub (contrato v1.2) | Hatchway | Pendiente |
| 3. C.2 pantallas Flutter, incluido el editor de recompensas | Hatchway | Pendiente |
| 4. B.2 recompensas en Sellify | Sellify | ✅ En producción |
| 5. Fase B en el VPS (token en el `.env` de Sellify) | Usuario | ✅ Hecho; falta copiarlo al `.env` de Hatchway |
| 6. Probar la Fase C contra la Fase B real | Hatchway + usuario | Se puede en cuanto 2 y 3 estén listos |
| 7. Desplegar la Fase C | Usuario | Después de 0 y 6 |

**Para probar contra la API real sin tocar negocios reales:** usar el negocio `demo` (ya tiene 2 recompensas:
3 sellos → galleta, 10 → café) y, para altas, un slug de prueba que luego se desactiva.

---

## 7. Criterio de terminado

Desde la app de escritorio se puede:

- [ ] Dar de alta un negocio con **2 o más recompensas** y ver la vista previa de la tarjeta
- [ ] Ver su certificado pasar a `listo` y abrir su URL
- [ ] Entregar las credenciales del dueño por WhatsApp
- [ ] Generar e imprimir el cartel con todas las recompensas y un QR que abre la URL correcta
- [ ] Descargar el QR solo en SVG y PNG
- [ ] Cambiar las recompensas de un negocio existente (con la confirmación)
- [ ] Registrar un pago que extiende `pagado_hasta` en Sellify, y reintentar uno no sincronizado
- [ ] Vincular el negocio `demo` existente
- [ ] Crear un cajero y resetear una contraseña

El CLI de Sellify queda solo como respaldo.
