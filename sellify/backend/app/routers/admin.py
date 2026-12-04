"""API de administración (super admin) para Hatchway.

- Solo accesible desde el propio VPS: Nginx responde 404 a /api/admin/ desde fuera,
  y Hatchway llama directo a http://127.0.0.1:8050.
- Autenticación: `Authorization: Bearer <SELLIFY_ADMIN_TOKEN>`.
- No depende del Host (a diferencia del resto de la API).
- Contrato: PLAN_INTEGRACION_HATCHWAY.md, sección "Fase B".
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
from app.services import certificados, logos, recompensas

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


class Tema(BaseModel):
    model_config = ConfigDict(extra="forbid")
    color_primario: str | None = Field(default=None, pattern=_COLOR)
    color_secundario: str | None = Field(default=None, pattern=_COLOR)
    color_texto: str | None = Field(default=None, pattern=_COLOR)
    icono_sello: str | None = Field(default=None, max_length=8)
    texto_bienvenida: str | None = Field(default=None, max_length=200)


class DatosLegales(BaseModel):
    model_config = ConfigDict(extra="forbid")
    responsable: str | None = Field(default=None, max_length=200)
    domicilio: str | None = Field(default=None, max_length=300)
    contacto: str | None = Field(default=None, max_length=200)


Plan = Literal["basico", "pro", "premium"]


class Recompensa(BaseModel):
    model_config = ConfigDict(extra="forbid")
    sellos: int = Field(ge=1, le=recompensas.MAX_SELLOS)
    premio: str = Field(min_length=1, max_length=recompensas.MAX_PREMIO)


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
    pagado_hasta: date | None = None
    tema: Tema = Tema()
    datos_legales: DatosLegales = DatosLegales()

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
    pagado_hasta: date | None = None
    tema: Tema | None = None
    datos_legales: DatosLegales | None = None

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
           (SELECT count(*) FROM movimientos m WHERE m.negocio_id = n.id AND m.tipo = 'sello'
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
        "recompensas": recompensas.lista(n),
        "horas_entre_sellos": n.horas_entre_sellos,
        "tema": n.tema or {},
        # URL absoluta del logo (para el cartel de Hatchway); null si no tiene.
        "logo": f"https://{n.slug}.{get_settings().dominio_base}{n.tema['logo_url']}"
        if (n.tema or {}).get("logo_url")
        else None,
        "datos_legales": n.datos_legales or {},
        "certificado": certificados.estado(n.slug),
        "es_demo": n.es_demo,
        "created_at": n.created_at,
        "metricas": metricas,
    }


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
    )
    recompensas.aplicar(n, datos.lista_recompensas())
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


@router.post("/negocios/{slug}/usuarios/reset-password")
async def reset_password(slug: str, datos: ResetIn, session: SessionDep) -> dict[str, Any]:
    n = await _por_slug(session, slug)
    password = _password()
    email = str(datos.email).lower()
    r = await session.execute(
        update(UsuarioTendero)
        .where(UsuarioTendero.negocio_id == n.id, UsuarioTendero.email == email)
        .values(password_hash=await hashear(password), debe_cambiar_password=True, activo=True)
    )
    if r.rowcount == 0:
        error(404, "usuario_no_encontrado")
    await session.commit()
    return {"email": email, "password_temporal": password}


@router.post("/negocios/{slug}/certificado", status_code=202)
async def certificado(slug: str, session: SessionDep) -> dict[str, Any]:
    n = await _por_slug(session, slug)
    certificados.solicitar(n.slug)
    return await _responder(session, n)


# --- Logo ---------------------------------------------------------------------


async def _leer_cuerpo(request: Request) -> bytes:
    """Lee el cuerpo con tope: no confía en Content-Length."""
    datos = bytearray()
    async for parte in request.stream():
        datos += parte
        if len(datos) > logos.MAX_BYTES:
            error(413, "logo_muy_grande", max_bytes=logos.MAX_BYTES)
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
    n.tema = {k: v for k, v in (n.tema or {}).items() if k not in ("logo_url", "iconos_app")}
    await session.commit()
    logos.borrar(n.slug)
    return await _responder(session, n)
