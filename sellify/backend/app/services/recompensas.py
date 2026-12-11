"""Recompensas escalonadas: premios intermedios + la meta, en una sola tarjeta.

Ejemplo: [{"sellos": 2, "premio": "1 sticker"}, {"sellos": 10, "premio": "1 refresco", "premio_en": "1 soda"}]

- `premio_en` (opcional) es el premio en inglés, para la tarjeta bilingüe (Pro). Si falta, la tarjeta
  en inglés muestra el premio en español.

- La ÚLTIMA recompensa es la meta: se guarda en `Negocio.meta_sellos` y `Negocio.premio`
  (las columnas de siempre). Las anteriores van en `Negocio.premios_intermedios`.
- Un premio intermedio NO descuenta sellos y se puede canjear una vez por vuelta
  (`Tarjeta.hitos_canjeados`).
- Canjear la meta descuenta `meta_sellos` y empieza una vuelta nueva (vacía hitos_canjeados).
- Los premios intermedios son del plan Pro: si el plan no los incluye, se guardan pero no se
  muestran ni se pueden canjear (app/services/planes.py).
"""

from typing import Any

from app.models import Negocio, Tarjeta
from app.services import planes

MAX_RECOMPENSAS = 5
MAX_SELLOS = 50
MAX_PREMIO = 80


def validar(lista: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Devuelve la lista normalizada o lanza ValueError con el motivo."""
    if not 1 <= len(lista) <= MAX_RECOMPENSAS:
        raise ValueError(f"debe haber de 1 a {MAX_RECOMPENSAS} recompensas")
    limpia: list[dict[str, Any]] = []
    for r in lista:
        sellos, premio = r.get("sellos"), r.get("premio")
        if not isinstance(sellos, int) or isinstance(sellos, bool) or not 1 <= sellos <= MAX_SELLOS:
            raise ValueError(f"sellos debe ser un entero de 1 a {MAX_SELLOS}")
        if not isinstance(premio, str) or not 1 <= len(premio.strip()) <= MAX_PREMIO:
            raise ValueError(f"premio debe tener de 1 a {MAX_PREMIO} caracteres")
        if limpia and sellos <= limpia[-1]["sellos"]:
            raise ValueError("los sellos deben ser estrictamente crecientes")
        en = r.get("premio_en")
        if en is not None and (not isinstance(en, str) or len(en.strip()) > MAX_PREMIO):
            raise ValueError(f"premio_en debe tener hasta {MAX_PREMIO} caracteres")
        item = {"sellos": sellos, "premio": premio.strip()}
        if en and en.strip():
            item["premio_en"] = en.strip()
        limpia.append(item)
    return limpia


def lista(n: Negocio, *, guardadas: bool = False) -> list[dict[str, Any]]:
    """Recompensas vigentes, ordenadas; la última es la meta.

    guardadas=True devuelve también los premios intermedios que el plan no incluye (para la API de admin).
    """
    intermedios = n.premios_intermedios or [] if guardadas or planes.tiene(n, "premios_intermedios") else []
    meta = {"sellos": n.meta_sellos, "premio": n.premio}
    if n.premio_en:
        meta["premio_en"] = n.premio_en
    todas = [*intermedios, meta]
    if not guardadas and not planes.ingles(n):  # la tarjeta solo recibe el inglés si lo usa
        todas = [{k: v for k, v in r.items() if k != "premio_en"} for r in todas]
    return todas


def aplicar(n: Negocio, recompensas: list[dict[str, Any]]) -> None:
    """Guarda una lista ya validada en las columnas del negocio."""
    *intermedios, meta = recompensas
    n.premios_intermedios = intermedios
    n.meta_sellos = meta["sellos"]
    n.premio = meta["premio"]
    n.premio_en = meta.get("premio_en")


def intermedio(n: Negocio, sellos: int) -> dict[str, Any] | None:
    if not planes.tiene(n, "premios_intermedios"):
        return None
    return next((r for r in n.premios_intermedios or [] if r["sellos"] == sellos), None)


def con_estado(n: Negocio, t: Tarjeta) -> list[dict[str, Any]]:
    """Recompensas con lo que la tarjeta puede canjear ahora."""
    canjeados = set(t.hitos_canjeados or [])
    salida = []
    for r in lista(n):
        es_meta = r["sellos"] == n.meta_sellos
        canjeado = not es_meta and r["sellos"] in canjeados
        salida.append(
            {
                **r,
                "es_meta": es_meta,
                "canjeado": canjeado,
                "disponible": t.sellos >= r["sellos"] and not canjeado,
            }
        )
    return salida
