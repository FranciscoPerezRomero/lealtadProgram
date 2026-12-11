"""Endpoints del cliente final. El negocio sale del subdominio."""

import secrets
from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi import APIRouter, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.core import cookies
from app.core.errores import error
from app.core.security import hashear, verificar
from app.models import Cliente, Tarjeta
from app.services import planes, recompensas, tarjetas, telefono
from app.services.privacidad import aviso
from app.services.tenant import NegocioActivoDep, NegocioDep, SessionDep

router = APIRouter(prefix="/api", tags=["publico"])

MAX_INTENTOS_PIN = 5
BLOQUEO_PIN = timedelta(minutes=15)
PIN = Field(pattern=r"^\d{4}$")


class TelefonoIn(BaseModel):
    telefono: str = Field(max_length=30)

    @field_validator("telefono")
    @classmethod
    def _normalizar(cls, v: str) -> str:
        try:
            return telefono.normalizar(v)
        except ValueError:
            raise ValueError("telefono_invalido") from None


class RegistroIn(TelefonoIn):
    nombre: str = Field(min_length=1, max_length=60)
    pin: str = PIN
    acepta_privacidad: bool

    @field_validator("nombre")
    @classmethod
    def _limpiar(cls, v: str) -> str:
        v = " ".join(v.split())
        if not v:
            raise ValueError("nombre_vacio")
        return v


class EntrarIn(TelefonoIn):
    pin: str = PIN


class CambiarPinIn(BaseModel):
    pin_actual: str = PIN
    pin_nuevo: str = PIN


async def _comprobar_pin(session: SessionDep, cliente: Cliente, pin: str) -> None:
    """Revisa el PIN con el mismo límite de intentos para entrar y para cambiarlo (lanza 401/423)."""
    ahora = datetime.now(UTC)
    if cliente.pin_bloqueado_hasta and cliente.pin_bloqueado_hasta > ahora:
        error(423, "pin_bloqueado", hasta=cliente.pin_bloqueado_hasta.isoformat())

    if not await verificar(pin, cliente.pin_hash):
        cliente.pin_intentos += 1
        if cliente.pin_intentos >= MAX_INTENTOS_PIN:
            cliente.pin_intentos = 0
            cliente.pin_bloqueado_hasta = ahora + BLOQUEO_PIN
            hasta = cliente.pin_bloqueado_hasta.isoformat()
            await session.commit()
            error(423, "pin_bloqueado", hasta=hasta)
        restantes = MAX_INTENTOS_PIN - cliente.pin_intentos
        await session.commit()
        error(401, "pin_incorrecto", intentos_restantes=restantes)

    cliente.pin_intentos = 0
    cliente.pin_bloqueado_hasta = None


def _con_sesion(datos: dict[str, Any], token: str) -> JSONResponse:
    r = JSONResponse(datos)
    cookies.poner(r, cookies.nombre_tarjeta(), token, cookies.UN_ANIO, samesite="lax")
    return r


@router.get("/tema")
async def tema(negocio: NegocioDep) -> dict[str, Any]:
    return {
        "nombre": negocio.nombre,
        "tema": planes.tema(negocio),  # sin el sello personalizado si el plan no lo incluye
        "meta_sellos": negocio.meta_sellos,
        "premio": negocio.premio,
        "recompensas": recompensas.lista(negocio),
        "doble_sello": planes.doble_sello(negocio),  # {"dias": [2], "hoy": true} o null
        "ingles": planes.ingles(negocio),  # la tarjeta ofrece el botón ES / EN
        "activo": negocio.activo,
        "es_demo": negocio.es_demo,
    }


@router.post("/identificar")
async def identificar(datos: TelefonoIn, negocio: NegocioActivoDep, session: SessionDep) -> dict[str, bool]:
    existe = await session.scalar(
        select(Cliente.id).where(Cliente.negocio_id == negocio.id, Cliente.telefono == datos.telefono)
    )
    return {"existe": existe is not None}


