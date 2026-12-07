# Siguiente paso: paquete intermedio ($400)

> **Para:** el usuario, el agente de Sellito (backend y tarjeta) y el agente de Hatchway (interfaz).
> **Fecha:** 2026-12-04 (corregido). Introduce el **contrato v1.4** de la API de admin. Lo vigente hoy (v1.3)
> está en [`SELLITO_HATCHWAY.md`](SELLITO_HATCHWAY.md).
> **Estado:** decisiones tomadas por el usuario; **sin implementar**. Hatchway no empieza la C.5 hasta que
> Sellito publique v1.4.

---

## 1. Los paquetes

| | **Básico: $300/mes** | **Pro: $400/mes** |
|---|---|---|
| Página con los colores del negocio | ✅ | ✅ |
| **Logo** del negocio | ✅ | ✅ |
| **Mensaje de bienvenida** propio | ✅ | ✅ |
| Panel para escanear y dar sellos | ✅ | ✅ |
| Tarjeta digital del cliente | ✅ con **sello predefinido** (★) | ✅ |
| Un premio (la meta, p. ej. 10 sellos → 1 café) | ✅ | ✅ |
| **Premios intermedios** (p. ej. 3 sellos → galleta, 10 → café) | — | ✅ |
| QR impreso para caja o barra | ✅ | ✅ |
| **Doble sello** en días de la semana elegidos (p. ej. los martes) | — | ✅ |
| **Sello personalizado** (emoji o **imagen PNG**) | — | ✅ |
| **Métricas del negocio** (clientes registrados, premios entregados) | — | ✅ |

**Paquete Premium ($500):** **no se ofrece por ahora**; al vendedor solo se le pasaron Básico y Pro. Su contenido ya está decidido (sección 4) y se construye cuando haya demanda.

**Diseño personalizado** (ilustración o rediseño de marca): **no lo incluye ningún paquete.** Se refiere al negocio
con una artista de confianza y se cotiza aparte.

**Instalación:** no se cobra (decisión del 2026-12-04). Solo la mensualidad, sin contrato forzoso.

### Diferencias con lo construido hasta hoy

1. **El emoji del sello** (`icono_sello`) hoy se puede poner en cualquier negocio. **Pasa a Pro**, porque es parte del sello personalizado.
2. **Las métricas del día** ya existen en el panel del dueño (clientes nuevos, sellos y canjes de hoy, total de clientes), pero hoy las ve cualquiera. **Pasan a Pro.**
3. **Hoy el plan no limita nada:** el campo `plan` existe pero no se usa. Este es el cambio de fondo.
4. **Los premios intermedios** hoy se pueden poner en cualquier negocio. **Pasan a Pro**; el Básico tiene un solo premio, la meta.
5. **El logo y el mensaje de bienvenida no cambian:** siguen siendo de Básico.
6. **El doble sello no existe todavía.** El usuario ya lo ofrece en la calle como parte del Pro (2026-12-07) y la landing lo anuncia, así que entra al bloque 1 (sección 2.3).

---

## 2. Bloque 1: paquete Pro (Sellito; estimado de 2 a 3 días)

### 2.1 Restricción por plan

**Una sola tabla de funciones por plan** en Sellito (`app/services/planes.py`):

| Función | básico | pro |
|---|:-:|:-:|
| `sello_personalizado` | | ✅ |
| `metricas_dia` | | ✅ |
| `premios_intermedios` | | ✅ |
| `doble_sello` | | ✅ |

- **El negocio `demo` tiene todo**, porque sirve para vender.
- **Si se agrega Premium, el plan `premium` incluye todo lo de Pro.**
- **Al guardar** (API de admin): fijar una opción que el plan no incluye responde
  `422 {"codigo":"requiere_plan","funcion":"sello_personalizado","plan_minimo":"pro"}`. Aplica a:
  - fijar `tema.icono_sello`;
  - subir la imagen del sello;
  - mandar `recompensas` con más de un elemento (`"funcion":"premios_intermedios"`);
  - mandar `doble_sello_dias` con al menos un día (`"funcion":"doble_sello"`).
