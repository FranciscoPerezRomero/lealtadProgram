"""Recompensas escalonadas: premios intermedios + meta en una sola tarjeta."""

from collections.abc import AsyncIterator
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.main import app
from app.models import Movimiento
from app.services import recompensas
from tests.conftest import cliente_http, crear_negocio, login, registrar
from tests.test_panel import _fijar_sellos, codigo

INTERMEDIOS = [{"sellos": 2, "premio": "1 sticker"}, {"sellos": 5, "premio": "1 galleta"}]


@pytest.fixture
async def escalera(api: None) -> None:
    await crear_negocio("cafe", meta_sellos=10, premios_intermedios=INTERMEDIOS, plan="pro")


def _por_sellos(tarjeta: dict) -> dict[int, dict]:
    return {r["sellos"]: r for r in tarjeta["recompensas"]}


# --- Reglas -----------------------------------------------------------------------


@pytest.mark.parametrize(
    "lista",
    [
        [],
        [{"sellos": i, "premio": "x"} for i in range(1, 7)],  # más de 5
        [{"sellos": 5, "premio": "a"}, {"sellos": 5, "premio": "b"}],  # repetido
        [{"sellos": 5, "premio": "a"}, {"sellos": 2, "premio": "b"}],  # no creciente
        [{"sellos": 0, "premio": "a"}],
        [{"sellos": 51, "premio": "a"}],
        [{"sellos": 3, "premio": "  "}],
        [{"sellos": 3, "premio": "x" * 81}],
        [{"sellos": True, "premio": "a"}],
    ],
)
def test_validar_rechaza(lista: list) -> None:
    with pytest.raises(ValueError):
        recompensas.validar(lista)


def test_validar_normaliza() -> None:
    assert recompensas.validar([{"sellos": 2, "premio": " sticker "}, {"sellos": 10, "premio": "café"}]) == [
        {"sellos": 2, "premio": "sticker"},
        {"sellos": 10, "premio": "café"},
    ]


# --- Canje en el panel --------------------------------------------------------------


async def test_escalera_completa(escalera: None) -> None:
    async with cliente_http("cafe") as cli, cliente_http("cafe") as panel:
        token = (await registrar(cli))["token"]
        await login(panel, "cajero@cafe.mx")
        await _fijar_sellos(token, 2)

        # El cliente ve el sticker disponible; la galleta y la meta todavía no.
        r = _por_sellos((await cli.get("/api/tarjeta")).json())
        assert r[2] == {"sellos": 2, "premio": "1 sticker", "es_meta": False, "canjeado": False, "disponible": True}
        assert not r[5]["disponible"] and not r[10]["disponible"] and r[10]["es_meta"]

        # Canjear el sticker no descuenta sellos y solo se puede una vez por vuelta.
        t = (await panel.post(f"/api/panel/canjear/{token}", json={"sellos": 2})).json()
        assert t["sellos"] == 2
        assert _por_sellos(t)[2]["canjeado"] is True
        assert _por_sellos(t)[2]["disponible"] is False
        r = await panel.post(f"/api/panel/canjear/{token}", json={"sellos": 2})
        assert r.status_code == 409 and codigo(r) == "premio_ya_canjeado"

        # Antes de llegar a 5, la galleta no se puede.
        r = await panel.post(f"/api/panel/canjear/{token}", json={"sellos": 5})
        assert r.status_code == 409 and codigo(r) == "sellos_insuficientes"
        assert r.json()["detail"]["premio"] == "1 galleta"

        # Llega a 11: canjea la meta sin cuerpo (como antes) y empieza otra vuelta con 1 sello.
        await _fijar_sellos(token, 11)
        t = (await panel.post(f"/api/panel/canjear/{token}")).json()
        assert t["sellos"] == 1
        assert t["canjes_total"] == 2
        assert not any(x["canjeado"] for x in t["recompensas"])  # vuelta nueva: todo otra vez

        # Con 2 sellos en la vuelta nueva, el sticker se puede volver a canjear.
        await _fijar_sellos(token, 2)
        assert (await panel.post(f"/api/panel/canjear/{token}", json={"sellos": 2})).status_code == 200

    async with SessionLocal() as s:
        canjes = (await s.execute(select(Movimiento.premio, Movimiento.cantidad).where(Movimiento.tipo == "canje"))).all()
    assert [tuple(c) for c in canjes] == [("1 sticker", 0), ("1 café gratis", -10), ("1 sticker", 0)]


async def test_canjear_meta_por_numero_y_recompensa_invalida(escalera: None) -> None:
    async with cliente_http("cafe") as cli, cliente_http("cafe") as panel:
        token = (await registrar(cli))["token"]
        await login(panel, "cajero@cafe.mx")
        await _fijar_sellos(token, 10)
        r = await panel.post(f"/api/panel/canjear/{token}", json={"sellos": 3})
        assert r.status_code == 422 and codigo(r) == "recompensa_invalida"
        r = await panel.post(f"/api/panel/canjear/{token}", json={"sellos": 10})
        assert r.status_code == 200 and r.json()["sellos"] == 0


