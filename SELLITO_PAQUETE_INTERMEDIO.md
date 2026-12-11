# Paquete Pro ($400)

> **Para:** el usuario, el agente de Sellito (backend y tarjeta) y el agente de Hatchway (interfaz).
> **Fecha:** 2026-12-07. Introduce el **contrato v1.4** de la API de admin (detalle completo en
> [`SELLITO_HATCHWAY.md`](SELLITO_HATCHWAY.md), sección 4).
> **Estado:** **programado y probado en Sellito** (bloque 1, 24 pruebas nuevas); **falta desplegarlo**.
> Hatchway ya puede programar la C.5 (sección 3) y probarla contra producción después del despliegue.
> **Solo hay dos paquetes: Básico y Pro.** No habrá un tercero (decisión del 2026-12-07).

---

## 1. Los paquetes

| | **Básico: $300/mes** | **Pro: $400/mes** |
|---|---|---|
| Página con los colores del negocio | ✅ | ✅ |
| **Logo** del negocio | ✅ | ✅ |
| **Mensaje de bienvenida** propio | ✅ | ✅ |
| **6 estilos de tarjeta** (clásico, limpio, retro, papel picado, perforado, neón) | ✅ | ✅ |
| Panel para escanear y dar sellos | ✅ | ✅ |
| Tarjeta digital del cliente | ✅ | ✅ |
| **Emoji del sello** a elegir (★ si no se elige) | ✅ | ✅ |
| Un premio (la meta, p. ej. 10 sellos → 1 café) | ✅ | ✅ |
| **Premios intermedios** (p. ej. 3 sellos → galleta, 10 → café) | — | ✅ |
| QR impreso para caja o barra | ✅ | ✅ |
| **Doble sello** en días de la semana elegidos (p. ej. los martes) | — | ✅ |
| **Tarjeta en español e inglés** (botón ES / EN; premios y bienvenida traducidos) | — | ✅ |
| **Sello con imagen propia** (**PNG** que pasa el cliente; gana sobre el emoji) | — | ✅ |
| **Métricas del negocio** (clientes registrados, premios entregados) | — | ✅ |

**Diseño personalizado** (ilustración o rediseño de marca): **no lo incluye ningún paquete.** Se refiere al negocio
con una artista de confianza y se cotiza aparte.

**Instalación:** no se cobra (decisión del 2026-12-04). Solo la mensualidad, sin contrato forzoso.

### Lo que cambió respecto a antes del Pro

1. **El emoji del sello** (`icono_sello`) se puede poner en cualquier negocio, también en Básico (corregido en v1.8: en v1.4 había quedado como de Pro por error). **Lo de Pro es la imagen del sello.**
2. **Las métricas** del panel del dueño antes las veía cualquier negocio. **Ahora son de Pro**, y suman clientes registrados y premios entregados en total.
3. **El plan ahora sí limita:** antes el campo `plan` existía pero no se usaba. Este es el cambio de fondo.
4. **Los premios intermedios** antes se podían poner en cualquier negocio. **Ahora son de Pro**; el Básico tiene un solo premio, la meta.
5. **El logo y el mensaje de bienvenida no cambian:** siguen siendo de Básico.
6. **El doble sello es nuevo.** El usuario lo ofrece en la calle como parte del Pro desde 2026-12-07 y la landing lo anuncia.

---

## 2. Bloque 1: paquete Pro en Sellito (hecho)

### 2.1 Restricción por plan

**Una sola tabla de funciones por plan** en Sellito (`app/services/planes.py`):

| Función | básico | pro |
|---|:-:|:-:|
| `sello_personalizado` | | ✅ |
| `metricas_dia` | | ✅ |
| `premios_intermedios` | | ✅ |
| `doble_sello` | | ✅ |

- **El negocio `demo` tiene todo**, porque sirve para vender.
- **El plan `premium` ya no existe.** La migración pasa a `pro` cualquier negocio que lo tuviera, y la API lo rechaza con `422`.
- **Al guardar** (API de admin): fijar una opción que el plan no incluye responde
  `422 {"codigo":"requiere_plan","funcion":"sello_personalizado","plan_minimo":"pro"}`. Aplica a:
  - subir la imagen del sello;
  - mandar `recompensas` con más de un elemento (`"funcion":"premios_intermedios"`);
  - mandar `doble_sello_dias` con al menos un día (`"funcion":"doble_sello"`).
- **Volver a mandar lo que ya estaba guardado no da error,** para que Hatchway pueda guardar el formulario completo de un negocio que bajó a Básico.
- **Se revisa con el plan ya actualizado:** `PATCH {"plan":"pro","doble_sello_dias":[2]}` funciona en un solo paso.
- **Al mostrar** (tarjeta y panel): si el plan no incluye una función, Sellito **no la aplica aunque esté guardada**.
- **Bajar de plan no borra nada:** se oculta, y al volver a subir de plan reaparece.
- **Métricas:** para el Básico, el panel del dueño no las muestra y `GET /api/panel/metricas` responde `403 requiere_plan`. En Pro muestran lo de hoy (sellos, canjes, clientes nuevos) y el total de clientes registrados y premios entregados.
- **Campo nuevo en el `Negocio`** de la API de admin, para que Hatchway bloquee la interfaz sin repetir la tabla:
  ```jsonc
  "funciones": { "sello_personalizado": true, "metricas_dia": true, "premios_intermedios": true, "doble_sello": true }
  ```
