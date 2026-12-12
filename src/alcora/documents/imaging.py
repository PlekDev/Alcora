"""Preparación de imágenes y OCR de respaldo.

Solo se usa para lo que ve la IA; el anexo del PDF final siempre es el archivo original.
"""

import io
from typing import NamedTuple

from PIL import Image, ImageFilter, ImageOps, ImageStat

TARGET_SIDE = 1000  # lado corto al que se amplían las imágenes pequeñas
MAX_SIDE = 2600  # lado largo máximo, para no mandar imágenes enormes al modelo
TINY_SIDE = 500  # menos que esto se considera de baja calidad
BLUR_LIMIT = 600.0  # varianza de bordes (a 800 px) por debajo de la cual se ve borrosa


class Prepared(NamedTuple):
    png: bytes
    low_quality: bool


def sharpness(im: Image.Image) -> float:
    """Varianza de los bordes en una versión de tamaño fijo: baja = borrosa."""
    g = ImageOps.exif_transpose(im).convert("L")
    g.thumbnail((800, 800))
    return float(ImageStat.Stat(g.filter(ImageFilter.FIND_EDGES)).var[0])


def prepare(data: bytes) -> Prepared:
    """Corrige orientación, amplía, sube contraste y afila si hace falta."""
    im = ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert("RGB")
    low = min(im.size) < TINY_SIDE or sharpness(im) < BLUR_LIMIT
    scale = max(1.0, TARGET_SIDE / min(im.size))
    scale = min(scale, MAX_SIDE / max(im.size))
    if abs(scale - 1.0) > 0.01:
        size = (round(im.width * scale), round(im.height * scale))
        im = im.resize(size, Image.Resampling.LANCZOS)
    im = ImageOps.autocontrast(im, cutoff=1)
    if low:
        im = im.filter(ImageFilter.UnsharpMask(radius=2, percent=120, threshold=3))
    out = io.BytesIO()
    im.save(out, format="PNG")
    return Prepared(out.getvalue(), low)


def ocr(png: bytes) -> str | None:
    """Texto leído con Tesseract, o None si no está instalado o falla.

    Es una segunda lectura independiente del modelo con visión: sirve para confirmar citas.
    """
    try:
        import pytesseract  # type: ignore[import-untyped]

        im = Image.open(io.BytesIO(png))
        try:
            return str(pytesseract.image_to_string(im, lang="spa"))
        except pytesseract.TesseractError:
            return str(pytesseract.image_to_string(im))
    except Exception:  # sin pytesseract, sin binario o imagen ilegible: se sigue sin OCR
        return None
