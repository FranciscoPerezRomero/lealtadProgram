"""PIN olvidado: el cajero o el dueño lo reinician en caja, y el cliente debe crear uno propio al entrar."""

from httpx import AsyncClient

from tests.conftest import NegocioPrueba, cliente_http, login, registrar
from tests.test_panel import codigo

TEL = "5512345678"


async def _reiniciar(email: str, token: str) -> str:
    async with cliente_http("cafe") as p:
        await login(p, email)
        cliente_id = (await p.get(f"/api/panel/tarjeta/{token}")).json()["cliente_id"]
        r = await p.post(f"/api/panel/clientes/{cliente_id}/reset-pin")
        assert r.status_code == 200, r.text
        return r.json()["pin_temporal"]


async def _entrar(c: AsyncClient, pin: str) -> dict:
    r = await c.post("/api/entrar", json={"telefono": TEL, "pin": pin})
    assert r.status_code == 200, r.text
    return r.json()


async def test_cajero_reinicia_y_el_cliente_crea_su_pin(cafe: NegocioPrueba) -> None:
    async with cliente_http("cafe") as c:
        t = await registrar(c, TEL, "1234")
        assert t["debe_cambiar_pin"] is False

    temporal = await _reiniciar("cajero@cafe.mx", t["token"])  # el cajero ya puede

    async with cliente_http("cafe") as c:
        assert (await _entrar(c, temporal))["debe_cambiar_pin"] is True
        assert (await c.get("/api/tarjeta")).json()["debe_cambiar_pin"] is True  # sigue pendiente al recargar

        r = await c.post("/api/cambiar-pin", json={"pin_actual": temporal, "pin_nuevo": "8642"})
        assert r.status_code == 200, r.text
        assert r.json()["debe_cambiar_pin"] is False

    async with cliente_http("cafe") as c:
        assert (await c.post("/api/entrar", json={"telefono": TEL, "pin": temporal})).status_code == 401
        assert (await _entrar(c, "8642"))["debe_cambiar_pin"] is False


async def test_el_dueno_tambien_reinicia(cafe: NegocioPrueba) -> None:
    async with cliente_http("cafe") as c:
        t = await registrar(c, TEL, "1234")
    temporal = await _reiniciar("dueno@cafe.mx", t["token"])
    async with cliente_http("cafe") as c:
        assert (await _entrar(c, temporal))["debe_cambiar_pin"] is True


async def test_cambiar_pin_reglas(cafe: NegocioPrueba) -> None:
    async with cliente_http("cafe") as c:
        await registrar(c, TEL, "1234")
        # Igual al actual.
        r = await c.post("/api/cambiar-pin", json={"pin_actual": "1234", "pin_nuevo": "1234"})
        assert r.status_code == 422 and codigo(r) == "pin_igual"
        # Formato.
        assert (await c.post("/api/cambiar-pin", json={"pin_actual": "1234", "pin_nuevo": "12a4"})).status_code == 422
        # PIN actual incorrecto: cuenta para el bloqueo, igual que al entrar.
        for _ in range(4):
            r = await c.post("/api/cambiar-pin", json={"pin_actual": "0000", "pin_nuevo": "5555"})
            assert r.status_code == 401 and codigo(r) == "pin_incorrecto"
        r = await c.post("/api/cambiar-pin", json={"pin_actual": "0000", "pin_nuevo": "5555"})
        assert r.status_code == 423 and codigo(r) == "pin_bloqueado"
        # Bloqueado, ni con el PIN correcto.
        r = await c.post("/api/cambiar-pin", json={"pin_actual": "1234", "pin_nuevo": "5555"})
        assert r.status_code == 423


async def test_cambiar_pin_sin_sesion(cafe: NegocioPrueba) -> None:
    async with cliente_http("cafe") as c:
        r = await c.post("/api/cambiar-pin", json={"pin_actual": "1234", "pin_nuevo": "5555"})
        assert r.status_code == 401 and codigo(r) == "sin_sesion"
