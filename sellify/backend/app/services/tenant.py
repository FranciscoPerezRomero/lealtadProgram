"""Resuelve el negocio a partir del subdominio: <slug>.<dominio_base>."""

from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_session
from app.core.errores import error
from app.models import Negocio


def slug_desde_host(host: str | None) -> str | None:
    if not host:
        return None
    host = host.split(":", 1)[0].lower().rstrip(".")
    sufijo = "." + get_settings().dominio_base
    if not host.endswith(sufijo):
        return None
    slug = host[: -len(sufijo)]
    return slug if slug and "." not in slug else None


async def get_negocio(request: Request, session: Annotated[AsyncSession, Depends(get_session)]) -> Negocio:
    slug = slug_desde_host(request.headers.get("host"))
    if slug is None:
        error(404, "negocio_no_encontrado")
    negocio = await session.scalar(select(Negocio).where(Negocio.slug == slug))
    if negocio is None:
        error(404, "negocio_no_encontrado")
    return negocio


async def get_negocio_activo(negocio: Annotated[Negocio, Depends(get_negocio)]) -> Negocio:
    """Para operaciones que no se permiten con el pago vencido (los sellos NO se pierden)."""
    if not negocio.activo:
        error(403, "negocio_inactivo")
    return negocio


NegocioDep = Annotated[Negocio, Depends(get_negocio)]
NegocioActivoDep = Annotated[Negocio, Depends(get_negocio_activo)]
SessionDep = Annotated[AsyncSession, Depends(get_session)]
