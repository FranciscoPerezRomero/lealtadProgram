from typing import Any

from fastapi import APIRouter, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy import func, select

from app.core import cookies
from app.core.config import get_settings
from app.core.errores import error
from app.core.security import crear_jwt, verificar
from app.models import UsuarioTendero
from app.services import usuarios
from app.services.auth_panel import TenderoDep
from app.services.tenant import NegocioDep, SessionDep

router = APIRouter(prefix="/api/auth", tags=["auth"])


class LoginIn(BaseModel):
    email: str = Field(max_length=200)
    password: str = Field(max_length=200)


class CambiarPasswordIn(BaseModel):
    actual: str = Field(max_length=200)
    nueva: str = Field(min_length=usuarios.PASSWORD_MIN, max_length=200)


def _yo(u: UsuarioTendero) -> dict[str, Any]:
    return {"email": u.email, "rol": u.rol, "debe_cambiar_password": u.debe_cambiar_password}


@router.post("/login")
async def login(datos: LoginIn, negocio: NegocioDep, session: SessionDep) -> JSONResponse:
    usuario = await session.scalar(
        select(UsuarioTendero).where(
            UsuarioTendero.negocio_id == negocio.id,
            func.lower(UsuarioTendero.email) == datos.email.strip().lower(),
            UsuarioTendero.activo,
        )
    )
    if not await verificar(datos.password, usuario.password_hash if usuario else None) or usuario is None:
        error(401, "credenciales_invalidas")
    return _con_sesion(usuario, negocio.id)


def _con_sesion(usuario: UsuarioTendero, negocio_id: int) -> JSONResponse:
    r = JSONResponse(_yo(usuario))
    token = crear_jwt(usuario.id, negocio_id, usuario.rol)
    # SameSite=Strict: protege los POST del panel contra CSRF.
    cookies.poner(r, cookies.nombre_panel(), token, get_settings().jwt_horas * 3600, samesite="strict")
    return r


@router.post("/logout", status_code=204)
async def logout(response: Response) -> None:
    cookies.borrar(response, cookies.nombre_panel())


@router.get("/yo")
async def yo(usuario: TenderoDep) -> dict[str, Any]:
    return _yo(usuario)


@router.post("/cambiar-password")
async def cambiar_password(
    datos: CambiarPasswordIn, negocio: NegocioDep, usuario: TenderoDep, session: SessionDep
) -> JSONResponse:
    """Cambia la contraseña de quien tiene la sesión abierta en ESTE navegador.

    Cierra sus sesiones en otros dispositivos; en este, la renueva.
    """
    if negocio.es_demo and usuario.rol == "cajero":
        error(403, "demo_no_modificable")  # las credenciales del cajero demo son públicas
    if not await verificar(datos.actual, usuario.password_hash):
        error(401, "password_incorrecta")
    if datos.nueva == datos.actual:
        error(422, "password_igual")
    await usuarios.fijar_password(usuario, datos.nueva, temporal=False)
    await session.commit()
    return _con_sesion(usuario, negocio.id)
