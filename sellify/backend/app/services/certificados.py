"""Cola de certificados HTTPS por negocio.

La API corre como `sellify` (sin root), y certbot necesita root. Por eso:
  1. La API crea un archivo vacío  <dir>/pendientes/<slug>.
  2. `sellify-certificados.path` (systemd) lo detecta y corre, como root,
     deploy/certificados.sh: valida el slug, ejecuta certbot y escribe
     "listo" o "error" en <dir>/estado/<slug>, y borra el pendiente.
  3. La API lee el estado de ahí.

`estado/` pertenece a root: la API solo lo lee. Así nadie puede usar un
symlink en estado/ para que root sobrescriba otro archivo.
"""

import re
from pathlib import Path
from typing import Literal

from app.core.config import get_settings
from app.models.negocio import SLUG_REGEX

Estado = Literal["ninguno", "pendiente", "listo", "error"]


def _dir() -> Path:
    return Path(get_settings().dir_certificados)


def solicitar(slug: str) -> None:
    if not re.fullmatch(SLUG_REGEX, slug):  # defensa extra; el slug ya viene validado
        raise ValueError(slug)
    pendientes = _dir() / "pendientes"
    pendientes.mkdir(parents=True, exist_ok=True)
    (pendientes / slug).touch()


def estado(slug: str) -> Estado:
    if (_dir() / "pendientes" / slug).exists():
        return "pendiente"
    try:
        valor = (_dir() / "estado" / slug).read_text().strip()
    except OSError:
        return "ninguno"
    return "listo" if valor == "listo" else "error"
