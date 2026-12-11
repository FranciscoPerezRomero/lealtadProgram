"""Paquete Pro (contrato v1.4): restricción por plan, doble sello por día y sello personalizado."""

import io
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient
from PIL import Image
from sqlalchemy import select

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.main import app
from app.models import Movimiento
from app.services import planes
from tests.conftest import cliente_http, crear_negocio, login, registrar
from tests.test_panel import _fijar_sellos, codigo

TOKEN = "t" * 40
INTERMEDIOS = [{"sellos": 3, "premio": "1 galleta"}]
TODO_APAGADO = {f: False for f in planes.FUNCIONES}
TODO_PRENDIDO = {f: True for f in planes.FUNCIONES}


def png(tam: tuple[int, int] = (300, 300), formato: str = "PNG") -> bytes:
    salida = io.BytesIO()
    Image.new("RGBA" if formato != "JPEG" else "RGB", tam, (200, 30, 30)).save(salida, formato)
    return salida.getvalue()


@pytest.fixture
async def adm(api: None, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> AsyncIterator[AsyncClient]:
    monkeypatch.setattr(get_settings(), "admin_token", TOKEN)
    monkeypatch.setattr(get_settings(), "dir_certificados", str(tmp_path / "certs"))
    monkeypatch.setattr(get_settings(), "dir_logos", str(tmp_path / "logos"))
    await crear_negocio("basico")
    await crear_negocio("pro", plan="pro")
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://127.0.0.1:8050/api/admin/v1",
        headers={"Authorization": f"Bearer {TOKEN}"},
    ) as c:
        yield c


def _hoy_es(monkeypatch: pytest.MonkeyPatch, dia: int) -> None:
    monkeypatch.setattr(planes, "dia_de_hoy", lambda: dia)


async def _tema(slug: str) -> dict:
    async with cliente_http(slug) as c:
        return (await c.get("/api/tema")).json()


# --- Tabla de funciones --------------------------------------------------------


async def test_funciones_por_plan(adm: AsyncClient) -> None:
    await crear_negocio("demo", es_demo=True)
    assert (await adm.get("/negocios/basico")).json()["funciones"] == TODO_APAGADO
    assert (await adm.get("/negocios/pro")).json()["funciones"] == TODO_PRENDIDO
    assert (await adm.get("/negocios/demo")).json()["funciones"] == TODO_PRENDIDO  # el demo tiene todo


async def test_premium_ya_no_existe(adm: AsyncClient) -> None:
    r = await adm.patch("/negocios/pro", json={"plan": "premium"})
    assert r.status_code == 422


@pytest.mark.parametrize(
    ("cambio", "funcion"),
    [
        ({"recompensas": [*INTERMEDIOS, {"sellos": 10, "premio": "1 café"}]}, "premios_intermedios"),
        ({"doble_sello_dias": [2]}, "doble_sello"),
    ],
)
async def test_basico_no_puede_fijar_funciones_pro(adm: AsyncClient, cambio: dict, funcion: str) -> None:
    r = await adm.patch("/negocios/basico", json=cambio)
    assert r.status_code == 422
    assert r.json()["detail"] == {"codigo": "requiere_plan", "funcion": funcion, "plan_minimo": "pro"}
    # Pro sí puede.
    assert (await adm.patch("/negocios/pro", json=cambio)).status_code == 200
    # Al crear también se revisa.
    nuevo = {"slug": "nuevo", "nombre": "Nuevo", "premio": "1 café", "email_dueno": "n@correo.mx"}
    if "recompensas" in cambio:
        nuevo.pop("premio")
    assert (await adm.post("/negocios", json={**nuevo, **cambio})).status_code == 422
    assert (await adm.post("/negocios", json={**nuevo, **cambio, "plan": "pro"})).status_code == 201


async def test_basico_si_puede_fijar_emoji_del_sello(adm: AsyncClient) -> None:
    """El emoji es de todos los planes; solo la imagen del sello (PUT /sello) es de Pro."""
    r = await adm.patch("/negocios/basico", json={"tema": {"icono_sello": "☕"}})
    assert r.status_code == 200, r.text
    assert r.json()["tema"]["icono_sello"] == "☕"
    assert (await _tema("basico"))["tema"]["icono_sello"] == "☕"  # la tarjeta lo muestra
    nuevo = {"slug": "nuevo", "nombre": "Nuevo", "premio": "1 café", "email_dueno": "n@correo.mx"}
    assert (await adm.post("/negocios", json={**nuevo, "tema": {"icono_sello": "🍩"}})).status_code == 201


async def test_subir_a_pro_y_fijar_en_un_solo_patch(adm: AsyncClient) -> None:
    r = await adm.patch("/negocios/basico", json={"plan": "pro", "doble_sello_dias": [5, 2, 2]})
    assert r.status_code == 200, r.text
    assert r.json()["doble_sello_dias"] == [2, 5]  # ordenados y sin repetir


