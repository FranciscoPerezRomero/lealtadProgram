import asyncio

from sqlalchemy import select, update

from app.core.database import SessionLocal
from app.models import Movimiento, Negocio, Tarjeta
from app.services.notificaciones import notificador
from tests.conftest import PASSWORD, NegocioPrueba, cliente_http, crear_negocio, login, registrar


def codigo(r) -> str:  # type: ignore[no-untyped-def]
    return r.json()["detail"]["codigo"]


async def _cliente_registrado(slug: str = "cafe") -> str:
    async with cliente_http(slug) as c:
        return (await registrar(c))["token"]


async def _fijar_sellos(token: str, sellos: int) -> None:
    async with SessionLocal() as s:
        await s.execute(update(Tarjeta).where(Tarjeta.token == token).values(sellos=sellos))
        await s.commit()


async def test_panel_requiere_login(cafe: NegocioPrueba) -> None:
    async with cliente_http("cafe") as p:
        r = await p.post("/api/panel/sello/loquesea")
    assert r.status_code == 401


async def test_login_incorrecto(cafe: NegocioPrueba) -> None:
    async with cliente_http("cafe") as p:
        r = await p.post("/api/auth/login", json={"email": "cajero@cafe.mx", "password": "mala"})
        r2 = await p.post("/api/auth/login", json={"email": "nadie@cafe.mx", "password": PASSWORD})
    assert r.status_code == 401 and r2.status_code == 401


async def test_login_obliga_a_cambiar_password(cafe: NegocioPrueba) -> None:
    async with cliente_http("cafe") as p:
        r = await p.post("/api/auth/login", json={"email": "CAJERO@cafe.mx ", "password": PASSWORD})
        assert r.json()["debe_cambiar_password"] is True
        r = await p.post("/api/auth/cambiar-password", json={"actual": PASSWORD, "nueva": "otra-clave-segura"})
        assert r.status_code == 200 and r.json()["debe_cambiar_password"] is False
        await p.post("/api/auth/logout")
        assert (await p.get("/api/auth/yo")).status_code == 401
        r = await p.post("/api/auth/login", json={"email": "cajero@cafe.mx", "password": "otra-clave-segura"})
        assert r.status_code == 200


async def test_sesion_de_panel_no_sirve_en_otro_negocio(cafe: NegocioPrueba) -> None:
    await crear_negocio("barberia")
    async with cliente_http("cafe") as p:
        await login(p, "cajero@cafe.mx")
        jwt_cafe = p.cookies.get("sellify_panel")
    async with cliente_http("barberia") as b:
        b.cookies.set("sellify_panel", jwt_cafe)
        assert (await b.get("/api/panel/estado")).status_code == 401


async def test_sello_y_limite_de_tiempo(cafe: NegocioPrueba) -> None:
    token = await _cliente_registrado()
    async with cliente_http("cafe") as p:
        await login(p, "cajero@cafe.mx")
        r = await p.post(f"/api/panel/sello/{token}")
        assert r.status_code == 200 and r.json()["sellos"] == 1
        assert r.json()["telefono"] == "••• ••• 5678"
        r = await p.post(f"/api/panel/sello/{token}")
        assert r.status_code == 409 and codigo(r) == "muy_pronto"
        assert r.json()["detail"]["proximo_sello_at"] is not None


async def test_taps_simultaneos_dan_un_solo_sello(cafe: NegocioPrueba) -> None:
    token = await _cliente_registrado()
    async with cliente_http("cafe") as p:
        await login(p, "cajero@cafe.mx")
        respuestas = await asyncio.gather(*(p.post(f"/api/panel/sello/{token}") for _ in range(5)))
    assert sorted(r.status_code for r in respuestas) == [200, 409, 409, 409, 409]
    async with SessionLocal() as s:
        assert await s.scalar(select(Tarjeta.sellos).where(Tarjeta.token == token)) == 1


async def test_sin_limite_de_tiempo_se_pueden_dar_varios(api: None) -> None:
    await crear_negocio("demo", horas_entre_sellos=0)
    token = await _cliente_registrado("demo")
    async with cliente_http("demo") as p:
        await login(p, "cajero@demo.mx")
        for esperado in (1, 2, 3):
            assert (await p.post(f"/api/panel/sello/{token}")).json()["sellos"] == esperado


