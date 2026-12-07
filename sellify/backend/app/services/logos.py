"""Logo y sello del negocio: validar, normalizar y guardar (sin servicios externos).

Se sube desde Hatchway por la API de admin. Aquí se:
  1. valida que sea PNG, JPEG o WebP de verdad (por contenido, no por extensión),
     con límites de tamaño y de píxeles (evita "bombas" de descompresión);
  2. normaliza: orientación EXIF, sin metadatos, máximo 512 px, WebP;
  3. genera los íconos de la app (192 y 512 px, cuadrados, con margen para
     íconos "maskable" de Android e iOS);
  4. guarda en <dir_logos>/<slug>/<hash>.webp. El nombre cambia con el contenido,
     así Nginx puede cachearlo 30 días sin servir un logo viejo.

El sello personalizado (Pro) usa la misma validación con sus propios límites: PNG o WebP,
1 MB, WebP de 256 px en <dir_logos>/<slug>/sello-<hash>.webp. Logo y sello comparten carpeta,
así que cada uno solo borra sus propios archivos.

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

SELLO_MAX_BYTES = 1024 * 1024
SELLO_LADO = 256
SELLO_FORMATOS = {"PNG", "WEBP"}
SELLO_TIPOS = {"image/png", "image/webp"}
_PREFIJO_SELLO = "sello-"


class LogoInvalido(ValueError):
    """`codigo` es el código de error que ve Hatchway."""

    def __init__(self, codigo: str) -> None:
        super().__init__(codigo)
        self.codigo = codigo


def _dir(slug: str) -> Path:
    if not re.fullmatch(SLUG_REGEX, slug):  # el slug se usa como nombre de carpeta
        raise ValueError(slug)
    return Path(get_settings().dir_logos) / slug


def procesar(
    datos: bytes,
    *,
    tipo: str = "logo",
    max_bytes: int = MAX_BYTES,
    formatos: set[str] = FORMATOS,
    lado: int = LADO_LOGO,
) -> Image.Image:
    """`tipo` ("logo" o "sello") es el prefijo de los códigos de error."""
    if len(datos) > max_bytes:
        raise LogoInvalido(f"{tipo}_muy_grande")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            img = Image.open(io.BytesIO(datos))
            if img.format not in formatos:
                raise LogoInvalido(f"{tipo}_formato_no_soportado")
            if img.width * img.height > MAX_PIXELES:
                raise LogoInvalido(f"{tipo}_muy_grande")
            img.load()
    except LogoInvalido:
        raise
    except (OSError, SyntaxError, ValueError, Image.DecompressionBombError, Image.DecompressionBombWarning):
        raise LogoInvalido(f"{tipo}_invalido") from None
    img = ImageOps.exif_transpose(img)
    if min(img.size) < MIN_LADO:
        raise LogoInvalido(f"{tipo}_muy_chico")
    img = img.convert("RGBA")
    img.thumbnail((lado, lado), Image.Resampling.LANCZOS)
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
    _limpiar(carpeta, conservar=set(nuevos), sello=False)

    base = f"/logos/{slug}/{h}"
    return {"logo_url": f"{base}.webp", "iconos_app": {"192": f"{base}-192.png", "512": f"{base}-512.png"}}


def guardar_sello(slug: str, img: Image.Image) -> dict[str, Any]:
    """Guarda la imagen del sello y borra la anterior. Devuelve la clave para `negocio.tema`."""
    webp = io.BytesIO()
    img.save(webp, "WEBP", quality=90, method=6)
    datos = webp.getvalue()
    nombre = f"{_PREFIJO_SELLO}{hashlib.sha256(datos).hexdigest()[:12]}.webp"
    carpeta = _dir(slug)
    carpeta.mkdir(parents=True, exist_ok=True)
    _escribir(carpeta / nombre, datos)
    _limpiar(carpeta, conservar={nombre}, sello=True)
    return {"sello_url": f"/logos/{slug}/{nombre}"}


def _limpiar(carpeta: Path, *, conservar: set[str], sello: bool) -> None:
    """Borra los archivos del logo (sello=False) o del sello (sello=True), salvo `conservar`."""
    if not carpeta.is_dir():
        return
    for f in carpeta.iterdir():
        if f.name.startswith(_PREFIJO_SELLO) == sello and f.name not in conservar:
            f.unlink(missing_ok=True)
    if not any(carpeta.iterdir()):
        shutil.rmtree(carpeta, ignore_errors=True)


def borrar(slug: str) -> None:
    _limpiar(_dir(slug), conservar=set(), sello=False)


def borrar_sello(slug: str) -> None:
    _limpiar(_dir(slug), conservar=set(), sello=True)