async def test_bajar_de_plan_oculta_sin_borrar(adm: AsyncClient) -> None:
    pro = {
        "tema": {"icono_sello": "☕", "color_primario": "#6B3A2A"},
        "recompensas": [*INTERMEDIOS, {"sellos": 10, "premio": "1 café"}],
        "doble_sello_dias": [2],
    }
    assert (await adm.patch("/negocios/pro", json=pro)).status_code == 200
    t = await _tema("pro")
    assert t["tema"]["icono_sello"] == "☕" and len(t["recompensas"]) == 2 and t["doble_sello"]["dias"] == [2]

    n = (await adm.patch("/negocios/pro", json={"plan": "basico"})).json()
    # La API de admin sigue mostrando lo guardado, con las funciones apagadas.
    assert n["funciones"] == TODO_APAGADO
    assert n["tema"]["icono_sello"] == "☕" and len(n["recompensas"]) == 2 and n["doble_sello_dias"] == [2]
    # La tarjeta ya no aplica lo de Pro; el emoji del sello sí sigue (es de Básico).
    t = await _tema("pro")
    assert t["tema"]["icono_sello"] == "☕" and t["tema"]["color_primario"] == "#6B3A2A"
    assert t["recompensas"] == [{"sellos": 10, "premio": "1 café"}]
    assert t["doble_sello"] is None
    # Hatchway puede volver a mandar lo mismo sin error (guardar el formulario completo).
    assert (await adm.patch("/negocios/pro", json=pro)).status_code == 200

    # Al volver a Pro, todo reaparece.
    await adm.patch("/negocios/pro", json={"plan": "pro"})
    t = await _tema("pro")
    assert t["tema"]["icono_sello"] == "☕" and len(t["recompensas"]) == 2 and t["doble_sello"]["dias"] == [2]


async def test_intermedio_no_se_canjea_en_basico(adm: AsyncClient) -> None:
    await crear_negocio("antes", plan="pro", meta_sellos=10, premios_intermedios=INTERMEDIOS)
    await adm.patch("/negocios/antes", json={"plan": "basico"})
    async with cliente_http("antes") as c:
        token = (await registrar(c))["token"]
        await _fijar_sellos(token, 5)
        tarjeta = (await c.get("/api/tarjeta")).json()
        assert [r["sellos"] for r in tarjeta["recompensas"]] == [10]
    async with cliente_http("antes") as p:
        await login(p, "cajero@antes.mx")
        r = await p.post(f"/api/panel/canjear/{token}", json={"sellos": 3})
        assert r.status_code == 422 and codigo(r) == "recompensa_invalida"


# --- Doble sello -----------------------------------------------------------------


async def test_doble_sello_en_dia_marcado(adm: AsyncClient, monkeypatch: pytest.MonkeyPatch) -> None:
    await crear_negocio("cafe", plan="pro", horas_entre_sellos=0, meta_sellos=10, premios_intermedios=INTERMEDIOS)
    await adm.patch("/negocios/cafe", json={"doble_sello_dias": [2]})
    async with cliente_http("cafe") as c:
        token = (await registrar(c))["token"]
    await _fijar_sellos(token, 1)
    async with cliente_http("cafe") as p:
        await login(p, "dueno@cafe.mx")

        _hoy_es(monkeypatch, 2)  # martes
        estado = (await p.get("/api/panel/estado")).json()
        assert estado["doble_sello"] == {"dias": [2], "hoy": True}
        assert estado["funciones"]["doble_sello"] is True
        r = (await p.post(f"/api/panel/sello/{token}")).json()
        assert r["sellos"] == 3 and r["sellos_sumados"] == 2
        # El segundo sello alcanzó el premio intermedio de 3.
        assert next(x for x in r["recompensas"] if x["sellos"] == 3)["disponible"] is True

        _hoy_es(monkeypatch, 3)  # miércoles
        r = (await p.post(f"/api/panel/sello/{token}")).json()
        assert r["sellos"] == 4 and r["sellos_sumados"] == 1

        # Una visita = un movimiento; las métricas suman sellos, no visitas.
        async with SessionLocal() as s:
            cantidades = (await s.scalars(select(Movimiento.cantidad).where(Movimiento.tipo == "sello"))).all()
        assert sorted(cantidades) == [1, 2]
        assert (await p.get("/api/panel/metricas")).json()["hoy"]["sellos"] == 3


async def test_doble_sello_respeta_tiempo_entre_sellos(adm: AsyncClient, monkeypatch: pytest.MonkeyPatch) -> None:
    await crear_negocio("cafe", plan="pro", horas_entre_sellos=4, doble_sello_dias=[2])
    _hoy_es(monkeypatch, 2)
    async with cliente_http("cafe") as c:
        token = (await registrar(c))["token"]
    async with cliente_http("cafe") as p:
        await login(p, "cajero@cafe.mx")
        assert (await p.post(f"/api/panel/sello/{token}")).json()["sellos"] == 2
        r = await p.post(f"/api/panel/sello/{token}")
        assert r.status_code == 409 and codigo(r) == "muy_pronto"


