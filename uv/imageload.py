"""Qt-декодер + Pillow-fallback: TIFF, CMYK, 16 бит, многостраничность."""
import io
import os

from PyQt6.QtGui import QImage, QImageReader

MULTI = {".tif", ".tiff", ".ico", ".gif", ".webp"}


def page_count(path):
    if os.path.splitext(path)[1].lower() not in MULTI:
        return 1
    try:
        from PIL import Image
        with Image.open(path) as im:
            return max(1, int(getattr(im, "n_frames", 1)))
    except Exception:
        return 1


def load(path, page=0):
    if page == 0:
        try:
            r = QImageReader(path)
            r.setAutoTransform(True)
            img = r.read()
            if not img.isNull():
                return img
        except Exception:
            pass
    try:
        from PIL import Image, ImageOps
        with Image.open(path) as im:
            if int(getattr(im, "n_frames", 1)) > 1:
                im.seek(min(page, im.n_frames - 1))
            im = ImageOps.exif_transpose(im)
            if im.mode in ("I;16", "I", "F", "1", "L", "LA", "CMYK", "YCbCr"):
                im = im.convert("RGBA" if im.mode == "LA" else "RGB")
            elif im.mode == "P":
                im = im.convert("RGBA" if "transparency" in im.info else "RGB")
            buf = io.BytesIO()
            if im.mode == "RGBA":
                im.save(buf, "PNG")
            else:
                im.convert("RGB").save(buf, "JPEG", quality=95)
            q = QImage.fromData(buf.getvalue())
            if not q.isNull():
                return q
    except Exception:
        pass
    return QImage()
