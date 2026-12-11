"""Estilo de la tarjeta (contrato v1.6) y colores sacados del logo."""

import io
from collections.abc import AsyncIterator
from pathlib import Path

import pytest
from httpx import AsyncClient
from PIL import Image

from app.services import logos
from tests.conftest import cliente_http, crear_negocio
from tests.test_logos import _subir, adm  # noqa: F401  (fixture)


async def test_estilo_en_cualquier_plan_y_en_la_tarjeta(adm: AsyncClient) -> None:  # noqa: F811
    r = await adm.patch("/negocios/cafe", json={"plan": "basico", "tema": {"estilo": "neon"}})
    assert r.status_code == 200, r.text
    t = r.json()["tema"]
    assert t["estilo"] == "neon" and t["color_primario"] == "#6B3A2A"  # fusiona, no borra

    async with cliente_http("cafe") as c:
        assert (await c.get("/api/tema")).json()["tema"]["estilo"] == "neon"

    for estilo in ("clasico", "limpio", "retro", "papel_picado", "perforado"):
        assert (await adm.patch("/negocios/cafe", json={"tema": {"estilo": estilo}})).status_code == 200


async def test_estilo_desconocido_o_nulo_da_422(adm: AsyncClient) -> None:  # noqa: F811
    for valor in ("pizarron", "", 3):
        r = await adm.patch("/negocios/cafe", json={"tema": {"estilo": valor}})
        assert r.status_code == 422, valor


async def test_estilo_al_dar_de_alta(adm: AsyncClient) -> None:  # noqa: F811
    r = await adm.post(
        "/negocios",
        json={"slug": "paletas", "nombre": "Paletas", "email_dueno": "p@p.mx", "premio": "1 paleta",
              "tema": {"estilo": "papel_picado"}},
    )
    assert r.status_code == 201, r.text
    assert r.json()["negocio"]["tema"]["estilo"] == "papel_picado"


def _logo_dos_colores() -> bytes:
    """Fondo blanco, 60 % morado y 25 % amarillo."""
    img = Image.new("RGBA", (200, 200), (255, 255, 255, 255))
    img.paste((109, 63, 192, 255), (0, 0, 200, 120))
    img.paste((242, 201, 76, 255), (0, 120, 200, 170))
    salida = io.BytesIO()
    img.save(salida, "PNG")
    return salida.getvalue()


def _cerca(hex_: str, rgb: tuple[int, int, int], tolerancia: int = 12) -> bool:
    c = tuple(int(hex_[i : i + 2], 16) for i in (1, 3, 5))
    return all(abs(a - b) <= tolerancia for a, b in zip(c, rgb, strict=True))


def test_colores_ignora_blanco_y_transparente() -> None:
    img = Image.open(io.BytesIO(_logo_dos_colores()))
    c = logos.colores(img)
    assert len(c) == 2
    assert _cerca(c[0], (109, 63, 192)) and _cerca(c[1], (242, 201, 76))  # el más usado primero

    assert logos.colores(Image.new("RGBA", (100, 100), (0, 0, 0, 0))) == []  # todo transparente
    assert logos.colores(Image.new("RGB", (100, 100), (255, 255, 255))) == []  # todo blanco


async def test_subir_logo_trae_colores_y_borrarlo_los_quita(adm: AsyncClient, tmp_path: Path) -> None:  # noqa: F811
    r = await _subir(adm, _logo_dos_colores())
    assert r.status_code == 200, r.text
    tema = r.json()["tema"]
    assert len(tema["colores_logo"]) == 2 and _cerca(tema["colores_logo"][0], (109, 63, 192))
    # Del archivo guardado salen los mismos (es lo que usa el CLI colores-logo).
    # (el archivo es WebP con pérdida: pueden variar un poco)
    de_archivo = logos.colores_del_archivo("cafe", tema["logo_url"])
    assert len(de_archivo) == 2 and _cerca(de_archivo[0], (109, 63, 192))

    # Es de solo lectura, como logo_url.
    assert (await adm.patch("/negocios/cafe", json={"tema": {"colores_logo": ["#000000"]}})).status_code == 422

    r = await adm.delete("/negocios/cafe/logo")
    assert "colores_logo" not in r.json()["tema"]
