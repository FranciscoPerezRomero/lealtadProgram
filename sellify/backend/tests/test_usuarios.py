"""Usuarios del panel (contrato v1.5): listar, poner contraseña, desactivar, y cierre de sesiones."""

from collections.abc import AsyncIterator
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient

from app import cli
from app.core.config import get_settings
from app.main import app
from tests.conftest import PASSWORD, cliente_http, crear_negocio
from tests.test_panel import codigo

TOKEN = "t" * 40
ELEGIDA = "la-que-pidio-el-dueno"


@pytest.fixture
async def adm(api: None, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> AsyncIterator[AsyncClient]:
    monkeypatch.setattr(get_settings(), "admin_token", TOKEN)
    monkeypatch.setattr(get_settings(), "dir_certificados", str(tmp_path))
    await crear_negocio("cafe")  # dueno@cafe.mx y cajero@cafe.mx
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://127.0.0.1:8050/api/admin/v1",
        headers={"Authorization": f"Bearer {TOKEN}"},
    ) as c:
        yield c


async def _sesion(email: str, password: str = PASSWORD) -> AsyncClient:
    c = cliente_http("cafe")
    r = await c.post("/api/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return c


async def _entra(email: str, password: str) -> bool:
    async with cliente_http("cafe") as c:
        return (await c.post("/api/auth/login", json={"email": email, "password": password})).status_code == 200


async def test_listar_usuarios(adm: AsyncClient) -> None:
    await adm.post("/negocios/cafe/usuarios", json={"email": "Otra@Cafe.mx"})
    lista = (await adm.get("/negocios/cafe/usuarios")).json()
    assert [(u["email"], u["rol"]) for u in lista] == [
        ("dueno@cafe.mx", "dueno"),  # el dueño primero
        ("cajero@cafe.mx", "cajero"),
        ("otra@cafe.mx", "cajero"),
    ]
    assert set(lista[0]) == {"email", "rol", "activo", "debe_cambiar_password", "created_at"}
    assert (await adm.get("/negocios/nada/usuarios")).status_code == 404


async def test_poner_contrasena_elegida_cierra_sesiones(adm: AsyncClient) -> None:
    abierta = await _sesion("cajero@cafe.mx")
    assert (await abierta.get("/api/auth/yo")).status_code == 200

    r = await adm.post("/negocios/cafe/usuarios/reset-password", json={"email": "cajero@cafe.mx", "password": ELEGIDA})
    assert r.status_code == 200, r.text
    assert r.json()["password_temporal"] is None
    assert r.json()["usuario"]["debe_cambiar_password"] is False

    # La sesión que ya estaba abierta se cierra; con la nueva entra sin que le pidan cambiarla.
    r = await abierta.get("/api/auth/yo")
    assert r.status_code == 401 and codigo(r) == "sin_sesion"
    await abierta.aclose()
    assert not await _entra("cajero@cafe.mx", PASSWORD)
    async with cliente_http("cafe") as c:
        yo = await c.post("/api/auth/login", json={"email": "cajero@cafe.mx", "password": ELEGIDA})
        assert yo.json()["debe_cambiar_password"] is False
    # El dueño no se tocó.
    assert await _entra("dueno@cafe.mx", PASSWORD)


async def test_reset_temporal_sigue_igual(adm: AsyncClient) -> None:
    r = (await adm.post("/negocios/cafe/usuarios/reset-password", json={"email": "cajero@cafe.mx"})).json()
    assert len(r["password_temporal"]) >= 8 and r["usuario"]["debe_cambiar_password"] is True
    r = await adm.post("/negocios/cafe/usuarios/reset-password", json={"email": "cajero@cafe.mx", "password": "corta"})
    assert r.status_code == 422


async def test_desactivar_y_activar_cajero(adm: AsyncClient) -> None:
    abierta = await _sesion("cajero@cafe.mx")
    r = await adm.post("/negocios/cafe/usuarios/desactivar", json={"email": "cajero@cafe.mx"})
    assert r.status_code == 200 and r.json()["activo"] is False
    assert (await abierta.get("/api/auth/yo")).status_code == 401
    await abierta.aclose()
    assert not await _entra("cajero@cafe.mx", PASSWORD)

    assert (await adm.post("/negocios/cafe/usuarios/activar", json={"email": "cajero@cafe.mx"})).json()["activo"]
    assert await _entra("cajero@cafe.mx", PASSWORD)
    r = await adm.post("/negocios/cafe/usuarios/desactivar", json={"email": "nadie@cafe.mx"})
    assert r.status_code == 404 and codigo(r) == "usuario_no_encontrado"


async def test_no_se_desactiva_al_unico_dueno(adm: AsyncClient) -> None:
    r = await adm.post("/negocios/cafe/usuarios/desactivar", json={"email": "dueno@cafe.mx"})
    assert r.status_code == 409 and codigo(r) == "ultimo_dueno"
    await adm.post("/negocios/cafe/usuarios", json={"email": "socia@cafe.mx", "rol": "dueno"})
    assert (await adm.post("/negocios/cafe/usuarios/desactivar", json={"email": "dueno@cafe.mx"})).status_code == 200


async def test_cambiar_mi_contrasena_cierra_otros_dispositivos(adm: AsyncClient) -> None:
    celular = await _sesion("dueno@cafe.mx")
    compu = await _sesion("dueno@cafe.mx")
    r = await compu.post("/api/auth/cambiar-password", json={"actual": PASSWORD, "nueva": ELEGIDA})
    assert r.status_code == 200, r.text
    assert (await compu.get("/api/auth/yo")).status_code == 200  # aquí sigue (cookie renovada)
    assert (await celular.get("/api/auth/yo")).status_code == 401  # en el otro dispositivo se cierra
    await celular.aclose()
    await compu.aclose()


async def test_cli_fijar_password_a_todos_los_cajeros(adm: AsyncClient, monkeypatch: pytest.MonkeyPatch) -> None:
    await adm.post("/negocios/cafe/usuarios", json={"email": "otra@cafe.mx"})
    monkeypatch.setattr(cli.getpass, "getpass", lambda _prompt="": ELEGIDA)
    await cli.fijar_password(cli._parser().parse_args(["fijar-password", "--slug", "cafe", "--todos", "--rol", "cajero"]))
    assert await _entra("cajero@cafe.mx", ELEGIDA) and await _entra("otra@cafe.mx", ELEGIDA)
    assert await _entra("dueno@cafe.mx", PASSWORD)  # solo cajeros


async def test_cli_usuarios_lista(adm: AsyncClient, capsys: pytest.CaptureFixture[str]) -> None:
    await cli.listar_usuarios(cli._parser().parse_args(["usuarios", "--slug", "cafe"]))
    salida = capsys.readouterr().out
    assert "dueno@cafe.mx" in salida and "cajero@cafe.mx" in salida and "temporal" in salida
