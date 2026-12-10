"""Преобразования страниц на Pillow: инверсия, автообрезка, разворот."""
import io

from PIL import Image, ImageOps

BG = (18, 19, 25)


def _enc(im):
    buf = io.BytesIO()
    if im.mode in ("RGBA", "LA", "P"):
        im.convert("RGBA").save(buf, "PNG")
        return buf.getvalue(), "png"
    im.convert("RGB").save(buf, "JPEG", quality=92)
    return buf.getvalue(), "jpg"


def invert(data, ext="png"):
    im = Image.open(io.BytesIO(data)).convert("RGB")
    return _enc(ImageOps.invert(im))


def autocrop(data, ext="png", thr=246, pad=6):
    src = Image.open(io.BytesIO(data)).convert("RGB")
    mask = src.convert("L").point(lambda p: 0 if p > thr else 255)
    box = mask.getbbox()
    if not box:
        return data, ext
    l, t, r, b = box
    l = max(0, l - pad); t = max(0, t - pad)
    r = min(src.width, r + pad); b = min(src.height, b + pad)
    if (r - l) < 32 or (b - t) < 32:
        return data, ext
    return _enc(src.crop((l, t, r, b)))


def spread(a, b, ext="png", gap=10):
    ia = Image.open(io.BytesIO(a)).convert("RGB")
    ib = Image.open(io.BytesIO(b)).convert("RGB") if b else None
    h = max(ia.height, ib.height if ib else 0)

    def fit(im):
        if im.height != h:
            return im.resize((max(1, int(im.width * h / im.height)), h), Image.LANCZOS)
        return im

    ia = fit(ia)
    ib = fit(ib) if ib else None
    w = ia.width + (ib.width + gap if ib else 0)
    canvas = Image.new("RGB", (w, h), BG)
    canvas.paste(ia, (0, 0))
    if ib:
        canvas.paste(ib, (ia.width + gap, 0))
    return _enc(canvas)