- **Al mostrar** (tarjeta y panel): si el plan no incluye una función, Sellito **no la aplica aunque esté guardada**.
- **Bajar de plan no borra nada:** se oculta, y al volver a subir de plan reaparece.
- **Métricas del día:** para el Básico, el panel del dueño no las muestra y `GET /api/panel/metricas` responde `403 requiere_plan`.
- **Campo nuevo en el `Negocio`** de la API de admin, para que Hatchway bloquee la interfaz sin repetir la tabla:
  ```jsonc
  "funciones": { "sello_personalizado": true, "metricas_dia": true, "premios_intermedios": true, "doble_sello": true }
  ```

**Antes de desplegar:** revisar el plan de cada negocio real en Hatchway. Si alguno está como `basico` y se le puso emoji de sello, al desplegar se verá la ★. Hay que pasarlo a `pro` si eso es lo que paga.

### 2.2 Sello personalizado

Tiene dos modos, y la tarjeta usa el que esté puesto:

- **Emoji:** `tema.icono_sello`, como hoy, pero solo en Pro.
- **Imagen PNG** (nuevo): `PUT /negocios/{slug}/sello`, con el mismo mecanismo que el logo:
  - el cuerpo es la imagen cruda (PNG o WebP; se recomienda **PNG con fondo transparente**);
  - máximo **1 MB** y mínimo 64 px, validado por contenido;
  - se convierte a WebP de 256 px, con nombre nuevo en cada subida, en `/srv/sellify/logos/{slug}/sello-{hash}.webp`;
  - `DELETE /negocios/{slug}/sello` lo quita;
  - campo nuevo en el `Negocio`: `"sello": "<URL absoluta>" | null`;
  - errores con el mismo formato que el logo: `sello_formato_no_soportado`, `sello_invalido`, `sello_muy_chico`, `sello_muy_grande`.
- **Prioridad:** si hay imagen, gana sobre el emoji. Sin ninguno de los dos, se usa la ★ predefinida.
- **Para usar el logo como sello,** basta con subir el mismo archivo como sello.
- **En la tarjeta:** los sellos llenos muestran la imagen dentro del círculo de color, y los vacíos siguen numerados. Se actualiza en vivo, como hoy.

### 2.3 Doble sello por día

- **Campo nuevo en el `Negocio`:** `"doble_sello_dias": [2]`. Son los días de la semana con doble sello,
  de 1 (lunes) a 7 (domingo), sin repetir; `[]` lo apaga. Se fija con `PATCH`; en Básico, una lista no vacía
  responde `422 requiere_plan` con `"funcion":"doble_sello"`.
- **El día se calcula con la hora de México** (`America/Mexico_City`), no con la del servidor.
- **Al dar un sello en un día marcado,** el cliente recibe 2 en vez de 1. Sigue valiendo la regla de un sello
  por visita: es un solo movimiento que suma 2, y el movimiento guarda `cantidad` para las métricas.
- **El panel** muestra al cajero "Hoy es día de doble sello" y el resultado dice "+2 sellos".
- **La tarjeta** muestra una nota: "Los martes, doble sello", y en el día marcado: "¡Hoy tus sellos valen doble!".
- **Bajar de plan** lo apaga sin borrar los días guardados, como lo demás.
- **Más adelante (Premium):** doble sello por horario, sello de regalo al registrarse y premio de cumpleaños.

### 2.4 Pruebas del bloque 1

- **La tabla de funciones:**
  - un negocio Básico recibe `422 requiere_plan` al fijar el emoji o subir el sello;
  - Pro sí puede;
  - el `demo` puede todo.
- **Bajar de plan:**
  - la tarjeta vuelve a ★;
  - los datos siguen guardados;
  - al subir de plan, todo vuelve.
- **El logo y el mensaje de bienvenida** siguen funcionando en Básico.
- **El sello:** se valida y procesa igual que el logo, y la imagen gana sobre el emoji.
- **Las métricas:** dan `403` en Básico y `200` en Pro.
- **Los premios intermedios:**
  - en Básico, más de una recompensa da `422`;
  - al bajar de plan, la tarjeta solo muestra la meta y el panel no deja canjear intermedios;
  - al subir de plan, vuelven.
