"""Logo del negocio: validar, normalizar y guardar (sin servicios externos).

Se sube desde Hatchway por la API de admin. Aquí se:
  1. valida que sea PNG, JPEG o WebP de verdad (por contenido, no por extensión),
     con límites de tamaño y de píxeles (evita "bombas" de descompresión);
  2. normaliza: orientación EXIF, sin metadatos, máximo 512 px, WebP;
  3. genera los íconos de la app (192 y 512 px, cuadrados, con margen para
     íconos "maskable" de Android e iOS);
  4. guarda en <dir_logos>/<slug>/<hash>.webp. El nombre cambia con el contenido,
     así Nginx puede cachearlo 30 días sin servir un logo viejo.

Nginx sirve la carpeta en https://<slug>.sellos.../logos/ (deploy/nginx/sellify.conf).
"""

import hashlib
import io
import os
import re
import shutil
import tempfile
import warnings
from pathlib import Path
from typing import Any

from PIL import Image, ImageColor, ImageOps

from app.core.config import get_settings
from app.models.negocio import SLUG_REGEX

MAX_BYTES = 2 * 1024 * 1024
MAX_PIXELES = 25_000_000  # ~5000 × 5000
MIN_LADO = 64
LADO_LOGO = 512
FORMATOS = {"PNG", "JPEG", "WEBP"}
TIPOS = {"image/png", "image/jpeg", "image/webp"}


class LogoInvalido(ValueError):
    """`codigo` es el código de error que ve Hatchway."""

    def __init__(self, codigo: str) -> None:
        super().__init__(codigo)
        self.codigo = codigo


def _dir(slug: str) -> Path:
    if not re.fullmatch(SLUG_REGEX, slug):  # el slug se usa como nombre de carpeta
        raise ValueError(slug)
    return Path(get_settings().dir_logos) / slug


def procesar(datos: bytes) -> Image.Image:
    if len(datos) > MAX_BYTES:
        raise LogoInvalido("logo_muy_grande")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            img = Image.open(io.BytesIO(datos))
            if img.format not in FORMATOS:
                raise LogoInvalido("logo_formato_no_soportado")
            if img.width * img.height > MAX_PIXELES:
                raise LogoInvalido("logo_muy_grande")
            img.load()
    except LogoInvalido:
        raise
    except (OSError, SyntaxError, ValueError, Image.DecompressionBombError, Image.DecompressionBombWarning):
        raise LogoInvalido("logo_invalido") from None
    img = ImageOps.exif_transpose(img)
    if min(img.size) < MIN_LADO:
        raise LogoInvalido("logo_muy_chico")
    img = img.convert("RGBA")
    img.thumbnail((LADO_LOGO, LADO_LOGO), Image.Resampling.LANCZOS)
    return img


def _icono(logo: Image.Image, lado: int, fondo: str) -> bytes:
    """Cuadrado de `fondo` con el logo centrado al 70 % (zona segura de los íconos maskable)."""
    try:
        color = ImageColor.getrgb(fondo)[:3]
    except ValueError:
        color = (255, 255, 255)
    lienzo = Image.new("RGBA", (lado, lado), (*color, 255))
    copia = logo.copy()
    copia.thumbnail((int(lado * 0.7), int(lado * 0.7)), Image.Resampling.LANCZOS)
    lienzo.alpha_composite(copia, ((lado - copia.width) // 2, (lado - copia.height) // 2))
    salida = io.BytesIO()
    lienzo.convert("RGB").save(salida, "PNG", optimize=True)
    return salida.getvalue()


def _escribir(destino: Path, contenido: bytes) -> None:
    fd, tmp = tempfile.mkstemp(dir=destino.parent, prefix=".tmp-")
    with os.fdopen(fd, "wb") as f:
        f.write(contenido)
    os.chmod(tmp, 0o644)  # Nginx (www-data) lo lee
    os.replace(tmp, destino)


def guardar(slug: str, img: Image.Image, fondo_iconos: str) -> dict[str, Any]:
    """Guarda logo + íconos y borra los anteriores. Devuelve las claves para `negocio.tema`."""
    webp = io.BytesIO()
    img.save(webp, "WEBP", quality=90, method=6)
    logo = webp.getvalue()
    i192, i512 = _icono(img, 192, fondo_iconos), _icono(img, 512, fondo_iconos)
    h = hashlib.sha256(logo + fondo_iconos.encode()).hexdigest()[:12]

    carpeta = _dir(slug)
    carpeta.mkdir(parents=True, exist_ok=True)
    nuevos = {f"{h}.webp": logo, f"{h}-192.png": i192, f"{h}-512.png": i512}
    for nombre, contenido in nuevos.items():
        _escribir(carpeta / nombre, contenido)
    for viejo in carpeta.iterdir():
        if viejo.name not in nuevos:
            viejo.unlink(missing_ok=True)

    base = f"/logos/{slug}/{h}"
    return {"logo_url": f"{base}.webp", "iconos_app": {"192": f"{base}-192.png", "512": f"{base}-512.png"}}


def borrar(slug: str) -> None:
    shutil.rmtree(_dir(slug), ignore_errors=True)
