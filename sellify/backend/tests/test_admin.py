"""API de administración que usa Hatchway (contrato: SELLITO_HATCHWAY.md, sección 4)."""

from collections.abc import AsyncIterator
from datetime import date, timedelta
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient

from app.core.config import get_settings
from app.main import app
from app.routers.admin import _hoy
from tests.conftest import cliente_http, crear_negocio, login, registrar

TOKEN = "t" * 40
NUEVO = {
    "slug": "cafeteria-lupita",
    "nombre": "Cafetería Lupita",
    "premio": "1 capuchino gratis",
    "email_dueno": "Lupita@Correo.mx",
    "plan": "pro",  # el emoji del sello es del paquete Pro
    "tema": {"color_primario": "#6B3A2A", "icono_sello": "☕"},
    "datos_legales": {"responsable": "Guadalupe Pérez"},
}


@pytest.fixture
def certs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(get_settings(), "admin_token", TOKEN)
    monkeypatch.setattr(get_settings(), "dir_certificados", str(tmp_path))
    return tmp_path


@pytest.fixture
async def adm(api: None, certs: Path) -> AsyncIterator[AsyncClient]:
    # Hatchway llama directo al puerto local: el Host no es el de ningún negocio.
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://127.0.0.1:8050/api/admin/v1",
        headers={"Authorization": f"Bearer {TOKEN}"},
    ) as c:
        yield c


# --- Autenticación -------------------------------------------------------------


async def test_sin_token_configurado_esta_deshabilitada(api: None, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "admin_token", "")
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://127.0.0.1:8050") as c:
        r = await c.get("/api/admin/v1/negocios", headers={"Authorization": "Bearer "})
    assert r.status_code == 503
    assert r.json()["detail"]["codigo"] == "admin_deshabilitada"


@pytest.mark.parametrize("header", [None, "Bearer incorrecto", f"Basic {TOKEN}", TOKEN])
async def test_token_invalido(api: None, certs: Path, header: str | None) -> None:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://127.0.0.1:8050") as c:
        r = await c.get("/api/admin/v1/negocios", headers={"Authorization": header} if header else {})
    assert r.status_code == 401
    assert r.json()["detail"]["codigo"] == "token_invalido"


async def test_salud(adm: AsyncClient) -> None:
    assert (await adm.get("/salud")).json() == {"estado": "ok"}


# --- Alta ----------------------------------------------------------------------


async def test_crear_negocio_completo(adm: AsyncClient, certs: Path) -> None:
    r = await adm.post("/negocios", json=NUEVO)
    assert r.status_code == 201, r.text
    cuerpo = r.json()
    n = cuerpo["negocio"]
    assert n["slug"] == "cafeteria-lupita"
    assert n["url"] == "https://cafeteria-lupita.sellos.test"
    assert n["estado"] == "vencido"  # sin pagado_hasta
    assert n["certificado"] == "pendiente"
    assert n["tema"] == {"color_primario": "#6B3A2A", "icono_sello": "☕"}
    assert n["metricas"] == {"clientes": 0, "sellos_30d": 0, "canjes_30d": 0}
    assert (certs / "pendientes" / "cafeteria-lupita").exists()

    # El dueño puede entrar al panel con la contraseña temporal y debe cambiarla.
    dueno = cuerpo["dueno"]
    assert dueno["email"] == "lupita@correo.mx"
    async with cliente_http("cafeteria-lupita") as http:
        r = await http.post("/api/auth/login", json={"email": dueno["email"], "password": dueno["password_temporal"]})
        assert r.status_code == 200, r.text
        assert r.json()["debe_cambiar_password"] is True

    # Y la página pública ya resuelve el negocio.
    async with cliente_http("cafeteria-lupita") as http:
        assert (await http.get("/api/tema")).status_code == 200


async def test_slug_ocupado(adm: AsyncClient) -> None:
    assert (await adm.post("/negocios", json=NUEVO)).status_code == 201
    r = await adm.post("/negocios", json={**NUEVO, "email_dueno": "otro@correo.mx"})
    assert r.status_code == 409
    assert r.json()["detail"]["codigo"] == "slug_ocupado"


@pytest.mark.parametrize(
    "cambio",
    [
        {"slug": "Con Mayusculas"},
        {"slug": "-guion"},
        {"slug": "a" * 43},
        {"email_dueno": "no-es-correo"},
        {"meta_sellos": 0},
        {"horas_entre_sellos": 200},
        {"plan": "gratis"},
        {"tema": {"color_primario": "rojo"}},
        {"tema": {"campo_raro": "x"}},
        {"extra": 1},
    ],
)
async def test_alta_valida_datos(adm: AsyncClient, cambio: dict) -> None:
    r = await adm.post("/negocios", json={**NUEVO, **cambio})
    assert r.status_code == 422, r.text
    assert r.json()["detail"]["codigo"] == "datos_invalidos"


# --- Consulta y edición ----------------------------------------------------------


async def test_listar_y_ver_con_metricas(adm: AsyncClient) -> None:
    await adm.post("/negocios", json=NUEVO)
    await crear_negocio("demo", es_demo=True)
    async with cliente_http("cafeteria-lupita") as http:
        await registrar(http)

    lista = (await adm.get("/negocios")).json()
    assert [n["slug"] for n in lista] == ["cafeteria-lupita", "demo"]
    assert lista[0]["metricas"]["clientes"] == 1
    assert lista[1]["estado"] == "demo"
    assert lista[1]["certificado"] == "ninguno"

    assert (await adm.get("/negocios/cafeteria-lupita")).json()["metricas"]["clientes"] == 1
    r = await adm.get("/negocios/no-existe")
    assert r.status_code == 404
    assert r.json()["detail"]["codigo"] == "negocio_no_encontrado"