- **El doble sello:**
  - en un día marcado suma 2, y en otro día, 1;
  - el día se toma en hora de México (probar cerca de medianoche UTC);
  - si el segundo sello completa un premio intermedio o la meta, ese premio queda disponible;
  - en Básico, fijar días da `422`; al bajar de plan, se da 1 sello.

---

## 3. C.5: Hatchway (después de v1.4)

1. **Cambiar de plan:** `PATCH {"plan": "pro"}`, que ya existe, desde el detalle del negocio.
   - Al bajar de plan, mostrar: *"La configuración de Pro se conserva pero deja de verse."*
2. **Sello,** bloqueado según `negocio.funciones.sello_personalizado`, con la etiqueta *"Disponible en Pro"*.
   - Elegir un emoji, subir una imagen PNG o quitarla.
   - Vista previa de un sello lleno y uno vacío.
3. **Doble sello,** bloqueado según `negocio.funciones.doble_sello`: siete casillas (lunes a domingo) que mandan `PATCH {"doble_sello_dias": [...]}`.
4. **Editor de recompensas:** en Básico, una sola fila (la meta) y el botón "Agregar premio intermedio" bloqueado con *"Disponible en Pro"*.
5. **Logo y mensaje de bienvenida:** sin bloqueo; son de Básico (C.4 sigue igual).
6. **Errores:** `422 requiere_plan` → *"Esta opción es del paquete {plan_minimo}"*.

---

## 4. Premium ($500): decidido, no se ofrece todavía

**Incluye:** todo Pro más lo siguiente:

| Función | Qué es | Estimado |
|---|---|---|
| **Promociones automáticas** | Doble sello por horario (p. ej. de 3 a 5 pm; el de días ya va en Pro), sello de regalo al registrarse y premio de cumpleaños (pide la fecha al registrarse; es opcional para el cliente) | 1.5–2 días |
| **Métricas avanzadas** | Últimos 30 días, clientes nuevos contra recurrentes, horas pico, premios por tipo, clientes que dejaron de venir | 2–3 días |
| **Atención preferencial** | Servicio, no software (p. ej. WhatsApp directo con respuesta el mismo día). El usuario define el alcance | — |

**No incluye:** el diseño a mano ni el rediseño de marca. Cuestan más de lo que se cobra (~$600 por ilustración), así que
se refiere a una artista y se cotiza aparte.

**Quedan para más adelante** (sin fecha), por si algún cliente los pide:
- avisos al celular (notificaciones web, de 3 a 4 días; en iPhone solo funcionan si el cliente agregó la tarjeta a su pantalla de inicio);
- exportar la lista de clientes en CSV;
- varias sucursales.

En la tabla de funciones (2.1), `premium` agrega `promociones` y `metricas_avanzadas`.

## 5. Extras aprobados antes, sin fecha

El 2026-12-03 se aprobaron formas del sello (círculo, cuadrado, estrella, corazón, hexágono) y fondos (liso,
degradado, patrón e imagen propia). **No están en lo que se le dijo al vendedor.** Quedan sin fecha; pueden
convertirse en parte del Pro o del Premium más adelante.

---

## 6. Orden y checklist

| # | Paso | Quién | Estado |
|---|---|---|---|
| 0 | Desplegar Sellito con el logo (v1.3) | Usuario | ⏳ Pendiente |
| 1 | C.4: logo en Hatchway | Hatchway | ⏳ En curso |
| 2 | Confirmar el plan de cada negocio real | Usuario | ⏳ |
| 3 | **Bloque 1: paquete Pro en Sellito (v1.4)** | Sellito | Siguiente |
| 4 | C.5: plan, sello personalizado y doble sello en Hatchway | Hatchway | Después de 3 |
| 5 | Desplegar, probar en celular y vender Pro | Usuario | Después de 3 y 4 |
| 6 | Premium: promociones y métricas avanzadas | Sellito + Hatchway | Después de 5 |
