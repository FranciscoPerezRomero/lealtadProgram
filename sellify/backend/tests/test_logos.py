"""Logo del negocio: subida por la API de admin, validación, íconos de la app y borrado."""

import io
from collections.abc import AsyncIterator
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient
from PIL import Image

from app.core.config import get_settings
from app.main import app
from tests.conftest import cliente_http, crear_negocio
from tests.test_panel import codigo

TOKEN = "t" * 40


def imagen(formato: str = "PNG", tam: tuple[int, int] = (300, 200), modo: str = "RGBA") -> bytes:
    salida = io.BytesIO()
    Image.new(modo, tam, (200, 30, 30, 255) if modo == "RGBA" else 1).save(salida, formato)
    return salida.getvalue()


@pytest.fixture
async def adm(api: None, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> AsyncIterator[AsyncClient]:
    monkeypatch.setattr(get_settings(), "admin_token", TOKEN)
    monkeypatch.setattr(get_settings(), "dir_certificados", str(tmp_path / "certs"))
    monkeypatch.setattr(get_settings(), "dir_logos", str(tmp_path / "logos"))
    await crear_negocio("cafe", tema={"color_primario": "#6B3A2A"})
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://127.0.0.1:8050/api/admin/v1",
        headers={"Authorization": f"Bearer {TOKEN}"},
    ) as c:
        yield c


def _subir(adm: AsyncClient, datos: bytes, tipo: str = "image/png"):  # type: ignore[no-untyped-def]
    return adm.put("/negocios/cafe/logo", content=datos, headers={"Content-Type": tipo})


async def test_subir_logo_completo(adm: AsyncClient, tmp_path: Path) -> None:
    r = await _subir(adm, imagen(tam=(1600, 800)))
    assert r.status_code == 200, r.text
    n = r.json()
    url = n["tema"]["logo_url"]
    assert url.startswith("/logos/cafe/") and url.endswith(".webp")
    assert n["logo"] == f"https://cafe.sellos.test{url}"
    assert n["tema"]["color_primario"] == "#6B3A2A"  # el resto del tema no se toca

    # Archivos en disco: logo WebP de máx. 512 px y los dos íconos cuadrados.
    carpeta = tmp_path / "logos" / "cafe"
    logo = Image.open(carpeta / Path(url).name)
    assert logo.format == "WEBP" and max(logo.size) == 512
    for lado in (192, 512):
        icono = Image.open(carpeta / Path(n["tema"]["iconos_app"][str(lado)]).name)
        assert icono.size == (lado, lado)

    # La página pública y el manifest lo usan.
    async with cliente_http("cafe") as http:
        assert (await http.get("/api/tema")).json()["tema"]["logo_url"] == url
        iconos = (await http.get("/api/manifest")).json()["icons"]
        assert [i["src"] for i in iconos] == [n["tema"]["iconos_app"]["192"], n["tema"]["iconos_app"]["512"]]


async def test_reemplazar_borra_el_anterior_y_patch_conserva_el_logo(adm: AsyncClient, tmp_path: Path) -> None:
    primero = (await _subir(adm, imagen())).json()["tema"]["logo_url"]
    segundo = (await _subir(adm, imagen("JPEG", modo="RGB"), "image/jpeg")).json()["tema"]["logo_url"]
    assert primero != segundo
    archivos = sorted(p.name for p in (tmp_path / "logos" / "cafe").iterdir())
    assert len(archivos) == 3 and all(a.startswith(Path(segundo).stem) for a in archivos)

    # Editar colores no borra el logo (tema se fusiona).
    n = (await adm.patch("/negocios/cafe", json={"tema": {"color_primario": "#000000"}})).json()
    assert n["tema"]["logo_url"] == segundo


async def test_no_se_puede_fijar_logo_url_por_patch(adm: AsyncClient) -> None:
    r = await adm.patch("/negocios/cafe", json={"tema": {"logo_url": "https://otro.sitio/x.png"}})
    assert r.status_code == 422


@pytest.mark.parametrize(
    ("datos", "tipo", "status", "cod"),
    [
        (imagen(), "image/svg+xml", 415, "logo_formato_no_soportado"),
        (imagen(), "application/octet-stream", 415, "logo_formato_no_soportado"),
        (b"<svg xmlns='http://www.w3.org/2000/svg'/>", "image/png", 422, "logo_invalido"),
        (b"no soy una imagen", "image/png", 422, "logo_invalido"),
        (imagen("GIF", modo="P"), "image/png", 422, "logo_formato_no_soportado"),
        (imagen(tam=(40, 40)), "image/png", 422, "logo_muy_chico"),
        (imagen(tam=(6000, 6000), modo="1"), "image/png", 413, "logo_muy_grande"),  # pesa poco, muchos píxeles
        (b"\0" * (2 * 1024 * 1024 + 1), "image/png", 413, "logo_muy_grande"),
    ],
)
async def test_rechaza_logos_invalidos(adm: AsyncClient, datos: bytes, tipo: str, status: int, cod: str) -> None:
    r = await _subir(adm, datos, tipo)
    assert r.status_code == status, r.text
    assert codigo(r) == cod
    assert (await adm.get("/negocios/cafe")).json()["logo"] is None


async def test_borrar_logo(adm: AsyncClient, tmp_path: Path) -> None:
    await _subir(adm, imagen())
    n = (await adm.delete("/negocios/cafe/logo")).json()
    assert n["logo"] is None and "logo_url" not in n["tema"] and "iconos_app" not in n["tema"]
    assert not (tmp_path / "logos" / "cafe").exists()
    async with cliente_http("cafe") as http:
        assert (await http.get("/api/manifest")).json()["icons"][0]["src"] == "/icon-192.png"


async def test_logo_requiere_token_y_negocio(adm: AsyncClient) -> None:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://127.0.0.1:8050") as c:
        r = await c.put("/api/admin/v1/negocios/cafe/logo", content=imagen(), headers={"Content-Type": "image/png"})
    assert r.status_code == 401
    r = await adm.put("/negocios/no-existe/logo", content=imagen(), headers={"Content-Type": "image/png"})
    assert r.status_code == 404
