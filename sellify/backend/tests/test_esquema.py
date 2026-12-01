from datetime import UTC, datetime

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Cliente, Negocio, Tarjeta


def _negocio(slug: str = "cafeteria-lupita") -> Negocio:
    return Negocio(slug=slug, nombre="Cafetería Lupita", premio="1 café gratis")


def _cliente(negocio: Negocio, telefono: str = "+525512345678") -> Cliente:
    return Cliente(
        negocio_id=negocio.id,
        telefono=telefono,
        nombre="Ana",
        pin_hash="x",
        privacidad_aceptada_at=datetime.now(UTC),
    )


async def test_negocio_toma_defaults(db: AsyncSession) -> None:
    n = _negocio()
    db.add(n)
    await db.flush()
    await db.refresh(n)
    assert (n.plan, n.meta_sellos, n.horas_entre_sellos, n.activo, n.tema) == ("basico", 10, 4, True, {})


@pytest.mark.parametrize("slug", ["Mayusculas", "-guion-inicial", "con espacio", "a" * 50, "acentó"])
async def test_slug_invalido_se_rechaza(db: AsyncSession, slug: str) -> None:
    db.add(_negocio(slug))
    with pytest.raises(IntegrityError):
        await db.flush()


async def test_mismo_telefono_en_dos_negocios_es_valido(db: AsyncSession) -> None:
    a, b = _negocio("negocio-a"), _negocio("negocio-b")
    db.add_all([a, b])
    await db.flush()
    db.add_all([_cliente(a), _cliente(b)])
    await db.flush()  # no lanza: cada negocio tiene sus propios clientes


async def test_telefono_duplicado_en_mismo_negocio_se_rechaza(db: AsyncSession) -> None:
    n = _negocio()
    db.add(n)
    await db.flush()
    db.add_all([_cliente(n), _cliente(n)])
    with pytest.raises(IntegrityError):
        await db.flush()


async def test_sellos_no_pueden_ser_negativos(db: AsyncSession) -> None:
    n = _negocio()
    db.add(n)
    await db.flush()
    c = _cliente(n)
    db.add(c)
    await db.flush()
    db.add(Tarjeta(cliente_id=c.id, negocio_id=n.id, token="t", sellos=-1))
    with pytest.raises(IntegrityError):
        await db.flush()
