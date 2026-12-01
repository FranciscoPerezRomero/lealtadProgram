from tests.conftest import cliente_http


async def test_salud_responde_ok(api: None) -> None:
    async with cliente_http("cualquiera") as c:
        r = await c.get("/api/salud")
    assert r.status_code == 200
    assert r.json()["estado"] == "ok"