async def test_editar_fusiona_tema(adm: AsyncClient) -> None:
    await adm.post("/negocios", json=NUEVO)
    r = await adm.patch("/negocios/cafeteria-lupita", json={"premio": "1 pastel", "tema": {"color_texto": "#000000"}})
    assert r.status_code == 200, r.text
    n = r.json()
    assert n["premio"] == "1 pastel"
    assert n["tema"] == {"color_primario": "#6B3A2A", "icono_sello": "☕", "color_texto": "#000000"}
    assert n["nombre"] == "Cafetería Lupita"

    assert (await adm.patch("/negocios/cafeteria-lupita", json={"nombre": None})).status_code == 422
    assert (await adm.patch("/negocios/cafeteria-lupita", json={"slug": "otro"})).status_code == 422


# --- Pagos y estado ---------------------------------------------------------------


async def test_pago_extiende_reactiva_y_nunca_reduce(adm: AsyncClient) -> None:
    await adm.post("/negocios", json=NUEVO)
    await adm.post("/negocios/cafeteria-lupita/desactivar")
    hoy = _hoy()
    lejos, cerca = hoy + timedelta(days=40), hoy + timedelta(days=3)

    n = (await adm.post("/negocios/cafeteria-lupita/pago", json={"pagado_hasta": str(lejos), "referencia": "hw-1"})).json()
    assert n["pagado_hasta"] == str(lejos)
    assert n["activo"] is True
    assert n["estado"] == "al_dia"

    # Reintento o fecha menor: no cambia nada.
    for f in (lejos, cerca):
        n = (await adm.post("/negocios/cafeteria-lupita/pago", json={"pagado_hasta": str(f)})).json()
        assert n["pagado_hasta"] == str(lejos)

    # Para corregir un error, PATCH sí puede bajar la fecha.
    n = (await adm.patch("/negocios/cafeteria-lupita", json={"pagado_hasta": str(cerca)})).json()
    assert n["pagado_hasta"] == str(cerca)
    assert n["estado"] == "por_vencer"


async def test_desactivar_bloquea_sellos(adm: AsyncClient) -> None:
    await crear_negocio("cafe", pagado_hasta=date(2099, 1, 1))
    async with cliente_http("cafe") as cli, cliente_http("cafe") as panel:
        token = (await registrar(cli))["token"]
        await login(panel, "cajero@cafe.mx")
        n = (await adm.post("/negocios/cafe/desactivar")).json()
        assert n["activo"] is False
        assert n["estado"] == "inactivo"
        r = await panel.post(f"/api/panel/sello/{token}")
        assert r.status_code == 403
        # Los clientes conservan su tarjeta.
        assert (await cli.get("/api/tarjeta")).status_code == 200
    assert (await adm.post("/negocios/cafe/activar")).json()["estado"] == "al_dia"


# --- Usuarios ---------------------------------------------------------------------


async def test_crear_cajero_y_reset(adm: AsyncClient) -> None:
    await adm.post("/negocios", json=NUEVO)
    r = await adm.post("/negocios/cafeteria-lupita/usuarios", json={"email": "Caja@Correo.mx"})
    assert r.status_code == 201, r.text
    assert r.json()["rol"] == "cajero"
    assert r.json()["email"] == "caja@correo.mx"

    r = await adm.post("/negocios/cafeteria-lupita/usuarios", json={"email": "caja@correo.mx"})
    assert r.status_code == 409
    assert r.json()["detail"]["codigo"] == "email_ocupado"

    r = await adm.post("/negocios/cafeteria-lupita/usuarios/reset-password", json={"email": "caja@correo.mx"})
    nueva = r.json()["password_temporal"]
    async with cliente_http("cafeteria-lupita") as http:
        r = await http.post("/api/auth/login", json={"email": "caja@correo.mx", "password": nueva})
        assert r.status_code == 200
        assert r.json()["debe_cambiar_password"] is True

    r = await adm.post("/negocios/cafeteria-lupita/usuarios/reset-password", json={"email": "nadie@correo.mx"})
    assert r.status_code == 404
    assert r.json()["detail"]["codigo"] == "usuario_no_encontrado"


# --- Certificados -----------------------------------------------------------------


async def test_estado_del_certificado(adm: AsyncClient, certs: Path) -> None:
    await adm.post("/negocios", json=NUEVO)
    pendiente = certs / "pendientes" / "cafeteria-lupita"
    estado = certs / "estado"
    estado.mkdir()

    # Lo que haría el servicio root (deploy/certificados.sh) tras correr certbot:
    pendiente.unlink()
    (estado / "cafeteria-lupita").write_text("error\n")
    assert (await adm.get("/negocios/cafeteria-lupita")).json()["certificado"] == "error"

    r = await adm.post("/negocios/cafeteria-lupita/certificado")
    assert r.status_code == 202
    assert r.json()["certificado"] == "pendiente"

    pendiente.unlink()
    (estado / "cafeteria-lupita").write_text("listo\n")
    assert (await adm.get("/negocios/cafeteria-lupita")).json()["certificado"] == "listo"


async def test_admin_no_depende_del_host_ni_se_cruza_con_negocios(adm: AsyncClient, certs: Path) -> None:
    """Desde el subdominio de un negocio, sin token, la API de admin no responde."""
    await crear_negocio("cafe")
    async with cliente_http("cafe") as http:
        await login(http, "dueno@cafe.mx")  # ni con sesión de dueño
        r = await http.get("/api/admin/v1/negocios")
    assert r.status_code == 401
