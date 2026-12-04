# Siguiente paso: paquete intermedio ($400) y preparar el Premium ($500)

> **Para:** el usuario, el agente de Sellito (backend y tarjeta) y el agente de Hatchway (interfaz).
> **Fecha:** 2026-12-04. Introduce el **contrato v1.4** de la API de admin. Lo vigente hoy (v1.3) está en
> [`SELLITO_HATCHWAY.md`](SELLITO_HATCHWAY.md).
> **Estado:** decisiones tomadas por el usuario; **sin implementar**. Hatchway no empieza la C.5 hasta que
> Sellito publique v1.4 (al terminar el bloque 1).

---

## 1. Los paquetes, tal como se están vendiendo

Esta es la versión que el usuario le explicó al vendedor, así que es **la que manda**: lo que se prometió es lo que se entrega.

| | **Básico — $300/mes** | **Pro — $400/mes** | **Premium — $500/mes** |
|---|---|---|---|
| Página con los colores del negocio | ✅ | ✅ | ✅ |
| Panel para escanear y dar sellos | ✅ | ✅ | ✅ |
| Tarjeta digital del cliente | ✅ con **sello predefinido** (★) | ✅ | ✅ |
| Premios (incluidos los intermedios) | ✅ | ✅ | ✅ |
| QR impreso para caja o barra | ✅ **diseño estándar** | ✅ con su marca (logo y colores) | ✅ |
| **Sello personalizado** (emoji o **imagen PNG**) | — | ✅ | ✅ |
| **Logo** del negocio | — | ✅ | ✅ |
| **Textos personalizados** | — | ✅ | ✅ |
| **Métricas del día** | — | ✅ | ✅ |
| **Métricas avanzadas** | — | — | ✅ |
| **Atención preferencial** | — | — | ✅ (servicio, no software) |
| **Diseño de QR para stand temático** | — | — | ✅ (servicio de diseño con el "QR solo" de Hatchway) |

**Instalación:** el plan anterior cobraba $1,000, $1,500 y $2,500. **El usuario tiene que confirmar si se mantiene.**

### Diferencias con lo construido hasta hoy

1. **El logo hoy está disponible para todos los planes.** Pasa a ser de **Pro**, porque así se vendió y es uno de los motivos para subir de paquete.
2. **El emoji del sello y el texto de bienvenida** hoy se pueden poner en cualquier negocio. Pasan a **Pro**, porque el Básico tiene un sello predefinido y no lleva textos propios.
3. **Las métricas del día** ya existen en el panel del dueño (clientes nuevos, sellos y canjes de hoy, total de clientes), pero hoy las ve cualquier negocio. Pasan a **Pro**.
4. **Hoy el plan no limita nada:** el campo `plan` existe pero no se usa. Este es el cambio de fondo.

> Decisión anterior que queda **reemplazada**: "el emoji pasa a Básico" (2026-12-03). Con la explicación al
> vendedor, el Básico lleva el sello predefinido.

---

## 2. Bloque 1: paquete Pro (Sellito; estimado de 2 a 3 días)

### 2.1 Restricción por plan

- **Una sola tabla de funciones por plan** en Sellito (`app/services/planes.py`):

| Función | básico | pro | premium |
|---|:-:|:-:|:-:|
| `logo` | | ✅ | ✅ |
| `sello_personalizado` | | ✅ | ✅ |
| `textos_personalizados` | | ✅ | ✅ |
| `metricas_dia` | | ✅ | ✅ |
| `metricas_avanzadas` | | | ✅ |

- **El negocio `demo` tiene todo**, porque sirve para vender.
- **Al guardar** (API de admin): fijar una opción que el plan no incluye responde
  `422 {"codigo":"requiere_plan","funcion":"logo","plan_minimo":"pro"}`. Aplica a:
  - subir el logo o la imagen del sello;
  - fijar `icono_sello` o los textos en `tema`.
- **Al mostrar** (tarjeta, manifest, panel): si el plan no incluye una función, Sellito **no la aplica aunque esté guardada**.
- **Bajar de plan no borra nada:** se oculta, y al volver a subir de plan reaparece. Así, si un negocio deja de pagar el Pro, no hay que volver a configurarlo.
- **Métricas del día:** para el Básico, el panel del dueño no las muestra y `GET /api/panel/metricas` responde `403 requiere_plan`.
- **Campo nuevo en el `Negocio`** de la API de admin, para que Hatchway bloquee la interfaz sin repetir la tabla:
  ```jsonc
  "funciones": { "logo": true, "sello_personalizado": true, "textos_personalizados": true,
                 "metricas_dia": true, "metricas_avanzadas": false }
  ```

**Antes de desplegar:** revisar el plan de cada negocio real en Hatchway. Si el primer negocio quedó como `basico` y se le puso logo, emoji o texto, al desplegar **dejarán de verse**. Hay que pasarlo a `pro` si eso fue lo que pagó.

### 2.2 Sello personalizado

Tiene dos modos, y la tarjeta usa el que esté puesto:

- **Emoji:** `tema.icono_sello`, como hoy, pero solo en Pro.
- **Imagen PNG** (nuevo): `PUT /negocios/{slug}/sello`, con el mismo mecanismo que el logo:
  - el cuerpo es la imagen cruda (PNG o WebP; se recomienda **PNG con fondo transparente**);
  - máximo **1 MB** y mínimo 64 px, validado por contenido;
  - se convierte a WebP de 256 px, con nombre nuevo en cada subida, en `/srv/sellify/logos/{slug}/sello-{hash}.webp`;
  - `DELETE /negocios/{slug}/sello` lo quita;
  - campo nuevo en el `Negocio`: `"sello": "<URL absoluta>" | null`.
  - **Si hay imagen, gana sobre el emoji.** Sin ninguno de los dos, se usa la ★ predefinida.
  - Para usar el logo como sello, basta con subir el mismo archivo como sello.
