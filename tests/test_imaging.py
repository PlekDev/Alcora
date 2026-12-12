import io

from PIL import Image, ImageDraw, ImageFilter

from alcora.documents.imaging import prepare, sharpness


def _png(img: Image.Image) -> bytes:
    out = io.BytesIO()
    img.save(out, format="PNG")
    return out.getvalue()


def _text_image(size: tuple[int, int]) -> Image.Image:
    img = Image.new("RGB", size, "white")
    draw = ImageDraw.Draw(img)
    for y in range(10, size[1] - 10, 14):
        draw.text((10, y), "Depósito $15,000.00 30/09/2026", fill="black")
    return img


def test_small_image_is_enlarged_and_flagged() -> None:
    prep = prepare(_png(_text_image((300, 200))))
    out = Image.open(io.BytesIO(prep.png))
    assert prep.low_quality and min(out.size) >= 1000


def test_blur_lowers_sharpness() -> None:
    img = _text_image((900, 900))
    assert sharpness(img.filter(ImageFilter.GaussianBlur(3))) < sharpness(img)


def test_sharp_large_image_is_not_flagged() -> None:
    prep = prepare(_png(_text_image((1100, 1100))))
    assert not prep.low_quality
