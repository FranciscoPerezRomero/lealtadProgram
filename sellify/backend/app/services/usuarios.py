"""Usuarios del panel (dueño y cajeros): contraseñas y sesiones, en un solo lugar.

Lo usan el panel (cambiar mi contraseña), la API de admin (Hatchway) y el CLI.
"""

from datetime import UTC, datetime
from typing import Any

from app.core.security import hashear
from app.models import UsuarioTendero

PASSWORD_MIN = 8


async def fijar_password(u: UsuarioTendero, password: str, *, temporal: bool) -> None:
    """Cambia la contraseña y cierra todas las sesiones abiertas antes de este momento.

    temporal=True: se la dieron (generada); al entrar se le obliga a cambiarla.
    """
    u.password_hash = await hashear(password)
    u.debe_cambiar_password = temporal
    u.sesiones_desde = datetime.now(UTC)


def cerrar_sesiones(u: UsuarioTendero) -> None:
    u.sesiones_desde = datetime.now(UTC)


def vista(u: UsuarioTendero) -> dict[str, Any]:
    return {
        "email": u.email,
        "rol": u.rol,
        "activo": u.activo,
        "debe_cambiar_password": u.debe_cambiar_password,
        "created_at": u.created_at,
    }
