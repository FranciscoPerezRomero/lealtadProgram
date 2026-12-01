import pytest

from app.services.telefono import enmascarar, normalizar
from app.services.tenant import slug_desde_host


@pytest.mark.parametrize(
    "entrada", ["5512345678", "55 1234 5678", "+52 55-1234-5678", "525512345678", "5215512345678", "(55) 1234.5678"]
)
def test_normaliza_formatos_mexicanos(entrada: str) -> None:
    assert normalizar(entrada) == "+525512345678"


@pytest.mark.parametrize("entrada", ["", "123", "0512345678", "55123456789", "+1 555 123 4567", "abc"])
def test_rechaza_invalidos(entrada: str) -> None:
    with pytest.raises(ValueError):
        normalizar(entrada)


def test_enmascara() -> None:
    assert enmascarar("+525512345678") == "••• ••• 5678"


@pytest.mark.parametrize(
    ("host", "slug"),
    [
        ("cafe.sellos.test", "cafe"),
        ("CAFE.sellos.test:8443", "cafe"),
        ("cafe.sellos.test.", "cafe"),
        ("sellos.test", None),
        ("a.b.sellos.test", None),
        ("cafe.otrodominio.com", None),
        ("cafesellos.test", None),
        (None, None),
    ],
)
def test_slug_desde_host(host: str | None, slug: str | None) -> None:
    assert slug_desde_host(host) == slug
