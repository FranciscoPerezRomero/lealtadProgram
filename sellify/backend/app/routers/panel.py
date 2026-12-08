"""Endpoints del panel del negocio (cajero y dueño)."""

import secrets
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Body, Query
from sqlalchemy import select, text

from app.core.config import get_settings
from app.core.errores import error
from app.core.security import hashear
from app.models import Cliente, Movimiento, Tarjeta
from app.services import planes, recompensas, sellos, tarjetas, telefono
from app.services.auth_panel import DuenoDep, TenderoDep
from app.services.tenant import NegocioActivoDep, NegocioDep, SessionDep

router = APIRouter(prefix="/api/panel", tags=["panel"])

DIAS_AVISO_PAGO = 5


def _token_limpio(token: str) -> str:
    """Acepta el token tal cual o una URL que termine en él (por si el QR trae URL)."""
    return token.strip().rsplit("/", 1)[-1]


@router.get("/tarjeta/{token}")
async def ver_tarjeta(token: str, negocio: NegocioDep, _u: TenderoDep, session: SessionDep) -> dict[str, Any]:
    tc = await tarjetas.por_token(session, negocio.id, _token_limpio(token))
    if tc is None:
        error(404, "tarjeta_no_encontrada")
    return tarjetas.vista_panel(tc, negocio)


@router.get("/buscar")
async def buscar(
    negocio: NegocioDep, _u: TenderoDep, session: SessionDep, tel: str = Query(alias="telefono", max_length=30)
) -> dict[str, Any]:
    try:
        normalizado = telefono.normalizar(tel)
    except ValueError:
        error(422, "telefono_invalido")
    tc = await tarjetas.por_telefono(session, negocio.id, normalizado)
    if tc is None:
        error(404, "cliente_no_encontrado")
    return tarjetas.vista_panel(tc, negocio)


@router.post("/sello/{token}")
async def sello(token: str, negocio: NegocioActivoDep, usuario: TenderoDep, session: SessionDep) -> dict[str, Any]:
    tc, cantidad = await sellos.dar_sello(session, negocio, _token_limpio(token), usuario.id)
    return {**tarjetas.vista_panel(tc, negocio), "sellos_sumados": cantidad}


@router.post("/canjear/{token}")
async def canjear(
    token: str,
    negocio: NegocioActivoDep,
    usuario: TenderoDep,
    session: SessionDep,
    sellos_premio: int | None = Body(default=None, embed=True, alias="sellos", ge=1, le=50),
) -> dict[str, Any]:
    """Sin cuerpo (o con la meta) canjea la meta; `{"sellos": 2}` canjea el premio intermedio de 2 sellos."""
    tc = await sellos.canjear(session, negocio, _token_limpio(token), usuario.id, sellos_premio)
    return tarjetas.vista_panel(tc, negocio)


@router.get("/estado")
async def estado(negocio: NegocioDep, usuario: TenderoDep) -> dict[str, Any]:
    hoy = datetime.now(ZoneInfo(get_settings().zona_horaria)).date()
    dias = (negocio.pagado_hasta - hoy).days if negocio.pagado_hasta else None
    return {
        "negocio": negocio.nombre,
        "slug": negocio.slug,
        "plan": negocio.plan,
        "activo": negocio.activo,
        "es_demo": negocio.es_demo,
        "meta_sellos": negocio.meta_sellos,
        "premio": negocio.premio,
        "recompensas": recompensas.lista(negocio),
        "funciones": planes.funciones(negocio),
        "doble_sello": planes.doble_sello(negocio),
        "horas_entre_sellos": negocio.horas_entre_sellos,
        "usuario": {"email": usuario.email, "rol": usuario.rol},
        # El aviso de pago solo lo ve el dueño.
        "pagado_hasta": negocio.pagado_hasta if usuario.rol == "dueno" else None,
        "aviso_pago": usuario.rol == "dueno" and dias is not None and dias <= DIAS_AVISO_PAGO,
        "dias_para_vencer": dias if usuario.rol == "dueno" else None,
    }


@router.get("/metricas")
async def metricas(negocio: NegocioDep, _u: DuenoDep, session: SessionDep) -> dict[str, Any]:
    """Del paquete Pro: clientes registrados y premios entregados, más lo de hoy."""
    if not planes.tiene(negocio, "metricas_dia"):
        error(403, "requiere_plan", funcion="metricas_dia", plan_minimo="pro")
    tz = get_settings().zona_horaria
    fila = (
        await session.execute(
            text("""
                WITH inicio AS (SELECT date_trunc('day', now() AT TIME ZONE :tz) AT TIME ZONE :tz AS t)
                SELECT
                  (SELECT count(*) FROM clientes c, inicio WHERE c.negocio_id = :n AND c.created_at >= inicio.t),
                  (SELECT coalesce(sum(m.cantidad), 0) FROM movimientos m, inicio
                    WHERE m.negocio_id = :n AND m.tipo = 'sello' AND m.created_at >= inicio.t),
                  (SELECT count(*) FROM movimientos m, inicio
                    WHERE m.negocio_id = :n AND m.tipo = 'canje' AND m.created_at >= inicio.t),
                  (SELECT count(*) FROM clientes c WHERE c.negocio_id = :n),
                  (SELECT count(*) FROM movimientos m WHERE m.negocio_id = :n AND m.tipo = 'canje')
            """),
            {"tz": tz, "n": negocio.id},
        )
    ).one()
    return {
        "hoy": {"clientes_nuevos": fila[0], "sellos": fila[1], "canjes": fila[2]},
        "clientes_total": fila[3],
        "premios_total": fila[4],
    }


@router.post("/clientes/{cliente_id}/reset-pin")
async def reset_pin(cliente_id: int, negocio: NegocioDep, usuario: TenderoDep, session: SessionDep) -> dict[str, str]:
    """El dueño o el cajero verifican al cliente en persona y le dictan este PIN temporal.

    Al entrar con él, la tarjeta le pide al cliente crear uno propio (`pin_temporal`).
    """
    cliente = await session.get(Cliente, cliente_id)
    if cliente is None or cliente.negocio_id != negocio.id:
        error(404, "cliente_no_encontrado")
    pin = f"{secrets.randbelow(10_000):04d}"
    cliente.pin_hash = await hashear(pin)
    cliente.pin_intentos = 0
    cliente.pin_bloqueado_hasta = None
    cliente.pin_temporal = True
    tarjeta_id = await session.scalar(select(Tarjeta.id).where(Tarjeta.cliente_id == cliente.id))
    if tarjeta_id is not None:
        session.add(Movimiento(tarjeta_id=tarjeta_id, negocio_id=negocio.id, tipo="reset_pin", cantidad=0, tendero_id=usuario.id))
    await session.commit()
    return {"pin_temporal": pin}
