"""Qué incluye cada plan. Es la única tabla: la API, la tarjeta y el panel preguntan aquí.

- Al GUARDAR (API de admin), una opción que el plan no incluye responde 422 `requiere_plan`.
- Al MOSTRAR, lo que el plan no incluye no se aplica aunque esté guardado. Así, bajar de plan
  no borra nada y al volver a subir reaparece.
- El negocio demo tiene todo, porque sirve para vender.
"""

from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

from app.core.config import get_settings
from app.core.errores import error
from app.models import Negocio

PLANES = ("basico", "pro")
FUNCIONES = ("sello_personalizado", "metricas_dia", "premios_intermedios", "doble_sello", "ingles")
POR_PLAN: dict[str, frozenset[str]] = {
    "basico": frozenset(),
    "pro": frozenset(FUNCIONES),
}
NOMBRE_DIAS = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábados", "domingos")


def tiene(n: Negocio, funcion: str) -> bool:
    return n.es_demo or funcion in POR_PLAN.get(n.plan, frozenset())


def funciones(n: Negocio) -> dict[str, bool]:
    return {f: tiene(n, f) for f in FUNCIONES}


def exigir(n: Negocio, funcion: str) -> None:
    if not tiene(n, funcion):
        error(422, "requiere_plan", funcion=funcion, plan_minimo="pro")


def ingles(n: Negocio) -> bool:
    """¿La tarjeta se ofrece también en inglés? (lo activó el negocio y su plan lo incluye)."""
    return (n.ingles or n.es_demo) and tiene(n, "ingles")  # la demo lo enseña siempre


def tema(n: Negocio) -> dict[str, Any]:
    """El tema que se muestra: sin lo que el plan no incluye (imagen del sello, textos en inglés).

    El emoji del sello (`icono_sello`) es de todos los planes; solo la imagen (`sello_url`) es de Pro.
    """
    t = dict(n.tema or {})
    if not tiene(n, "sello_personalizado"):
        t.pop("sello_url", None)
    if not ingles(n) or not t.get("texto_bienvenida_en"):
        t.pop("texto_bienvenida_en", None)
    t.pop("colores_logo", None)  # solo le sirve a Hatchway
    return t


def dia_de_hoy() -> int:
    """1 = lunes … 7 = domingo, en la zona horaria del negocio (México)."""
    return datetime.now(ZoneInfo(get_settings().zona_horaria)).isoweekday()


def doble_sello(n: Negocio) -> dict[str, Any] | None:
    """Días de doble sello vigentes, o None si no hay (o el plan no lo incluye)."""
    dias = sorted(n.doble_sello_dias or [])
    if not dias or not tiene(n, "doble_sello"):
        return None
    return {"dias": dias, "hoy": dia_de_hoy() in dias}


def sellos_por_visita(n: Negocio) -> int:
    d = doble_sello(n)
    return 2 if d and d["hoy"] else 1
