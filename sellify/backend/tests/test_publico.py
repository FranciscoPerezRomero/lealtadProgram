import pytest

from tests.conftest import NegocioPrueba, cliente_http, crear_negocio, registrar


def codigo(r) -> str:  # type: ignore[no-untyped-def]
    return r.json()["detail"]["codigo"]


async def test_subdominio_desconocido_da_404(cafe: NegocioPrueba) -> None:
    async with cliente_http("noexiste") as c:
        r = await c.get("/api/tema")
    assert r.status_code == 404
    assert codigo(r) == "negocio_no_encontrado"


async def test_tema(cafe: NegocioPrueba) -> None:
    async with cliente_http("cafe") as c:
        r = await c.get("/api/tema")
    assert r.status_code == 200
    assert r.json()["meta_sellos"] == 10 and r.json()["activo"] is True


async def test_flujo_registro_y_tarjeta(cafe: NegocioPrueba) -> None:
    async with cliente_http("cafe") as c:
        assert (await c.post("/api/identificar", json={"telefono": "55 1234 5678"})).json() == {"existe": False}
        datos = await registrar(c)
        assert datos["sellos"] == 0 and len(datos["token"]) >= 32
        # La cookie deja entrar directo la próxima vez.
        r = await c.get("/api/tarjeta")
        assert r.status_code == 200 and r.json()["token"] == datos["token"]
        assert (await c.post("/api/identificar", json={"telefono": "+52 55 1234 5678"})).json() == {"existe": True}
        await c.post("/api/salir")
        assert (await c.get("/api/tarjeta")).status_code == 401


async def test_registro_duplicado(cafe: NegocioPrueba) -> None:
    async with cliente_http("cafe") as c:
        await registrar(c)
        r = await c.post(
            "/api/registrar", json={"telefono": "5512345678", "nombre": "Otra", "pin": "9999", "acepta_privacidad": True}
        )
    assert r.status_code == 409 and codigo(r) == "ya_registrado"


@pytest.mark.parametrize(
    ("cuerpo", "esperado"),
    [
        ({"telefono": "123", "nombre": "Ana", "pin": "1234", "acepta_privacidad": True}, "telefono_invalido"),
        ({"telefono": "5512345678", "nombre": "Ana", "pin": "12a4", "acepta_privacidad": True}, "datos_invalidos"),
        ({"telefono": "5512345678", "nombre": "   ", "pin": "1234", "acepta_privacidad": True}, "datos_invalidos"),
        ({"telefono": "5512345678", "nombre": "Ana", "pin": "1234", "acepta_privacidad": False}, "privacidad_requerida"),
    ],
)
async def test_registro_invalido(cafe: NegocioPrueba, cuerpo: dict, esperado: str) -> None:
    async with cliente_http("cafe") as c:
        r = await c.post("/api/registrar", json=cuerpo)
    assert r.status_code == 422 and codigo(r) == esperado


async def test_entrar_con_pin(cafe: NegocioPrueba) -> None:
    async with cliente_http("cafe") as c:
        token = (await registrar(c, pin="4321"))["token"]
    async with cliente_http("cafe") as otro_celular:
        r = await otro_celular.post("/api/entrar", json={"telefono": "5512345678", "pin": "4321"})
        assert r.status_code == 200 and r.json()["token"] == token
        assert (await otro_celular.get("/api/tarjeta")).status_code == 200


async def test_pin_se_bloquea_tras_5_intentos(cafe: NegocioPrueba) -> None:
    async with cliente_http("cafe") as c:
        await registrar(c, pin="4321")
    async with cliente_http("cafe") as atacante:
        for restantes in (4, 3, 2, 1):
            r = await atacante.post("/api/entrar", json={"telefono": "5512345678", "pin": "0000"})
            assert r.status_code == 401 and r.json()["detail"]["intentos_restantes"] == restantes
        r = await atacante.post("/api/entrar", json={"telefono": "5512345678", "pin": "0000"})
        assert r.status_code == 423 and codigo(r) == "pin_bloqueado"
        # Ni con el PIN correcto mientras dura el bloqueo.
        r = await atacante.post("/api/entrar", json={"telefono": "5512345678", "pin": "4321"})
        assert r.status_code == 423


async def test_entrar_telefono_no_registrado(cafe: NegocioPrueba) -> None:
    async with cliente_http("cafe") as c:
        r = await c.post("/api/entrar", json={"telefono": "5599999999", "pin": "1234"})
    assert r.status_code == 404 and codigo(r) == "no_registrado"


async def test_sesion_de_un_negocio_no_sirve_en_otro(cafe: NegocioPrueba) -> None:
    await crear_negocio("barberia")
    async with cliente_http("cafe") as c:
        token = (await registrar(c))["token"]
    async with cliente_http("barberia") as b:
        b.cookies.set("sellify_tarjeta", token)
        assert (await b.get("/api/tarjeta")).status_code == 401


async def test_negocio_inactivo_no_acepta_registros_pero_muestra_tarjeta(api: None) -> None:
    await crear_negocio("cafe")
    async with cliente_http("cafe") as c:
        await registrar(c)
        from sqlalchemy import update

        from app.core.database import SessionLocal
        from app.models import Negocio

        async with SessionLocal() as s:
            await s.execute(update(Negocio).values(activo=False))
            await s.commit()
        assert (await c.get("/api/tema")).json()["activo"] is False
        assert (await c.get("/api/tarjeta")).status_code == 200  # los sellos no se pierden
        r = await c.post("/api/identificar", json={"telefono": "5500000000"})
        assert r.status_code == 403 and codigo(r) == "negocio_inactivo"


async def test_manifest_y_privacidad(cafe: NegocioPrueba) -> None:
    async with cliente_http("cafe") as c:
        m = await c.get("/api/manifest")
        p = await c.get("/api/privacidad")
    assert m.headers["content-type"].startswith("application/manifest+json")
    assert m.json()["name"] == "Negocio cafe"
    assert "Negocio cafe" in p.json()["texto"] and "ARCO" in p.json()["texto"]
