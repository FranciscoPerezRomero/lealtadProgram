"""API de administración (super admin) para Hatchway.

- Solo accesible desde el propio VPS: Nginx responde 404 a /api/admin/ desde fuera,
  y Hatchway llama directo a http://127.0.0.1:8050.
- Autenticación: `Authorization: Bearer <SELLIFY_ADMIN_TOKEN>`.
- No depende del Host (a diferencia del resto de la API).
- Contrato: SELLITO_HATCHWAY.md (raíz del repo), sección 4.
"""

import logging
import re
import secrets
from datetime import date, datetime
from typing import Annotated, Any, Literal
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Header, Request
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from sqlalchemy import func, select, text, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_session
from app.core.errores import error
from app.core.security import hashear
from app.models import Negocio, UsuarioTendero
from app.models.negocio import SLUG_REGEX
from app.services import certificados, logos, planes, recompensas, usuarios

log = logging.getLogger("sellify.admin")

DIAS_AVISO_PAGO = 5
TOKEN_MIN = 32


def _autorizado(authorization: Annotated[str | None, Header()] = None) -> None:
    token = get_settings().admin_token or ""
    if len(token) < TOKEN_MIN:
        error(503, "admin_deshabilitada")
    esquema, _, valor = (authorization or "").partition(" ")
    if esquema.lower() != "bearer" or not secrets.compare_digest(valor.encode(), token.encode()):
        error(401, "token_invalido")


router = APIRouter(prefix="/api/admin/v1", tags=["admin"], dependencies=[Depends(_autorizado)])
SessionDep = Annotated[AsyncSession, Depends(get_session)]


# --- Esquemas ----------------------------------------------------------------

