"""Cookies de sesión.

Sin atributo Domain: cada cookie queda atada a su subdominio, así un negocio
nunca ve la sesión de otro. Con HTTPS se usa el prefijo __Host-, que el
navegador solo acepta si la cookie es Secure, Path=/ y sin Domain.
"""

from fastapi import Response

from app.core.config import get_settings

UN_ANIO = 60 * 60 * 24 * 365


def _nombre(base: str) -> str:
    return f"__Host-{base}" if get_settings().cookies_seguras else base


def nombre_tarjeta() -> str:
    return _nombre("sellify_tarjeta")


def nombre_panel() -> str:
    return _nombre("sellify_panel")


def poner(response: Response, nombre: str, valor: str, max_age: int, samesite: str) -> None:
    response.set_cookie(
        nombre,
        valor,
        max_age=max_age,
        path="/",
        httponly=True,
        secure=get_settings().cookies_seguras,
        samesite=samesite,  # type: ignore[arg-type]
    )


def borrar(response: Response, nombre: str) -> None:
    response.delete_cookie(nombre, path="/", secure=get_settings().cookies_seguras, httponly=True)