async def test_canje_conserva_sobrantes(cafe: NegocioPrueba) -> None:
    token = await _cliente_registrado()
    async with cliente_http("cafe") as p:
        await login(p, "cajero@cafe.mx")
        r = await p.post(f"/api/panel/canjear/{token}")
        assert r.status_code == 409 and codigo(r) == "sellos_insuficientes"
        await _fijar_sellos(token, 12)
        r = await p.post(f"/api/panel/canjear/{token}")
        assert r.status_code == 200
        assert (r.json()["sellos"], r.json()["canjes_total"], r.json()["premio_disponible"]) == (2, 1, False)
    async with SessionLocal() as s:
        tipos = (await s.scalars(select(Movimiento.tipo).order_by(Movimiento.id))).all()
    assert tipos == ["canje"]


async def test_tarjeta_de_otro_negocio_no_se_puede_sellar(cafe: NegocioPrueba) -> None:
    await crear_negocio("barberia")
    token_barberia = await _cliente_registrado("barberia")
    async with cliente_http("cafe") as p:
        await login(p, "cajero@cafe.mx")
        r = await p.post(f"/api/panel/sello/{token_barberia}")
    assert r.status_code == 404


async def test_negocio_inactivo_no_da_sellos(cafe: NegocioPrueba) -> None:
    token = await _cliente_registrado()
    async with SessionLocal() as s:
        await s.execute(update(Negocio).values(activo=False))
        await s.commit()
    async with cliente_http("cafe") as p:
        await login(p, "cajero@cafe.mx")
        r = await p.post(f"/api/panel/sello/{token}")
    assert r.status_code == 403 and codigo(r) == "negocio_inactivo"


async def test_buscar_por_telefono_y_qr_con_url(cafe: NegocioPrueba) -> None:
    token = await _cliente_registrado()
    async with cliente_http("cafe") as p:
        await login(p, "cajero@cafe.mx")
        r = await p.get("/api/panel/buscar", params={"telefono": "55-1234-5678"})
        assert r.status_code == 200 and r.json()["token"] == token
        assert (await p.get("/api/panel/buscar", params={"telefono": "5599999999"})).status_code == 404
        assert (await p.get(f"/api/panel/tarjeta/{token}")).status_code == 200


async def test_permisos_de_dueno(cafe: NegocioPrueba) -> None:
    token = await _cliente_registrado()
    async with cliente_http("cafe") as cajero:
        await login(cajero, "cajero@cafe.mx")
        await cajero.post(f"/api/panel/sello/{token}")
        assert (await cajero.get("/api/panel/metricas")).status_code == 403
        estado = (await cajero.get("/api/panel/estado")).json()
        assert estado["pagado_hasta"] is None and estado["aviso_pago"] is False
    async with cliente_http("cafe") as dueno:
        await login(dueno, "dueno@cafe.mx")
        # Las métricas son del paquete Pro.
        r = await dueno.get("/api/panel/metricas")
        assert r.status_code == 403 and codigo(r) == "requiere_plan"
        async with SessionLocal() as s:
            await s.execute(update(Negocio).where(Negocio.slug == "cafe").values(plan="pro"))
            await s.commit()
        m = (await dueno.get("/api/panel/metricas")).json()
        assert m == {
            "hoy": {"clientes_nuevos": 1, "sellos": 1, "canjes": 0},
            "clientes_total": 1,
            "premios_total": 0,
        }


async def test_reset_pin(cafe: NegocioPrueba) -> None:
    token = await _cliente_registrado()
    async with cliente_http("cafe") as dueno:
        await login(dueno, "dueno@cafe.mx")
        cliente_id = (await dueno.get(f"/api/panel/tarjeta/{token}")).json()["cliente_id"]
        pin = (await dueno.post(f"/api/panel/clientes/{cliente_id}/reset-pin")).json()["pin_temporal"]
    async with cliente_http("cafe") as celular_nuevo:
        r = await celular_nuevo.post("/api/entrar", json={"telefono": "5512345678", "pin": pin})
    assert r.status_code == 200


async def test_sello_despierta_la_tarjeta_abierta(cafe: NegocioPrueba) -> None:
    """NOTIFY → LISTEN: la tarjeta suscrita recibe el aviso tras el COMMIT."""
    token = await _cliente_registrado()
    await asyncio.wait_for(notificador.conectado.wait(), timeout=5)
    async with SessionLocal() as s:
        tarjeta_id = await s.scalar(select(Tarjeta.id).where(Tarjeta.token == token))
    cola = notificador.suscribir(tarjeta_id)
    otra = notificador.suscribir(tarjeta_id + 999)
    try:
        async with cliente_http("cafe") as p:
            await login(p, "cajero@cafe.mx")
            await p.post(f"/api/panel/sello/{token}")
        await asyncio.wait_for(cola.get(), timeout=3)
        assert otra.empty()  # solo se despierta la tarjeta afectada
    finally:
        notificador.desuscribir(tarjeta_id, cola)
        notificador.desuscribir(tarjeta_id + 999, otra)