_COLOR = r"^#[0-9a-fA-F]{6}$"
# Validación sencilla (sin dependencia extra): algo@algo.algo, sin espacios.
Email = Annotated[str, Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", max_length=200)]


# Estilo de la tarjeta (v1.6). Todos los planes. Sin estilo = "clasico".
Estilo = Literal["clasico", "limpio", "retro", "papel_picado", "perforado", "neon"]


class Tema(BaseModel):
    model_config = ConfigDict(extra="forbid")
    estilo: Estilo | None = None
    color_primario: str | None = Field(default=None, pattern=_COLOR)
    color_secundario: str | None = Field(default=None, pattern=_COLOR)
    color_texto: str | None = Field(default=None, pattern=_COLOR)
    icono_sello: str | None = Field(default=None, max_length=8)
    texto_bienvenida: str | None = Field(default=None, max_length=200)
    texto_bienvenida_en: str | None = Field(default=None, max_length=200)  # v1.7; "" la borra


class DatosLegales(BaseModel):
    model_config = ConfigDict(extra="forbid")
    responsable: str | None = Field(default=None, max_length=200)
    domicilio: str | None = Field(default=None, max_length=300)
    contacto: str | None = Field(default=None, max_length=200)


Plan = Literal["basico", "pro"]
# Días de doble sello: 1 = lunes … 7 = domingo. Se guardan ordenados y sin repetir.
DiasDobleSello = Annotated[list[Annotated[int, Field(ge=1, le=7)]], Field(max_length=7)]


def _dias(v: list[int] | None) -> list[int] | None:
    return None if v is None else sorted(set(v))


class Recompensa(BaseModel):
    model_config = ConfigDict(extra="forbid")
    sellos: int = Field(ge=1, le=recompensas.MAX_SELLOS)
    premio: str = Field(min_length=1, max_length=recompensas.MAX_PREMIO)
    premio_en: str | None = Field(default=None, max_length=recompensas.MAX_PREMIO)  # v1.7, opcional


Recompensas = Annotated[list[Recompensa], Field(min_length=1, max_length=recompensas.MAX_RECOMPENSAS)]


def _validar_recompensas(r: list[Recompensa] | None, premio: str | None, meta: int | None) -> None:
    if r is None:
        return
    if premio is not None or meta is not None:
        raise ValueError("manda `recompensas` o `premio`/`meta_sellos`, no ambos")
    recompensas.validar([x.model_dump() for x in r])


class NegocioCrear(BaseModel):
    model_config = ConfigDict(extra="forbid")
    slug: str = Field(max_length=42)
    nombre: str = Field(min_length=1, max_length=120)
    # Formato viejo (una sola recompensa): premio + meta_sellos (10 si no se manda).
    premio: str | None = Field(default=None, min_length=1, max_length=120)
    meta_sellos: int | None = Field(default=None, ge=1, le=50)
    # Formato v1.2: lista completa; la última es la meta.
    recompensas: Recompensas | None = None
    email_dueno: Email
    horas_entre_sellos: int = Field(default=4, ge=0, le=168)
    plan: Plan = "basico"
    ingles: bool = False  # v1.7 (Pro): tarjeta también en inglés
    pagado_hasta: date | None = None
    tema: Tema = Tema()
    datos_legales: DatosLegales = DatosLegales()
    doble_sello_dias: DiasDobleSello = []

    @field_validator("doble_sello_dias")
    @classmethod
    def _ordenar_dias(cls, v: list[int] | None) -> list[int] | None:
        return _dias(v)

    @field_validator("slug")
    @classmethod
    def _slug(cls, v: str) -> str:
        if not re.fullmatch(SLUG_REGEX, v):
            raise ValueError("slug inválido")
        return v

    @model_validator(mode="after")
    def _premios(self) -> "NegocioCrear":
        _validar_recompensas(self.recompensas, self.premio, self.meta_sellos)
        if self.recompensas is None and self.premio is None:
            raise ValueError("falta `recompensas` o `premio`")
        return self

    def lista_recompensas(self) -> list[dict[str, Any]]:
        if self.recompensas is not None:
            return recompensas.validar([x.model_dump() for x in self.recompensas])
        return [{"sellos": self.meta_sellos or 10, "premio": self.premio}]


class NegocioEditar(BaseModel):
    """Edición parcial. `pagado_hasta` aquí SÍ puede bajar (para corregir errores)."""

    model_config = ConfigDict(extra="forbid")
    nombre: str | None = Field(default=None, min_length=1, max_length=120)
    premio: str | None = Field(default=None, min_length=1, max_length=120)
    meta_sellos: int | None = Field(default=None, ge=1, le=50)
    recompensas: Recompensas | None = None  # reemplaza la lista completa
    horas_entre_sellos: int | None = Field(default=None, ge=0, le=168)
    plan: Plan | None = None
    ingles: bool | None = None
    pagado_hasta: date | None = None
    tema: Tema | None = None
    datos_legales: DatosLegales | None = None
    doble_sello_dias: DiasDobleSello | None = None  # [] lo apaga

    @field_validator("doble_sello_dias")
    @classmethod
    def _ordenar_dias(cls, v: list[int] | None) -> list[int] | None:
        return _dias(v)

    @model_validator(mode="after")
    def _premios(self) -> "NegocioEditar":
        _validar_recompensas(self.recompensas, self.premio, self.meta_sellos)
        return self


class PagoIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    pagado_hasta: date
    referencia: str | None = Field(default=None, max_length=120)


class UsuarioIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: Email
    rol: Literal["dueno", "cajero"] = "cajero"


class ResetIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: Email
    # v1.5: contraseña elegida (p. ej. la que pidió el dueño). Sin ella, se genera una temporal.
    password: str | None = Field(default=None, min_length=usuarios.PASSWORD_MIN, max_length=200)


class EmailIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: Email


# --- Utilidades --------------------------------------------------------------


def _hoy() -> date:
    return datetime.now(ZoneInfo(get_settings().zona_horaria)).date()


def _password() -> str:
    return secrets.token_urlsafe(9)


def _estado(n: Negocio, hoy: date) -> str:
    if n.es_demo:
        return "demo"
    if not n.activo:
        return "inactivo"
    if n.pagado_hasta is None or n.pagado_hasta < hoy:
        return "vencido"
    if (n.pagado_hasta - hoy).days <= DIAS_AVISO_PAGO:
        return "por_vencer"
    return "al_dia"


_SQL_METRICAS = text("""
    SELECT n.id,
           (SELECT count(*) FROM clientes c WHERE c.negocio_id = n.id) AS clientes,
           (SELECT coalesce(sum(m.cantidad), 0) FROM movimientos m WHERE m.negocio_id = n.id AND m.tipo = 'sello'
               AND m.created_at >= now() - interval '30 days') AS sellos_30d,
           (SELECT count(*) FROM movimientos m WHERE m.negocio_id = n.id AND m.tipo = 'canje'
               AND m.created_at >= now() - interval '30 days') AS canjes_30d
      FROM negocios n
     WHERE (CAST(:id AS integer) IS NULL OR n.id = :id)
""")


async def _metricas(session: AsyncSession, negocio_id: int | None = None) -> dict[int, dict[str, int]]:
    filas = (await session.execute(_SQL_METRICAS, {"id": negocio_id})).all()
    return {f.id: {"clientes": f.clientes, "sellos_30d": f.sellos_30d, "canjes_30d": f.canjes_30d} for f in filas}


def _vista(n: Negocio, metricas: dict[str, int], hoy: date) -> dict[str, Any]:
    return {
        "id": n.id,
        "slug": n.slug,
        "nombre": n.nombre,
        "url": f"https://{n.slug}.{get_settings().dominio_base}",
        "plan": n.plan,
        "activo": n.activo,
        "pagado_hasta": n.pagado_hasta,
        "estado": _estado(n, hoy),
        "premio": n.premio,
        "meta_sellos": n.meta_sellos,
        # Lo guardado, aunque el plan no lo incluya (ver `funciones` para saber qué se aplica).
        "recompensas": recompensas.lista(n, guardadas=True),
        "doble_sello_dias": sorted(n.doble_sello_dias or []),
        "ingles": n.ingles,
        "funciones": planes.funciones(n),
        "horas_entre_sellos": n.horas_entre_sellos,
        "tema": n.tema or {},
        # URL absoluta del logo (para el cartel de Hatchway); null si no tiene.
        "logo": f"https://{n.slug}.{get_settings().dominio_base}{n.tema['logo_url']}"
        if (n.tema or {}).get("logo_url")
        else None,
        "sello": _absoluta(n, (n.tema or {}).get("sello_url")),
        "datos_legales": n.datos_legales or {},
        "certificado": certificados.estado(n.slug),
        "es_demo": n.es_demo,
        "created_at": n.created_at,
        "metricas": metricas,
    }


def _absoluta(n: Negocio, ruta: str | None) -> str | None:
    return f"https://{n.slug}.{get_settings().dominio_base}{ruta}" if ruta else None


def _exigir_plan(
    n: Negocio,
    *,
    intermedios_antes: list[Any] | None = None,
    dias_antes: list[int] | None = None,
    ingles_antes: bool = False,
) -> None:
    """Rechaza (422 requiere_plan) fijar algo que el plan del negocio no incluye.

    Volver a mandar lo que ya estaba guardado no cuenta como fijarlo: así Hatchway puede guardar
    el negocio completo después de bajarlo de plan sin que falle.

    `tema.icono_sello` (el emoji) no se revisa: es de todos los planes. Solo la imagen del sello
    (`PUT /sello`) exige `sello_personalizado`.
    """
    # Agregar o cambiar solo la traducción (premio_en) de un intermedio no cuenta como fijarlo.
    def sin_en(lista: list[Any]) -> list[tuple[Any, Any]]:
        return [(r["sellos"], r["premio"]) for r in lista]

    if n.premios_intermedios and sin_en(n.premios_intermedios) != sin_en(intermedios_antes or []):
        planes.exigir(n, "premios_intermedios")
    if n.ingles and not ingles_antes:
        planes.exigir(n, "ingles")
    if n.doble_sello_dias and sorted(n.doble_sello_dias) != sorted(dias_antes or []):
        planes.exigir(n, "doble_sello")


async def _por_slug(session: AsyncSession, slug: str) -> Negocio:
    n = await session.scalar(select(Negocio).where(Negocio.slug == slug))
    if n is None:
        error(404, "negocio_no_encontrado")
    return n


async def _responder(session: AsyncSession, n: Negocio) -> dict[str, Any]:
    await session.refresh(n)
    m = await _metricas(session, n.id)
    return _vista(n, m[n.id], _hoy())


def _limpio(modelo: BaseModel) -> dict[str, Any]:
    return modelo.model_dump(exclude_none=True)


# --- Endpoints ---------------------------------------------------------------


@router.get("/salud")
async def salud() -> dict[str, str]:
    return {"estado": "ok"}


@router.get("/negocios")
async def listar(session: SessionDep) -> list[dict[str, Any]]:
    negocios = (await session.scalars(select(Negocio).order_by(Negocio.created_at))).all()
    m = await _metricas(session)
    hoy = _hoy()
    return [_vista(n, m[n.id], hoy) for n in negocios]


@router.get("/negocios/{slug}")
async def ver(slug: str, session: SessionDep) -> dict[str, Any]:
    return await _responder(session, await _por_slug(session, slug))


@router.post("/negocios", status_code=201)
async def crear(datos: NegocioCrear, session: SessionDep) -> dict[str, Any]:
    password = _password()
    email = str(datos.email_dueno).lower()
    n = Negocio(
        slug=datos.slug,
        nombre=datos.nombre,
        horas_entre_sellos=datos.horas_entre_sellos,
        plan=datos.plan,
        pagado_hasta=datos.pagado_hasta,
        tema=_limpio(datos.tema),
        datos_legales=_limpio(datos.datos_legales),
        doble_sello_dias=datos.doble_sello_dias,
        ingles=datos.ingles,
        es_demo=False,
    )
    recompensas.aplicar(n, datos.lista_recompensas())
    _exigir_plan(n)
    session.add(n)
    try:
        await session.flush()
    except IntegrityError:
        error(409, "slug_ocupado")
    session.add(UsuarioTendero(negocio_id=n.id, email=email, password_hash=await hashear(password), rol="dueno"))
    await session.commit()
    certificados.solicitar(n.slug)
    log.info("negocio creado: %s", n.slug)
    return {"negocio": await _responder(session, n), "dueno": {"email": email, "password_temporal": password}}


@router.patch("/negocios/{slug}")
async def editar(slug: str, datos: NegocioEditar, session: SessionDep) -> dict[str, Any]:
    n = await _por_slug(session, slug)
    antes = {
        "intermedios_antes": list(n.premios_intermedios or []),
        "dias_antes": list(n.doble_sello_dias or []),
        "ingles_antes": n.ingles,
    }
    cambios = datos.model_dump(exclude_unset=True)
    if "recompensas" in cambios:
        cambios.pop("recompensas")
        if datos.recompensas is None:
            error(422, "datos_invalidos", campos=["recompensas"])
        recompensas.aplicar(n, recompensas.validar([x.model_dump() for x in datos.recompensas]))
    for campo in ("tema", "datos_legales"):
        if campo in cambios:
            # Se fusiona con lo existente: mandar solo el color que cambió no borra el resto.
            cambios[campo] = {**(getattr(n, campo) or {}), **_limpio(getattr(datos, campo))}
    for campo, valor in cambios.items():
        if valor is None:
            error(422, "datos_invalidos", campos=[campo])
        setattr(n, campo, valor)
    # Cambiar solo la meta no puede dejar un premio intermedio en o después de ella.
    if any(r["sellos"] >= n.meta_sellos for r in n.premios_intermedios or []):
        error(422, "datos_invalidos", campos=["meta_sellos"])
    _exigir_plan(n, **antes)  # con el plan ya actualizado: subir a Pro y fijar algo en un solo PATCH vale
    await session.commit()
    return await _responder(session, n)


@router.post("/negocios/{slug}/pago")
async def pago(slug: str, datos: PagoIn, session: SessionDep) -> dict[str, Any]:
    """Idempotente: nunca reduce `pagado_hasta` y reactiva el negocio."""
    n = await _por_slug(session, slug)
    await session.execute(
        update(Negocio)
        .where(Negocio.id == n.id)
        .values(
            pagado_hasta=func.greatest(func.coalesce(Negocio.pagado_hasta, datos.pagado_hasta), datos.pagado_hasta),
            activo=True,
        )
    )
    await session.commit()
    log.info("pago %s: hasta %s (ref %s)", slug, datos.pagado_hasta, datos.referencia)
    return await _responder(session, n)


async def _activo(slug: str, activo: bool, session: AsyncSession) -> dict[str, Any]:
    n = await _por_slug(session, slug)
    n.activo = activo
    await session.commit()
    return await _responder(session, n)


@router.post("/negocios/{slug}/activar")
async def activar(slug: str, session: SessionDep) -> dict[str, Any]:
    return await _activo(slug, True, session)


@router.post("/negocios/{slug}/desactivar")
async def desactivar(slug: str, session: SessionDep) -> dict[str, Any]:
    return await _activo(slug, False, session)


@router.post("/negocios/{slug}/usuarios", status_code=201)
async def crear_usuario(slug: str, datos: UsuarioIn, session: SessionDep) -> dict[str, Any]:
    n = await _por_slug(session, slug)
    password = _password()
    email = str(datos.email).lower()
    session.add(UsuarioTendero(negocio_id=n.id, email=email, password_hash=await hashear(password), rol=datos.rol))
    try:
        await session.commit()
    except IntegrityError:
        error(409, "email_ocupado")
    return {"email": email, "rol": datos.rol, "password_temporal": password}


async def _usuario(session: AsyncSession, n: Negocio, email: str) -> UsuarioTendero:
    u = await session.scalar(
        select(UsuarioTendero).where(UsuarioTendero.negocio_id == n.id, UsuarioTendero.email == email.lower())
    )
    if u is None:
        error(404, "usuario_no_encontrado")
    return u


@router.get("/negocios/{slug}/usuarios")
async def listar_usuarios(slug: str, session: SessionDep) -> list[dict[str, Any]]:
    """v1.5: dueño(s) y cajeros del negocio, activos e inactivos."""
    n = await _por_slug(session, slug)
    filas = await session.scalars(
        select(UsuarioTendero)
        .where(UsuarioTendero.negocio_id == n.id)
        .order_by(UsuarioTendero.rol.desc(), UsuarioTendero.created_at)  # dueño primero
    )
    return [usuarios.vista(u) for u in filas]


@router.post("/negocios/{slug}/usuarios/reset-password")
async def reset_password(slug: str, datos: ResetIn, session: SessionDep) -> dict[str, Any]:
    """Sin `password`: genera una temporal (se pide cambiarla al entrar). Con `password`: queda esa.

    En los dos casos reactiva al usuario y cierra sus sesiones abiertas.
    """
    n = await _por_slug(session, slug)
    u = await _usuario(session, n, str(datos.email))
    password = datos.password or _password()
    await usuarios.fijar_password(u, password, temporal=datos.password is None)
    u.activo = True
    await session.commit()
    log.info("reset-password %s: %s (%s)", slug, u.email, "elegida" if datos.password else "temporal")
    return {
        "email": u.email,
        "password_temporal": None if datos.password else password,
        "usuario": usuarios.vista(u),
    }


async def _usuario_activo(slug: str, email: str, activo: bool, session: AsyncSession) -> dict[str, Any]:
    n = await _por_slug(session, slug)
    u = await _usuario(session, n, email)
    if not activo and u.rol == "dueno":
        otros = await session.scalar(
            select(func.count()).select_from(UsuarioTendero).where(
                UsuarioTendero.negocio_id == n.id,
                UsuarioTendero.rol == "dueno",
                UsuarioTendero.activo,
                UsuarioTendero.id != u.id,
            )
        )
        if not otros:
            error(409, "ultimo_dueno")  # el negocio se quedaría sin quien vea métricas y reinicie PINs
    u.activo = activo
    usuarios.cerrar_sesiones(u)
    await session.commit()
    log.info("usuario %s %s: %s", "activado" if activo else "desactivado", slug, u.email)
    return usuarios.vista(u)


@router.post("/negocios/{slug}/usuarios/desactivar")
async def desactivar_usuario(slug: str, datos: EmailIn, session: SessionDep) -> dict[str, Any]:
    """v1.5: ya no puede entrar al panel (y se cierra su sesión). No se borra."""
    return await _usuario_activo(slug, str(datos.email), False, session)


@router.post("/negocios/{slug}/usuarios/activar")
async def activar_usuario(slug: str, datos: EmailIn, session: SessionDep) -> dict[str, Any]:
    return await _usuario_activo(slug, str(datos.email), True, session)


@router.post("/negocios/{slug}/certificado", status_code=202)
async def certificado(slug: str, session: SessionDep) -> dict[str, Any]:
    n = await _por_slug(session, slug)
    certificados.solicitar(n.slug)
    return await _responder(session, n)


# --- Logo ---------------------------------------------------------------------


async def _leer_cuerpo(request: Request, tipo: str = "logo", max_bytes: int = logos.MAX_BYTES) -> bytes:
    """Lee el cuerpo con tope: no confía en Content-Length."""
    datos = bytearray()
    async for parte in request.stream():
        datos += parte
        if len(datos) > max_bytes:
            error(413, f"{tipo}_muy_grande", max_bytes=max_bytes)
    return bytes(datos)


@router.put("/negocios/{slug}/logo")
async def subir_logo(slug: str, request: Request, session: SessionDep) -> dict[str, Any]:
    """Cuerpo = la imagen tal cual (no formulario). Content-Type: image/png, image/jpeg o image/webp."""
    n = await _por_slug(session, slug)
    tipo = request.headers.get("content-type", "").split(";")[0].strip().lower()
    if tipo not in logos.TIPOS:
        error(415, "logo_formato_no_soportado", aceptados=sorted(logos.TIPOS))
    datos = await _leer_cuerpo(request)
    try:
        img = logos.procesar(datos)
    except logos.LogoInvalido as e:
        error(413 if e.codigo == "logo_muy_grande" else 422, e.codigo)
    claves = logos.guardar(n.slug, img, "#ffffff")
    n.tema = {**(n.tema or {}), **claves}
    await session.commit()
    log.info("logo actualizado: %s", slug)
    return await _responder(session, n)


@router.delete("/negocios/{slug}/logo")
async def borrar_logo(slug: str, session: SessionDep) -> dict[str, Any]:
    n = await _por_slug(session, slug)
    n.tema = {k: v for k, v in (n.tema or {}).items() if k not in ("logo_url", "iconos_app", "colores_logo")}
    await session.commit()
    logos.borrar(n.slug)
    return await _responder(session, n)


# --- Sello personalizado (Pro) -----------------------------------------------


@router.put("/negocios/{slug}/sello")
async def subir_sello(slug: str, request: Request, session: SessionDep) -> dict[str, Any]:
    """Imagen del sello (PNG o WebP; mejor PNG con fondo transparente). Gana sobre el emoji."""
    n = await _por_slug(session, slug)
    planes.exigir(n, "sello_personalizado")
    tipo = request.headers.get("content-type", "").split(";")[0].strip().lower()
    if tipo not in logos.SELLO_TIPOS:
        error(415, "sello_formato_no_soportado", aceptados=sorted(logos.SELLO_TIPOS))
    datos = await _leer_cuerpo(request, "sello", logos.SELLO_MAX_BYTES)
    try:
        img = logos.procesar(
            datos, tipo="sello", max_bytes=logos.SELLO_MAX_BYTES, formatos=logos.SELLO_FORMATOS, lado=logos.SELLO_LADO
        )
    except logos.LogoInvalido as e:
        error(413 if e.codigo == "sello_muy_grande" else 422, e.codigo)
    n.tema = {**(n.tema or {}), **logos.guardar_sello(n.slug, img)}
    await session.commit()
    log.info("sello actualizado: %s", slug)
    return await _responder(session, n)


@router.delete("/negocios/{slug}/sello")
async def borrar_sello(slug: str, session: SessionDep) -> dict[str, Any]:
    """Quita la imagen del sello (el emoji, si hay, vuelve a usarse). Funciona en cualquier plan."""
    n = await _por_slug(session, slug)
    n.tema = {k: v for k, v in (n.tema or {}).items() if k != "sello_url"}
    await session.commit()
    logos.borrar_sello(n.slug)
    return await _responder(session, n)