@router.post("/registrar", status_code=201)
async def registrar(datos: RegistroIn, negocio: NegocioActivoDep, session: SessionDep) -> JSONResponse:
    if not datos.acepta_privacidad:
        error(422, "privacidad_requerida")
    cliente = Cliente(
        negocio_id=negocio.id,
        telefono=datos.telefono,
        nombre=datos.nombre,
        pin_hash=await hashear(datos.pin),
        privacidad_aceptada_at=datetime.now(UTC),
    )
    session.add(cliente)
    try:
        await session.flush()
    except IntegrityError:
        await session.rollback()
        error(409, "ya_registrado")
    tarjeta = Tarjeta(cliente_id=cliente.id, negocio_id=negocio.id, token=secrets.token_urlsafe(24))
    session.add(tarjeta)
    await session.commit()
    await session.refresh(tarjeta)
    tc = tarjetas.TarjetaCompleta(tarjeta, cliente)
    r = _con_sesion(tarjetas.vista_cliente(tc, negocio), tarjeta.token)
    r.status_code = 201
    return r


@router.post("/entrar")
async def entrar(datos: EntrarIn, negocio: NegocioActivoDep, session: SessionDep) -> JSONResponse:
    cliente = await session.scalar(
        select(Cliente)
        .where(Cliente.negocio_id == negocio.id, Cliente.telefono == datos.telefono)
        .with_for_update()
    )
    if cliente is None:
        await verificar(datos.pin, None)  # mismo tiempo de respuesta que un PIN incorrecto
        error(404, "no_registrado")

    await _comprobar_pin(session, cliente, datos.pin)
    await session.commit()
    tc = await tarjetas.por_telefono(session, negocio.id, datos.telefono)
    assert tc is not None
    return _con_sesion(tarjetas.vista_cliente(tc, negocio), tc.tarjeta.token)


@router.get("/tarjeta")
async def mi_tarjeta(request: Request, negocio: NegocioDep, session: SessionDep) -> Any:
    tc = await tarjetas.por_token(session, negocio.id, request.cookies.get(cookies.nombre_tarjeta()))
    if tc is None:
        r = JSONResponse({"detail": {"codigo": "sin_sesion"}}, status_code=401)
        cookies.borrar(r, cookies.nombre_tarjeta())
        return r
    return tarjetas.vista_cliente(tc, negocio)


@router.post("/cambiar-pin")
async def cambiar_pin(datos: CambiarPinIn, request: Request, negocio: NegocioDep, session: SessionDep) -> dict[str, Any]:
    """El cliente cambia su PIN desde su tarjeta (obligatorio si entró con uno temporal dado en caja)."""
    tc = await tarjetas.por_token(session, negocio.id, request.cookies.get(cookies.nombre_tarjeta()))
    if tc is None:
        error(401, "sin_sesion")
    cliente = await session.scalar(select(Cliente).where(Cliente.id == tc.cliente.id).with_for_update())
    assert cliente is not None
    await _comprobar_pin(session, cliente, datos.pin_actual)
    if datos.pin_nuevo == datos.pin_actual:
        error(422, "pin_igual")
    cliente.pin_hash = await hashear(datos.pin_nuevo)
    cliente.pin_temporal = False
    await session.commit()
    return tarjetas.vista_cliente(tc, negocio)


@router.post("/salir", status_code=204)
async def salir(response: Response) -> None:
    cookies.borrar(response, cookies.nombre_tarjeta())


@router.get("/manifest")
async def manifest(negocio: NegocioDep) -> JSONResponse:
    tema = negocio.tema or {}
    iconos = tema.get("iconos_app") or {}  # generados al subir el logo
    datos = {
        "name": negocio.nombre,
        "short_name": negocio.nombre[:12],
        "description": f"Tarjeta de lealtad de {negocio.nombre}",
        "start_url": "/",
        "scope": "/",
        "display": "standalone",
        "background_color": tema.get("color_secundario", "#ffffff"),
        "theme_color": tema.get("color_primario", "#1f2937"),
        "icons": [
            {"src": iconos.get("192", "/icon-192.png"), "sizes": "192x192", "type": "image/png"},
            {"src": iconos.get("512", "/icon-512.png"), "sizes": "512x512", "type": "image/png", "purpose": "any maskable"},
        ],
    }
    return JSONResponse(datos, media_type="application/manifest+json")


@router.get("/privacidad")
async def privacidad(negocio: NegocioDep) -> dict[str, str]:
    return {"negocio": negocio.nombre, "texto": aviso(negocio)}
