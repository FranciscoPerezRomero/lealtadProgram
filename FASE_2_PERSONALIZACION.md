# Fase 2: personalización por paquete (logo, sello y fondo)

> **Para:** el agente que trabaja en `~/Projects/hatchway`, y el usuario.
> **Fecha:** 2026-12-03. **Contrato de la API de admin: v1.3**, que agrega el logo. Lo anterior (v1.2) no cambia.
> **Marca:** todo texto visible dice **"Sellito"**.

---

## 0. Por qué existe esta fase

Los paquetes que se venden ([`SELLiFY_PLAN.md`](SELLiFY_PLAN.md), "Modelo de Venta") prometen más de lo que hoy se entrega:

| Paquete | Promete | Estado |
|---|---|---|
| **Básico** | Logo, colores, premio personalizado, QR impreso | **El logo está listo en Sellito (parte 1).** Falta el botón en Hatchway |
| **Pro** | Básico + ícono de sello, fondo, textos personalizados | Propuesta en la parte 2, pendiente de que el usuario la apruebe |
| **Premium** | Pro + métricas avanzadas | Fase 3 de Sellito (no entra aquí) |

---

## 1. Logo (Básico). Sellito ✅ listo; falta Hatchway

### Decisión: **no usar Cloudinary**

El logo se guarda **en el propio VPS, dentro de Sellito**, y Hatchway solo lo sube por la API de admin. Razones:

- **La infraestructura ya existe:** la carpeta `/srv/sellify/logos`, el permiso de escritura del servicio y Nginx sirviendo `/logos/` con caché.
- **No agrega cuentas, llaves, límites de plan gratuito ni dependencias externas.** El presupuesto es $0 y es una cosa menos que puede fallar.
- **Sellito procesa la imagen**, porque los íconos de la app tienen que estar en su mismo dominio. Al recibirla:
  - la valida por su contenido;
  - le quita los metadatos;
  - la reduce;
  - y genera los íconos para "Agregar a pantalla de inicio".

**Hatchway no necesita Cloudinary para esto.** Si Cloudinary se usa en otras partes de Hatchway, como el portafolio, no importa: el logo de Sellito no pasa por ahí.

### Contrato v1.3

#### `PUT /negocios/{slug}/logo`: subir o reemplazar

- **El cuerpo es la imagen tal cual**, no un formulario multipart.
- **Header `Content-Type`:** `image/png`, `image/jpeg` o `image/webp`.
- **Límites:**
  - peso máximo **2 MB**;
  - lado mínimo **64 px**;
  - máximo **25 megapíxeles**.
- **Recomendado para el usuario:** PNG con fondo transparente, cuadrado, de 512 px o más.
- **Respuesta:** `200` con el objeto `Negocio` completo.
- **Si ya había logo,** el anterior se borra.

```python
# Hatchway (httpx síncrono)
r = cliente.put(
    f"/negocios/{slug}/logo",
    content=archivo_bytes,
    headers={"Content-Type": "image/png"},   # según la extensión elegida en file_picker
)
```

**Errores** (formato `{"detail": {"codigo": ...}}`):

| Status | `codigo` | Mensaje sugerido en la app |
|---|---|---|
| 415 | `logo_formato_no_soportado` | "Usa PNG, JPG o WebP" (es el caso de SVG, GIF y PDF) |
| 422 | `logo_formato_no_soportado` | Igual. El archivo dice ser PNG pero es otro formato |
| 422 | `logo_invalido` | "El archivo no es una imagen válida" |
| 422 | `logo_muy_chico` | "La imagen es muy chica (mínimo 64 px)" |
| 413 | `logo_muy_grande` | "Máximo 2 MB" |
| 404 | `negocio_no_encontrado` | — |

#### `DELETE /negocios/{slug}/logo`: quitar el logo

Devuelve `200` con el `Negocio` actualizado.

#### Cambios en el objeto `Negocio`

```jsonc
{
  "logo": "https://cafe.sellos.plicdreft.com/logos/cafe/3f9a1c0b7d2e.webp",  // NUEVO; null si no tiene
  "tema": {
    "logo_url": "/logos/cafe/3f9a1c0b7d2e.webp",              // relativo; lo usa la tarjeta
    "iconos_app": { "192": "/logos/cafe/…-192.png", "512": "/logos/cafe/…-512.png" },
    "color_primario": "#6B3A2A"
    // ...
  }
}
```

- **`logo` (absoluta) es la que usa Hatchway:** para mostrarlo y para el cartel, porque `pdf` la descarga con `http`.
- **El nombre del archivo cambia con cada logo**, así que se puede cachear sin miedo a mostrar uno viejo.
- **`logo_url` e `iconos_app` no se pueden fijar con `PATCH`** (da `422`). Solo cambian con `PUT` o `DELETE /logo`. Al editar los colores con `PATCH`, el logo se conserva.

### Qué ve el cliente final con el logo

- **Tarjeta:** el logo aparece en el encabezado, sobre el nombre del negocio.
- **App en la pantalla de inicio (Android e iOS):** el ícono es el logo sobre un cuadrado blanco.
- **Pestaña del navegador:** el logo.

