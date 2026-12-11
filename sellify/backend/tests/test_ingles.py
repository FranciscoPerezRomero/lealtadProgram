"""Tarjeta en español e inglés (Pro, contrato v1.7)."""

from httpx import AsyncClient

from tests.conftest import cliente_http
from tests.test_logos import adm  # noqa: F401  (fixture)

RECOMPENSAS = [
    {"sellos": 3, "premio": "1 galleta", "premio_en": "1 cookie"},
    {"sellos": 10, "premio": "1 café", "premio_en": "1 coffee"},
]


async def _publico() -> dict:  # type: ignore[type-arg]
    async with cliente_http("cafe") as c:
        return (await c.get("/api/tema")).json()


async def test_basico_no_puede_activar_ingles(adm: AsyncClient) -> None:  # noqa: F811
    r = await adm.patch("/negocios/cafe", json={"ingles": True})
    assert r.status_code == 422
    assert r.json()["detail"] == {"codigo": "requiere_plan", "funcion": "ingles", "plan_minimo": "pro"}
    assert (await adm.get("/negocios/cafe")).json()["funciones"]["ingles"] is False


async def test_traducciones_se_guardan_en_cualquier_plan(adm: AsyncClient) -> None:  # noqa: F811
    # Solo la meta (Básico no tiene intermedios); la traducción no es una función del plan.
    r = await adm.patch("/negocios/cafe", json={"recompensas": [RECOMPENSAS[1]], "tema": {"texto_bienvenida_en": "Hi"}})
    assert r.status_code == 200, r.text
    n = r.json()
    assert n["recompensas"] == [RECOMPENSAS[1]] and n["tema"]["texto_bienvenida_en"] == "Hi"
    # …pero la tarjeta no las recibe mientras no tenga el inglés.
    p = await _publico()
    assert p["ingles"] is False and "premio_en" not in p["recompensas"][0]
    assert "texto_bienvenida_en" not in p["tema"]


async def test_pro_con_ingles_en_un_paso(adm: AsyncClient) -> None:  # noqa: F811
    r = await adm.patch(
        "/negocios/cafe",
        json={"plan": "pro", "ingles": True, "recompensas": RECOMPENSAS,
              "tema": {"texto_bienvenida": "Hola", "texto_bienvenida_en": "Hello"}},
    )
    assert r.status_code == 200, r.text
    n = r.json()
    assert n["ingles"] is True and n["funciones"]["ingles"] is True
    assert n["recompensas"] == RECOMPENSAS and n["premio"] == "1 café"

    p = await _publico()
    assert p["ingles"] is True
    assert [x.get("premio_en") for x in p["recompensas"]] == ["1 cookie", "1 coffee"]
    assert p["tema"]["texto_bienvenida_en"] == "Hello"
    assert "colores_logo" not in p["tema"]

    # Bajar a Básico no borra nada, pero la tarjeta deja de ofrecer inglés.
    r = await adm.patch("/negocios/cafe", json={"plan": "basico"})
    assert r.status_code == 200 and r.json()["ingles"] is True
    p = await _publico()
    assert p["ingles"] is False and all("premio_en" not in x for x in p["recompensas"])

    # Volver a mandar el formulario completo (ingles ya estaba en true) no da error.
    assert (await adm.patch("/negocios/cafe", json={"ingles": True})).status_code == 200


async def test_agregar_traduccion_a_intermedios_guardados_no_pide_pro(adm: AsyncClient) -> None:  # noqa: F811
    sin_en = [{k: v for k, v in x.items() if k != "premio_en"} for x in RECOMPENSAS]
    assert (await adm.patch("/negocios/cafe", json={"plan": "pro", "recompensas": sin_en})).status_code == 200
    assert (await adm.patch("/negocios/cafe", json={"plan": "basico"})).status_code == 200
    # Un negocio que bajó a Básico conserva sus intermedios; traducirlos no es "fijarlos".
    r = await adm.patch("/negocios/cafe", json={"recompensas": RECOMPENSAS})
    assert r.status_code == 200, r.text


async def test_validaciones(adm: AsyncClient) -> None:  # noqa: F811
    largo = [{"sellos": 10, "premio": "1 café", "premio_en": "x" * 81}]
    assert (await adm.patch("/negocios/cafe", json={"recompensas": largo})).status_code == 422
    vacio = [{"sellos": 10, "premio": "1 café", "premio_en": "  "}]
    r = await adm.patch("/negocios/cafe", json={"recompensas": vacio})
    assert r.status_code == 200 and r.json()["recompensas"] == [{"sellos": 10, "premio": "1 café"}]
    assert (await adm.patch("/negocios/cafe", json={"ingles": None})).status_code == 422
    assert (await adm.patch("/negocios/cafe", json={"tema": {"texto_bienvenida_en": "x" * 201}})).status_code == 422
