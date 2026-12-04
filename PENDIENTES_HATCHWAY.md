# Pendientes de Hatchway — estado al 2026-12-02

> **Para:** el agente que trabaja en `~/Projects/hatchway`.
> **Plan de referencia (fuente de verdad):** `~/Projects/lealtadProgram/PLAN_INTEGRACION_HATCHWAY.md`.
> Este documento solo dice **qué falta** y **en qué orden**. Los detalles técnicos están en el plan.

---

## Resumen

| Fase | Estado en el repo | Estado en producción | Siguiente paso |
|---|---|---|---|
| **A** Seguridad (API key) | ✅ Hecha (commit `22362b7`) | ✅ Verificada 2026-12-02 | Quitar `client_id`/`requirements` de `/api/projects/` |
| **B** API admin de Sellify (+B.2 recompensas) | ✅ Hecha | ✅ En producción 2026-12-03, probada en celular | Contrato **v1.2** (plan, "Cambios v1.2") |
| **C** Módulo "Sellos" | ❌ No iniciada | — | **Seguir [`FASE_C.md`](FASE_C.md)** (v2, varias recompensas) |
| **C.4** Logo del negocio | ❌ No iniciada | — | **Seguir [`FASE_2_PERSONALIZACION.md`](FASE_2_PERSONALIZACION.md)** (sin Cloudinary) |
| **D** Reportes | ❌ No iniciada | — | 4. Después de C |

---

## 1. URGENTE — Desplegar la Fase A

### Evidencia (verificado desde internet el 2026-12-02, solo forma de las respuestas)

| Ruta pública en `https://api.plicdreft.com` | Hoy | Debe ser |
|---|---|---|
| `GET /api/clients/` | `200` — **1 cliente real con nombre, email y teléfono expuesto** | `401` |
| `GET /api/payments/` | `200` | `401` |
| `GET /api/price-catalog/` | `200` — catálogo completo (64 ítems) | `401` |
| `GET /api/quotes/` | `401` | `401` ✅ |
| `GET /api/projects/` | `200` con `client_id`, `requirements`, `is_published` en la respuesta | `200` **sin** esos campos |

Conclusión: el VPS corre código anterior al commit `22362b7` (o una mezcla). El código del repo está bien;
falta el despliegue.

### Pasos (los ejecuta el usuario en el VPS; el agente prepara los comandos exactos)

Seguir **A.3** del plan. Puntos que no deben saltarse:

1. Confirmar **qué código corre** en `/var/www/hatchway-api` (¿git? ¿rsync? ¿qué commit?) antes de tocar nada,
   y documentar el método de despliegue en `CLAUDE.md` para la próxima vez.
2. `.env` del servidor: `API_KEY=<openssl rand -hex 32>` y `ENV=production`.
3. Instalar dependencias nuevas (`requirements.txt` cambió) y reiniciar `hatchway-api`.
4. Nginx **vivo** (`/etc/nginx/sites-enabled/plicdreft-api`, no el del repo): respaldar el archivo, quitar los
   `add_header Access-Control-*` y el `if ($request_method = OPTIONS)`, `nginx -t && systemctl reload nginx`.
5. Instalar la nueva app de escritorio y capturar la llave en el diálogo de conexión.
6. **Verificar** (todos deben dar lo esperado):
   ```bash
   for p in api/clients/ api/payments/ api/price-catalog/ api/quotes/; do
     printf '%-22s ' $p; curl -s -o /dev/null -w '%{http_code}\n' https://api.plicdreft.com/$p   # 401
   done
   curl -s https://api.plicdreft.com/api/projects/ | grep -c -E '"client_id"|"requirements"'   # 0
   ```
   y abrir `https://plicdreft.com` para confirmar que proyectos y posts se siguen viendo.

**Después de desplegar:** el cliente que estuvo expuesto sigue siendo dato personal que se publicó. No hay
forma de "despublicarlo", pero conviene anotarlo (fecha y alcance) por si alguna vez se pregunta.

---

## 2. Revisar: otra aplicación en `api.plicdreft.com`