### C.4: lo que tiene que hacer Hatchway

1. **Cliente HTTP:**
   - `subir_logo(slug, bytes, content_type)` → `PUT`;
   - `borrar_logo(slug)` → `DELETE`;
   - reenviar los errores con su `codigo`, como el resto.
2. **Router de Hatchway:** `PUT` y `DELETE /api/sellify/negocios/{slug}/logo`, protegidos con `require_api_key`, que reenvían los bytes tal cual.
   - Si la app manda multipart, Hatchway lo convierte a bytes antes de llamar a Sellito.
   - Validar en Hatchway que no pase de 2 MB, para no reenviar archivos enormes.
3. **App Flutter:**
   - En el detalle del negocio, pestaña **Configuración**: bloque **"Logo"** con vista previa (`Image.network(negocio.logo)`), botón **"Subir logo"** (`file_picker` filtrado a png, jpg, jpeg y webp) y botón **"Quitar"** con confirmación.
   - En el **asistente de alta**, el logo es **opcional y va después del alta**: el negocio tiene que existir antes de subirlo. En la pantalla de resultado, botón "Subir logo".
   - Texto de ayuda: *"PNG con fondo transparente, cuadrado, mínimo 512 px. Máximo 2 MB."*
4. **Cartel (C.3):** si `negocio.logo` no es null, ponerlo arriba del nombre. **Nunca encima del QR.**
5. **Tests con el stub:**
   - subida feliz;
   - `415` y `422` reenviados con su `codigo`;
   - archivo de más de 2 MB rechazado en Hatchway sin llamar a Sellito;
   - borrado.

**Para probar contra producción:** usa el negocio `demo` o el que ya creaste. Cuando el usuario despliegue este cambio, el logo se ve al abrir `https://<slug>.sellos.plicdreft.com`.

---

## 2. Paquete Pro: forma del sello, fondo y textos (PROPUESTA, sin implementar)

> **Hatchway no debe implementar nada de esta parte** hasta que el usuario apruebe las decisiones de la sección 2.3
> y Sellito publique el contrato v1.4.

### 2.1 Qué incluiría

**Forma del sello (`tema.forma_sello`):** `circulo` (por defecto), `cuadrado` (redondeado), `estrella`, `corazon` y `hexagono`. Se dibujan con CSS y SVG, sin imágenes.

**Contenido del sello lleno (`tema.contenido_sello`):**
- `icono`: el emoji de `icono_sello`, como hoy;
- `logo`: el logo del negocio dentro del sello. Requiere tener logo.

**Fondo de la tarjeta (`tema.fondo`):**
- `{tipo: "liso"}`, que usa `color_secundario`, como hoy;
- `{tipo: "degradado", color_2: "#RRGGBB"}`;
- `{tipo: "patron"}`, que repite el ícono del sello con muy poca opacidad.

**Textos propios:**
- `texto_bienvenida`, que ya existe;
- `texto_premio_ganado`, el mensaje al ganar, por ejemplo *"¡Te ganaste tu café, {nombre}!"*;
- `texto_cartel`, la frase del cartel.

**Respetar el paquete:**
- **Sellito:** si el negocio es `basico` y se intentan fijar opciones de Pro, responde `422 requiere_plan` con `{"plan_minimo": "pro"}`.
- **Bajar de paquete no borra la configuración:** Sellito deja de aplicar las opciones de Pro y la tarjeta vuelve a verse Básica.
- **Hatchway:** muestra esas opciones bloqueadas con la etiqueta *"Disponible en Pro"*. Ayuda a vender la mejora.

### 2.2 Qué haría Hatchway en su momento (C.5)

- **Editor de apariencia con vista previa en vivo de la tarjeta:**
  - selector de forma (5 botones con el dibujo de cada forma);
  - interruptor "Usar el logo como sello";
  - selector de fondo;
  - campos de texto.
- **Las opciones bloqueadas según `negocio.plan`.**

### 2.3 Decisiones pendientes del usuario

1. **¿Quién edita la apariencia?** Recomendado: **solo Hatchway**, es decir, el usuario. El autoservicio del dueño desde su panel puede quedar como extra de Premium más adelante.
2. **¿Las 5 formas y los 3 tipos de fondo están bien?** ¿Se quita o se agrega alguno?
3. **¿El emoji del sello pasa a Básico?** Ya existe y no cuesta nada. Pro se quedaría con forma, fondo, logo como sello y textos propios.

---

## 3. Orden

| Paso | Quién | Estado |
|---|---|---|
| 1. Logo en Sellito (contrato v1.3) | Sellito | ✅ Hecho y probado (13 pruebas). **Falta desplegarlo** (lo hace el usuario) |
| 2. C.4: logo en Hatchway | Hatchway | Pendiente. Se puede empezar ya contra el stub con este contrato |
| 3. Decisiones de la sección 2.3 | Usuario | Pendiente |
| 4. Pro en Sellito (contrato v1.4) | Sellito | Después de 3 |
| 5. C.5: editor de apariencia en Hatchway | Hatchway | Después de 4 |
| 6. Premium: métricas (Fase 3 de Sellito + Fase D de Hatchway) | Ambos | Después |
