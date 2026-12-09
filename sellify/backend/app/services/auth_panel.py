"""Dependencias del panel: tendero autenticado por cookie JWT, atado al subdominio."""

from typing import Annotated

from fastapi import Depends, Request

from app.core import cookies
from app.core.errores import error
from app.core.security import leer_jwt
from app.models import UsuarioTendero
from app.services.tenant import NegocioDep, SessionDep


async def get_tendero(request: Request, negocio: NegocioDep, session: SessionDep) -> UsuarioTendero:
    token = request.cookies.get(cookies.nombre_panel())
    datos = leer_jwt(token) if token else None
    # El JWT de un negocio no sirve en el subdominio de otro.
    if datos is None or datos.get("neg") != negocio.id:
        error(401, "sin_sesion")
    usuario = await session.get(UsuarioTendero, int(datos["sub"]))
    if usuario is None or not usuario.activo or usuario.negocio_id != negocio.id:
        error(401, "sin_sesion")
    # Sesión abierta antes de un cambio o reinicio de contraseña: ya no vale.
    emitida = float(datos.get("t", datos.get("iat", 0)))  # tokens viejos (sin "t") usan iat
    if usuario.sesiones_desde and emitida < usuario.sesiones_desde.timestamp():
        error(401, "sin_sesion")
    return usuario


async def get_dueno(usuario: Annotated[UsuarioTendero, Depends(get_tendero)]) -> UsuarioTendero:
    if usuario.rol != "dueno":
        error(403, "solo_dueno")
    return usuario


TenderoDep = Annotated[UsuarioTendero, Depends(get_tendero)]
DuenoDep = Annotated[UsuarioTendero, Depends(get_dueno)]
