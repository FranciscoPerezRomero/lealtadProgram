"""Cartel imprimible para el mostrador: nombre, recompensas y QR del negocio (PNG + PDF)."""

from pathlib import Path

import qrcode
from PIL import Image, ImageColor, ImageDraw, ImageFont

from app.models import Negocio
from app.services import recompensas

ANCHO, ALTO = 1240, 1748  # A5 a 150 dpi


def _fuente(tamano: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for ruta in (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf",
    ):
        if Path(ruta).exists():
            return ImageFont.truetype(ruta, tamano)
    return ImageFont.load_default(size=tamano)


def _color(valor: str | None, defecto: str) -> tuple[int, int, int]:
    try:
        return ImageColor.getrgb(valor or defecto)[:3]
    except ValueError:
        return ImageColor.getrgb(defecto)[:3]


def _centrado(d: ImageDraw.ImageDraw, y: int, texto: str, fuente, color) -> int:  # type: ignore[no-untyped-def]
    # Parte el texto en líneas que quepan en el ancho útil.
    palabras, lineas, actual = texto.split(), [], ""
    for p in palabras:
        prueba = f"{actual} {p}".strip()
        if d.textlength(prueba, font=fuente) <= ANCHO - 160:
            actual = prueba
        else:
            lineas.append(actual)
            actual = p
    lineas.append(actual)
    for linea in lineas:
        ancho = d.textlength(linea, font=fuente)
        d.text(((ANCHO - ancho) / 2, y), linea, font=fuente, fill=color)
        y += int(fuente.size * 1.25) if hasattr(fuente, "size") else 40
    return y


def generar(negocio: Negocio, url: str, carpeta: Path) -> tuple[Path, Path]:
    tema = negocio.tema or {}
    primario = _color(tema.get("color_primario"), "#1f2937")
    fondo = _color(tema.get("color_secundario"), "#ffffff")
    texto = _color(tema.get("color_texto"), "#111111")

    img = Image.new("RGB", (ANCHO, ALTO), fondo)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, ANCHO, 260], fill=primario)
    _centrado(d, 80, negocio.nombre, _fuente(86), (255, 255, 255))

    lista = recompensas.lista(negocio)
    y = _centrado(d, 300, "Junta sellos y gana", _fuente(54), texto)
    if len(lista) == 1:
        y = _centrado(d, y + 10, negocio.premio, _fuente(72), primario)
        _centrado(d, y + 10, f"al completar {negocio.meta_sellos} sellos", _fuente(44), texto)
    else:
        # Una línea por premio; con más premios, letra más chica para no invadir el QR (empieza en y=760).
        tamano = {2: 52, 3: 46, 4: 40}.get(len(lista), 34)
        y += 10
        for r in lista:
            linea = f"{r['sellos']} sellos → {r['premio']}"
            y = _centrado(d, y, linea, _fuente(tamano + (8 if r is lista[-1] else 0)), primario if r is lista[-1] else texto)

    qr = qrcode.QRCode(border=2, error_correction=qrcode.constants.ERROR_CORRECT_M)
    qr.add_data(url)
    qr.make(fit=True)
    # Módulos de tamaño entero (sin reescalar) para que cada cuadro mida igual.
    qr.box_size = 760 // (qr.modules_count + 2 * qr.border)
    # Siempre negro sobre blanco: un QR de color falla en cámaras baratas.
    qr_img = qr.make_image(fill_color="black", back_color="white").convert("RGB")
    lado = qr_img.size[0]
    img.paste(qr_img, ((ANCHO - lado) // 2, 760 + (760 - lado) // 2))

    _centrado(d, 1550, "Escanea con la cámara de tu celular", _fuente(46), texto)
    _centrado(d, 1630, "No necesitas instalar nada", _fuente(36), texto)

    carpeta.mkdir(parents=True, exist_ok=True)
    png, pdf = carpeta / f"{negocio.slug}.png", carpeta / f"{negocio.slug}.pdf"
    img.save(png)
    img.save(pdf, resolution=150)
    return png, pdf