- **La API de admin muestra lo guardado** (`recompensas`, `tema.icono_sello`, `doble_sello_dias`, `sello`) aunque el plan no lo aplique; `funciones` dice qué se aplica.

**Desde v1.8** el emoji de sello se muestra en cualquier plan, así que un negocio Básico con emoji guardado lo vuelve a ver al desplegar.

### 2.2 Sello personalizado

Tiene dos modos, y la tarjeta usa el que esté puesto:

- **Emoji:** `tema.icono_sello`, en **todos los planes** (v1.8).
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
- **El panel** avisa "Hoy es día de doble sello: cada visita suma 2", el botón dice "+2 sellos" y la respuesta de dar sello trae `sellos_sumados`.
- **La tarjeta** muestra una nota: "Los martes, doble sello", y en el día marcado: "¡Hoy tus sellos valen doble!".
- **Bajar de plan** lo apaga sin borrar los días guardados, como lo demás.
- **También respeta el tiempo entre sellos:** en día doble, una visita suma 2 y la siguiente espera igual que siempre.

### 2.4 Pruebas del bloque 1 (`backend/tests/test_paquete_pro.py`, todas pasan)

- **La tabla de funciones:**
  - un negocio Básico recibe `422 requiere_plan` al subir la imagen del sello; el emoji sí lo acepta (v1.8);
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

## 3. C.5: Hatchway (ya se puede programar)

1. **Cambiar de plan:** `PATCH {"plan": "pro"}`, que ya existe, desde el detalle del negocio.
   - Al bajar de plan, mostrar: *"La configuración de Pro se conserva pero deja de verse."*
2. **Sello,** bloqueado según `negocio.funciones.sello_personalizado`, con la etiqueta *"Disponible en Pro"*.
   - Elegir un emoji (`PATCH {"tema":{"icono_sello":"☕"}}`), subir una imagen (`PUT /sello`, igual que el logo) o quitarla (`DELETE /sello`).
   - Vista previa de un sello lleno y uno vacío, con `negocio.sello` si hay imagen.
   - Texto de ayuda: *"PNG con fondo transparente, cuadrado, mínimo 256 px. Máximo 1 MB."*
3. **Doble sello,** bloqueado según `negocio.funciones.doble_sello`: siete casillas (lunes a domingo) que mandan `PATCH {"doble_sello_dias": [...]}`.
4. **Editor de recompensas:** en Básico, una sola fila (la meta) y el botón "Agregar premio intermedio" bloqueado con *"Disponible en Pro"*.
5. **Logo y mensaje de bienvenida:** sin bloqueo; son de Básico (C.4 sigue igual).
6. **Errores:** `422 requiere_plan` → *"Esta opción es del paquete {plan_minimo}"*.

---

## 4. Ideas sin fecha (no hay tercer paquete)

El 2026-12-07 el usuario decidió quedarse con **dos paquetes**. Lo que se había pensado para un Premium queda como
ideas sueltas. Si algún cliente las pide, se pueden sumar al Pro (con `planes.py` basta con agregar la función a `pro`):

| Idea | Qué es | Estimado |
|---|---|---|
| Más promociones | Doble sello por horario (p. ej. de 3 a 5 pm), sello de regalo al registrarse, premio de cumpleaños | 1.5–2 días |
| Métricas avanzadas | Últimos 30 días, nuevos contra recurrentes, horas pico, premios por tipo, clientes que dejaron de venir | 2–3 días |
| Formas y fondos | Formas del sello (círculo, cuadrado, estrella, corazón, hexágono) y fondos (liso, degradado, patrón, imagen propia); aprobadas el 2026-12-03 | 1–2 días |
| Otros | Avisos al celular (en iPhone solo si agregó la tarjeta al inicio), exportar clientes en CSV, varias sucursales | — |

**El diseño a mano y el rediseño de marca no son de ningún paquete:** se refiere a una artista y se cotiza aparte.

---

## 6. Orden y checklist

| # | Paso | Quién | Estado |
|---|---|---|---|
| 0 | Desplegar Sellito con el logo (v1.3) | Usuario | ✅ 2026-12-04 |
| 1 | C.4: logo en Hatchway | Hatchway | ⏳ En curso |
| 2 | Confirmar el plan de cada negocio real (**antes de desplegar el 4**) | Usuario | ⏳ |
| 3 | **Bloque 1: paquete Pro en Sellito (v1.4)** | Sellito | ✅ Programado y probado |
| 4 | Desplegar Sellito v1.4 | Usuario | ⏳ Siguiente |
| 5 | C.5: plan, sello personalizado y doble sello en Hatchway | Hatchway | Se puede programar ya; probar después del 4 |
| 6 | Probar en celular y vender Pro | Usuario | Después de 4 y 5 |
