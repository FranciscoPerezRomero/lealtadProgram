"""Configuración de tests.

Usan SELLIFY_TEST_DATABASE_URL (o la base de .env con sufijo _test) y la
vacían antes de cada test. Por seguridad se niegan a correr si el nombre de
la base no termina en "_test".
"""

import os
from collections.abc import AsyncIterator
from dataclasses import dataclass

from dotenv import dotenv_values

_env = dotenv_values(".env")
_url = os.environ.get("SELLIFY_TEST_DATABASE_URL") or (
    (_env.get("SELLIFY_DATABASE_URL") or os.environ.get("SELLIFY_DATABASE_URL", "")).rsplit("/", 1)[0]
    + "/sellify_test"
)
if not _url.rsplit("/", 1)[-1].endswith("_test"):
    raise RuntimeError(f"Los tests solo corren contra una base *_test, no {_url!r}")
os.environ["SELLIFY_DATABASE_URL"] = _url
os.environ["SELLIFY_DOMINIO_BASE"] = "sellos.test"
os.environ["SELLIFY_COOKIES_SEGURAS"] = "false"
os.environ.setdefault("SELLIFY_JWT_SECRET", "secreto-de-tests-con-longitud-suficiente-32b")

import pytest  # noqa: E402
from httpx import ASGITransport, AsyncClient  # noqa: E402
from sqlalchemy import text  # noqa: E402
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine  # noqa: E402

from app.core.database import SessionLocal  # noqa: E402
from app.core.security import hashear  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Negocio, UsuarioTendero  # noqa: E402

PASSWORD = "password-de-prueba"


@pytest.fixture(autouse=True)
async def base_limpia() -> AsyncIterator[None]:
    engine = create_async_engine(_url)
    async with engine.begin() as conn:
        await conn.execute(
            text("TRUNCATE negocios, usuarios_tendero, clientes, tarjetas, movimientos RESTART IDENTITY CASCADE")
        )
    await engine.dispose()
    yield


@pytest.fixture
async def db() -> AsyncIterator[AsyncSession]:
    """Sesión dentro de una transacción que se revierte (tests del esquema)."""
    engine = create_async_engine(_url)
    async with engine.connect() as conn:
        trans = await conn.begin()
        session = AsyncSession(bind=conn, join_transaction_mode="create_savepoint")
        try:
            yield session
        finally:
            await session.close()
            await trans.rollback()
    await engine.dispose()


@pytest.fixture
async def api() -> AsyncIterator[None]:
    """Arranca la app con su lifespan (incluye el LISTEN de notificaciones)."""
    async with app.router.lifespan_context(app):
        yield


def cliente_http(slug: str) -> AsyncClient:
    return AsyncClient(transport=ASGITransport(app=app), base_url=f"http://{slug}.sellos.test")


@dataclass
class NegocioPrueba:
    negocio: Negocio
    dueno: UsuarioTendero
    cajero: UsuarioTendero


async def crear_negocio(slug: str = "cafe", **kw: object) -> NegocioPrueba:
    async with SessionLocal() as s:
        n = Negocio(slug=slug, nombre=f"Negocio {slug}", premio="1 café gratis", **kw)
        s.add(n)
        await s.flush()
        h = await hashear(PASSWORD)
        d = UsuarioTendero(negocio_id=n.id, email=f"dueno@{slug}.mx", password_hash=h, rol="dueno")
        c = UsuarioTendero(negocio_id=n.id, email=f"cajero@{slug}.mx", password_hash=h, rol="cajero")
        s.add_all([d, c])
        await s.commit()
        return NegocioPrueba(n, d, c)


@pytest.fixture
async def cafe(api: None) -> NegocioPrueba:
    return await crear_negocio("cafe")


async def registrar(http: AsyncClient, telefono: str = "5512345678", pin: str = "1234") -> dict:
    r = await http.post(
        "/api/registrar", json={"telefono": telefono, "nombre": "Ana", "pin": pin, "acepta_privacidad": True}
    )
    assert r.status_code == 201, r.text
    return r.json()


async def login(http: AsyncClient, email: str) -> None:
    r = await http.post("/api/auth/login", json={"email": email, "password": PASSWORD})
    assert r.status_code == 200, r.text