- **En la tarjeta:** los sellos llenos muestran la imagen dentro del círculo de color, y los vacíos siguen numerados. El cajero ve el sello nuevo en vivo, como hoy.

### 2.3 Textos personalizados

Son claves del `tema`, solo para Pro:

| Clave | Máx. | Dónde se ve | Si no hay texto propio |
|---|---|---|---|
| `texto_bienvenida` (ya existe) | 200 | Encabezado antes de entrar | "Junta N sellos y gana X" |
| `texto_premio_ganado` (nuevo) | 120 | Aviso al ganar un premio. Admite `{nombre}` y `{premio}` | "🎉 ¡Ganaste {premio}!" |
| `texto_cartel` (nuevo) | 120 | Frase principal del cartel (Hatchway) | "Junta sellos y gana" |

Sellito escapa los textos (nunca HTML). Los marcadores desconocidos se muestran tal cual.

### 2.4 Pruebas del bloque 1

- **La tabla de funciones:**
  - un negocio Básico recibe `422 requiere_plan` en cada opción de Pro;
  - Pro y Premium sí pueden;
  - el `demo` puede todo.
- **Bajar de plan:**
  - la tarjeta vuelve a ★ sin logo ni textos;
  - los datos siguen guardados;
  - al subir de plan, todo vuelve.
- **El sello:** se valida y procesa igual que el logo, y la imagen gana sobre el emoji.
- **Las métricas:** dan `403` en Básico.
- **Compatibilidad:** las respuestas de v1.3 siguen igual, salvo los campos nuevos.

---

## 3. C.5: Hatchway (después de v1.4)

1. **Cambiar de plan:** `PATCH {"plan": "pro"}`, que ya existe, desde el detalle del negocio.
   - Al bajar de plan, mostrar: *"La configuración de Pro se conserva pero deja de verse."*
2. **Editor de apariencia,** bloqueado según `negocio.funciones`, con la etiqueta *"Disponible en Pro"*. Sirve para vender la mejora.
   - Logo (C.4, ya en curso).
   - Sello: elegir un emoji, subir una imagen PNG o quitarla. Vista previa de un sello lleno y uno vacío.
   - Textos: bienvenida, premio ganado (con ayuda sobre `{nombre}` y `{premio}`) y cartel.
3. **Cartel según el plan:**
   - **Básico:** diseño estándar de Sellito, con el nombre del negocio y los premios, sin logo.
   - **Pro y Premium:** con logo, colores y `texto_cartel`.
   - El "QR solo" (SVG/PNG) sigue disponible para que el usuario diseñe el stand temático del Premium.
4. **Errores:** `422 requiere_plan` → *"Esta opción es del paquete {plan_minimo}"*.

---

## 4. Bloque 2: preparar el Premium (después del bloque 1)

El usuario espera que pocos lo compren, así que se deja **casi listo** con poco esfuerzo. Solo las métricas avanzadas son software; lo demás es servicio.

**Métricas avanzadas** (estimado de 2 a 3 días; en Sellito y en el panel del dueño):
- sellos y canjes por día de los **últimos 30 días**, en una gráfica simple;
- clientes **nuevos contra recurrentes** por semana;
- **horas pico**: sellos por hora del día;
- premios canjeados por tipo;
- **clientes inactivos**: los que no vienen hace más de 30 días, con su número enmascarado;
- **exportar CSV** de clientes, con los datos que permite el aviso de privacidad.
- Endpoint nuevo `GET /api/panel/metricas/avanzadas`, solo Premium. En la API de admin, un resumen para los reportes de Hatchway.

**Atención preferencial:** es operativa, no requiere software. Por ejemplo, WhatsApp directo con respuesta el mismo día. El usuario define qué incluye exactamente.

**QR para stand temático:** lo diseña el usuario con el "QR solo" de Hatchway (SVG y PNG de 2000 px), respetando las reglas del QR: negro sobre blanco, zona en blanco, sin nada encima y mínimo 3 cm.

---

## 5. Extras aprobados antes, sin fecha

El 2026-12-03 se aprobó agregar al Pro:
- formas del sello: círculo, cuadrado, estrella, corazón y hexágono;
- fondos: liso, degradado, patrón con el ícono y **una imagen propia** con una capa que mantiene todo legible.

**No están en lo que se le dijo al vendedor.** Quedan para **después del bloque 2**, como mejora gratuita del Pro o como argumento para subir de paquete. Estimado: de 2 a 3 días.

---

## 6. Orden y checklist

| # | Paso | Quién | Estado |
|---|---|---|---|
| 0 | Desplegar Sellito con el logo (v1.3) | Usuario | ⏳ Pendiente |
| 1 | C.4: logo en Hatchway | Hatchway | ⏳ En curso |
| 2 | Confirmar el cobro de instalación y el plan de cada negocio real | Usuario | ⏳ |
| 3 | **Bloque 1: paquete Pro en Sellito (v1.4)** | Sellito | Siguiente |
| 4 | C.5: plan, editor de apariencia y cartel según plan | Hatchway | Después de 3 |
| 5 | Desplegar, probar en celular y vender Pro | Usuario | Después de 3 y 4 |
| 6 | Bloque 2: métricas avanzadas (Premium) | Sellito + Hatchway | Después de 5 |
| 7 | Extras: formas y fondos | Sellito + Hatchway | Sin fecha |