async def test_doble_sello_apagado_en_basico(adm: AsyncClient, monkeypatch: pytest.MonkeyPatch) -> None:
    await crear_negocio("cafe", doble_sello_dias=[2])  # guardado de cuando era Pro
    _hoy_es(monkeypatch, 2)
    async with cliente_http("cafe") as c:
        token = (await registrar(c))["token"]
    async with cliente_http("cafe") as p:
        await login(p, "cajero@cafe.mx")
        r = (await p.post(f"/api/panel/sello/{token}")).json()
        assert r["sellos"] == 1 and r["sellos_sumados"] == 1


def test_dia_en_hora_de_mexico(monkeypatch: pytest.MonkeyPatch) -> None:
    # Martes 03:00 UTC = lunes 21:00 en la Ciudad de México.
    class Reloj(datetime):
        @classmethod
        def now(cls, tz=None):  # type: ignore[no-untyped-def, override]
            return datetime(2026, 12, 8, 3, 0, tzinfo=UTC).astimezone(tz)

    monkeypatch.setattr(planes, "datetime", Reloj)
    assert planes.dia_de_hoy() == 1


@pytest.mark.parametrize("dias", [[0], [8], [1, 2, 3, 4, 5, 6, 7, 1]])
async def test_dias_invalidos(adm: AsyncClient, dias: list[int]) -> None:
    assert (await adm.patch("/negocios/pro", json={"doble_sello_dias": dias})).status_code == 422


async def test_apagar_doble_sello(adm: AsyncClient) -> None:
    await adm.patch("/negocios/pro", json={"doble_sello_dias": [6, 7]})
    n = (await adm.patch("/negocios/pro", json={"doble_sello_dias": []})).json()
    assert n["doble_sello_dias"] == []
    assert (await _tema("pro"))["doble_sello"] is None


# --- Sello personalizado (imagen) -------------------------------------------------


def _subir_sello(adm: AsyncClient, slug: str, datos: bytes, tipo: str = "image/png"):  # type: ignore[no-untyped-def]
    return adm.put(f"/negocios/{slug}/sello", content=datos, headers={"Content-Type": tipo})


async def test_subir_sello(adm: AsyncClient, tmp_path: Path) -> None:
    r = await _subir_sello(adm, "pro", png((800, 800)))
    assert r.status_code == 200, r.text
    n = r.json()
    url = n["tema"]["sello_url"]
    assert url.startswith("/logos/pro/sello-") and url.endswith(".webp")
    assert n["sello"] == f"https://pro.sellos.test{url}"
    img = Image.open(tmp_path / "logos" / "pro" / Path(url).name)
    assert img.format == "WEBP" and img.size == (256, 256)
    assert (await _tema("pro"))["tema"]["sello_url"] == url

    # Subir otro reemplaza el archivo.
    url2 = (await _subir_sello(adm, "pro", png((400, 400)))).json()["tema"]["sello_url"]
    archivos = sorted(f.name for f in (tmp_path / "logos" / "pro").iterdir())
    assert archivos == [Path(url2).name]


async def test_logo_y_sello_no_se_borran_entre_si(adm: AsyncClient, tmp_path: Path) -> None:
    carpeta = tmp_path / "logos" / "pro"
    sello = (await _subir_sello(adm, "pro", png())).json()["tema"]["sello_url"]
    logo = (await adm.put("/negocios/pro/logo", content=png(), headers={"Content-Type": "image/png"})).json()
    assert (carpeta / Path(sello).name).exists()  # subir el logo no borra el sello
    assert (await adm.delete("/negocios/pro/logo")).status_code == 200
    assert (carpeta / Path(sello).name).exists()  # quitar el logo tampoco
    assert not (carpeta / Path(logo["tema"]["logo_url"]).name).exists()

    n = (await adm.delete("/negocios/pro/sello")).json()
    assert "sello_url" not in n["tema"] and n["sello"] is None
    assert not carpeta.exists()


async def test_sello_requiere_pro_y_se_oculta_al_bajar(adm: AsyncClient) -> None:
    r = await _subir_sello(adm, "basico", png())
    assert r.status_code == 422 and r.json()["detail"]["funcion"] == "sello_personalizado"
    await _subir_sello(adm, "pro", png())
    await adm.patch("/negocios/pro", json={"plan": "basico"})
    assert "sello_url" not in (await _tema("pro"))["tema"]
    assert (await adm.get("/negocios/pro")).json()["sello"] is not None  # sigue guardado
    assert (await adm.delete("/negocios/pro/sello")).status_code == 200  # quitarlo se puede en cualquier plan


@pytest.mark.parametrize(
    ("datos", "tipo", "status", "codigo_esperado"),
    [
        (png(formato="JPEG"), "image/jpeg", 415, "sello_formato_no_soportado"),
        (png(formato="JPEG"), "image/png", 422, "sello_formato_no_soportado"),  # el contenido manda
        (b"no es una imagen", "image/png", 422, "sello_invalido"),
        (png((40, 40)), "image/png", 422, "sello_muy_chico"),
        (b"0" * (1024 * 1024 + 1), "image/png", 413, "sello_muy_grande"),
    ],
)
async def test_sello_invalido(adm: AsyncClient, datos: bytes, tipo: str, status: int, codigo_esperado: str) -> None:
    r = await _subir_sello(adm, "pro", datos, tipo)
    assert r.status_code == status, r.text
    assert codigo(r) == codigo_esperado
