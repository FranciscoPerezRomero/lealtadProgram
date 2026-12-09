"""Hash de contraseñas/PINs (argon2) y JWT del panel."""

import asyncio
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
from pwdlib import PasswordHash
from pwdlib.hashers.argon2 import Argon2Hasher

from app.core.config import get_settings

_hasher = PasswordHash((Argon2Hasher(),))
# Hash de relleno: se verifica contra él cuando el usuario no existe, para que
# el tiempo de respuesta no revele qué correos o teléfonos están registrados.
_HASH_RELLENO = _hasher.hash("relleno-sellify")


async def hashear(secreto: str) -> str:
    # argon2 tarda ~50 ms de CPU: se ejecuta fuera del event loop.
    return await asyncio.to_thread(_hasher.hash, secreto)


async def verificar(secreto: str, hash_guardado: str | None) -> bool:
    return await asyncio.to_thread(_hasher.verify, secreto, hash_guardado or _HASH_RELLENO) and (
        hash_guardado is not None
    )


def crear_jwt(usuario_id: int, negocio_id: int, rol: str) -> str:
    s = get_settings()
    ahora = datetime.now(UTC)
    payload = {
        "sub": str(usuario_id),
        "neg": negocio_id,
        "rol": rol,
        "iat": ahora,
        "t": ahora.timestamp(),  # iat con fracciones de segundo, para cortar sesiones con exactitud
        "exp": ahora + timedelta(hours=s.jwt_horas),
    }
    return jwt.encode(payload, s.jwt_secret, algorithm="HS256")


def leer_jwt(token: str) -> dict[str, Any] | None:
    try:
        return jwt.decode(token, get_settings().jwt_secret, algorithms=["HS256"])
    except jwt.PyJWTError:
        return None
