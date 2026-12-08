"""Lectura del estado de una tarjeta, en las dos vistas: cliente y panel."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Cliente, Negocio, Tarjeta
from app.services import recompensas
from app.services.telefono import enmascarar


@dataclass
class TarjetaCompleta:
    tarjeta: Tarjeta
    cliente: Cliente


async def por_token(
    session: AsyncSession, negocio_id: int, token: str | None, *, releer: bool = False
) -> TarjetaCompleta | None:
    """releer=True fuerza valores frescos de la base aunque el objeto ya esté en la sesión."""
    if not token:
        return None
    fila = (
        await session.execute(
            select(Tarjeta, Cliente)
            .join(Cliente, Cliente.id == Tarjeta.cliente_id)
            .where(Tarjeta.token == token, Tarjeta.negocio_id == negocio_id)
            .execution_options(populate_existing=releer)
        )
    ).first()
    return TarjetaCompleta(fila[0], fila[1]) if fila else None


async def por_telefono(session: AsyncSession, negocio_id: int, telefono: str) -> TarjetaCompleta | None:
    fila = (
        await session.execute(
            select(Tarjeta, Cliente)
            .join(Cliente, Cliente.id == Tarjeta.cliente_id)
            .where(Cliente.telefono == telefono, Cliente.negocio_id == negocio_id)
        )
    ).first()
    return TarjetaCompleta(fila[0], fila[1]) if fila else None


def proximo_sello(tarjeta: Tarjeta, negocio: Negocio) -> datetime | None:
    if tarjeta.ultimo_sello_at is None or negocio.horas_entre_sellos == 0:
        return None
    return tarjeta.ultimo_sello_at + timedelta(hours=negocio.horas_entre_sellos)


def vista_cliente(tc: TarjetaCompleta, negocio: Negocio) -> dict[str, Any]:
    t = tc.tarjeta
    return {
        "nombre": tc.cliente.nombre,
        "token": t.token,  # va dentro del QR personal
        "sellos": t.sellos,
        "meta_sellos": negocio.meta_sellos,
        "premio": negocio.premio,
        "premio_disponible": t.sellos >= negocio.meta_sellos,  # la meta (compatibilidad)
        "recompensas": recompensas.con_estado(negocio, t),
        "canjes_total": t.canjes_total,
        "debe_cambiar_pin": tc.cliente.pin_temporal,  # entró con el PIN que le dieron en caja
    }


def vista_panel(tc: TarjetaCompleta, negocio: Negocio) -> dict[str, Any]:
    t = tc.tarjeta
    proximo = proximo_sello(t, negocio)
    return {
        "token": t.token,
        "cliente_id": tc.cliente.id,
        "nombre": tc.cliente.nombre,
        "telefono": enmascarar(tc.cliente.telefono),
        "sellos": t.sellos,
        "meta_sellos": negocio.meta_sellos,
        "premio": negocio.premio,
        "premio_disponible": t.sellos >= negocio.meta_sellos,  # la meta (compatibilidad)
        "recompensas": recompensas.con_estado(negocio, t),
        "canjes_total": t.canjes_total,
        "ultimo_sello_at": t.ultimo_sello_at,
        "proximo_sello_at": proximo,
        "cliente_desde": tc.cliente.created_at,
    }