`https://api.plicdreft.com/openapi.json` **no es Hatchway**: documenta otra API (rutas `/psychologist/*`,
`/emotions/`, `/appointments/`, `/emergency/panic-button`, `/auth/register/student`…). Parece que el Nginx
vivo manda `/` a otro servicio y `/api/*` a Hatchway.

Tareas:
1. Leer `/etc/nginx/sites-enabled/plicdreft-api` y listar qué `location` va a qué puerto/servicio.
2. Identificar ese servicio (`ss -ltnp`, `systemctl list-units --type=service`) y preguntarle al usuario si sigue en uso.
3. Si **no** se usa: proponer apagarlo (no apagarlo sin confirmación).
   Si **sí** se usa: maneja datos de salud (categoría sensible en la LFPDPPP) y deja `/openapi.json` público
   y `/auth/register/student` abierto: avisar al usuario.
4. Asegurarse de que el `ENV=production` de Hatchway realmente oculta `/docs` de **Hatchway** (puede estar en
   otra ruta que la del otro servicio).

---

## 3. Limpieza del repo

- `pantalla.pdf` (4 MB) en la raíz: sacarlo del repo (`git rm --cached`) salvo que el usuario diga que va ahí.
- `plan_integración.md` en la raíz es una **copia** del plan que ya está desactualizada (falta el cambio de
  marca a "Sellito" y la sección del QR). Borrarla y referenciar la ruta canónica:
  `~/Projects/lealtadProgram/PLAN_INTEGRACION_HATCHWAY.md`.
- Correr los tests de `backend-api/tests/` y dejar en `CLAUDE.md` cómo correrlos.

---

## 4. Fase C — qué se puede adelantar sin esperar a la Fase B

La API de admin de Sellify (Fase B) ya está implementada (contrato **v1.1** en el plan: revisar la
sección "Cambios v1.1", hay nombres de campos que cambiaron). Mientras se despliega, se puede avanzar en lo que **no**
depende de ella. Orden sugerido:

1. **C.3 QR y cartel** — totalmente independiente. Basta un `SellifyNegocio` de ejemplo con `url`, `nombre`,
   `premio`, `meta_sellos` y `tema`. Incluye los 4 formatos (cartel A5, calcomanía, imagen, **QR solo SVG+PNG**)
   y el test que decodifica el QR.
2. **C.1 modelo y migración**: tabla `sellify_negocios` y columnas nuevas de `Payment`.
3. **C.1 cliente HTTP y router** contra un stub: `httpx.MockTransport`/`respx` con las respuestas del contrato
   (sección "Fase B" del plan). Tests: alta, `409 slug_ocupado`, Sellify caído → `sincronizado=false`, reintento.
4. **C.2 pantallas Flutter** con datos del stub.

**No** desplegar la Fase C a producción hasta que:
- la Fase A esté desplegada y verificada (punto 1), y
- ~~la Fase B en producción~~ ✅ **Hecho (2026-12-03).** El token ya está en el `.env` de Sellify; el usuario lo
  copia al `.env` de Hatchway (`SELLIFY_ADMIN_TOKEN` + `SELLIFY_ADMIN_URL=http://127.0.0.1:8050/api/admin/v1`).
  Nunca escribirlo en el repo ni en logs.

Si el contrato de la Fase B cambia durante su desarrollo, se actualizará en `PLAN_INTEGRACION_HATCHWAY.md`
(sección "Fase B") y se avisará. **Recordatorio de marca:** todo texto visible dice **"Sellito"**, no "Sellify".

---

## 5. Fase D — Reportes

Sin cambios respecto al plan. Empezar cuando la Fase C funcione con datos reales.

---

## Checklist

- [ ] Fase A desplegada; los 5 checks del punto 1 dan lo esperado; portafolio funciona
- [ ] Método de despliegue documentado en `CLAUDE.md`
- [ ] Otra app en `api.plicdreft.com` identificada y decisión del usuario tomada
- [ ] `pantalla.pdf` y `plan_integración.md` fuera del repo
- [ ] C.3 QR y cartel (con test de decodificación)
- [ ] C.1 modelo, migración, cliente HTTP, router y tests con stub
- [ ] C.2 pantallas Flutter
- [ ] Fase C probada contra la Fase B real (local o VPS)
- [ ] Fase C desplegada
- [ ] Fase D reportes