async def test_negocio_sin_intermedios_funciona_igual(api: None) -> None:
    await crear_negocio("cafe", meta_sellos=3)
    async with cliente_http("cafe") as cli, cliente_http("cafe") as panel:
        token = (await registrar(cli))["token"]
        await login(panel, "cajero@cafe.mx")
        t = (await panel.get(f"/api/panel/tarjeta/{token}")).json()
        assert t["recompensas"] == [
            {"sellos": 3, "premio": "1 café gratis", "es_meta": True, "canjeado": False, "disponible": False}
        ]
        await _fijar_sellos(token, 3)
        assert (await panel.post(f"/api/panel/canjear/{token}")).json()["sellos"] == 0


async def test_tema_y_estado_listan_recompensas(escalera: None) -> None:
    esperado = [*INTERMEDIOS, {"sellos": 10, "premio": "1 café gratis"}]
    async with cliente_http("cafe") as http:
        assert (await http.get("/api/tema")).json()["recompensas"] == esperado
        await login(http, "cajero@cafe.mx")
        assert (await http.get("/api/panel/estado")).json()["recompensas"] == esperado


# --- API de admin (contrato v1.2) -----------------------------------------------------

TOKEN = "t" * 40


@pytest.fixture
async def adm(api: None, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> AsyncIterator[AsyncClient]:
    monkeypatch.setattr(get_settings(), "admin_token", TOKEN)
    monkeypatch.setattr(get_settings(), "dir_certificados", str(tmp_path))
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://127.0.0.1:8050/api/admin/v1",
        headers={"Authorization": f"Bearer {TOKEN}"},
    ) as c:
        yield c


BASE = {"slug": "lupita", "nombre": "Lupita", "email_dueno": "l@correo.mx", "plan": "pro"}
ESCALERA = [{"sellos": 2, "premio": "1 sticker"}, {"sellos": 10, "premio": "1 refresco"}]


async def test_admin_crea_con_recompensas(adm: AsyncClient) -> None:
    r = await adm.post("/negocios", json={**BASE, "recompensas": ESCALERA})
    assert r.status_code == 201, r.text
    n = r.json()["negocio"]
    assert n["recompensas"] == ESCALERA
    assert n["meta_sellos"] == 10 and n["premio"] == "1 refresco"


async def test_admin_formato_viejo_sigue_funcionando(adm: AsyncClient) -> None:
    n = (await adm.post("/negocios", json={**BASE, "premio": "1 café"})).json()["negocio"]
    assert n["recompensas"] == [{"sellos": 10, "premio": "1 café"}]


@pytest.mark.parametrize(
    "cambio",
    [
        {"recompensas": ESCALERA, "premio": "x"},
        {"recompensas": ESCALERA, "meta_sellos": 10},
        {"recompensas": []},
        {"recompensas": [{"sellos": 5, "premio": "a"}, {"sellos": 3, "premio": "b"}]},
        {"recompensas": [{"sellos": i, "premio": "x"} for i in range(1, 7)]},
        {"recompensas": [{"sellos": 3, "premio": "a", "extra": 1}]},
        {},  # ni recompensas ni premio
    ],
)
async def test_admin_alta_rechaza_recompensas_invalidas(adm: AsyncClient, cambio: dict) -> None:
    r = await adm.post("/negocios", json={**BASE, **cambio})
    assert r.status_code == 422, r.text
    assert codigo(r) == "datos_invalidos"


async def test_admin_editar_recompensas(adm: AsyncClient) -> None:
    await adm.post("/negocios", json={**BASE, "recompensas": ESCALERA})

    # La lista se reemplaza completa.
    nueva = [{"sellos": 3, "premio": "1 dulce"}, {"sellos": 6, "premio": "1 té"}, {"sellos": 8, "premio": "1 pastel"}]
    n = (await adm.patch("/negocios/lupita", json={"recompensas": nueva})).json()
    assert n["recompensas"] == nueva and n["meta_sellos"] == 8

    # Cambiar solo el premio de la meta conserva los intermedios.
    n = (await adm.patch("/negocios/lupita", json={"premio": "1 rebanada"})).json()
    assert n["recompensas"][-1] == {"sellos": 8, "premio": "1 rebanada"}
    assert len(n["recompensas"]) == 3

    # Bajar la meta por debajo de un intermedio no se permite; null tampoco.
    for cuerpo in ({"meta_sellos": 6}, {"recompensas": None}):
        r = await adm.patch("/negocios/lupita", json=cuerpo)
        assert r.status_code == 422 and codigo(r) == "datos_invalidos", cuerpo
    assert (await adm.get("/negocios/lupita")).json()["recompensas"][-1]["sellos"] == 8
