import io
import os
from collections import OrderedDict

from PIL import Image, ImageOps

from uvk.config import IMG_EXTS, FULL_MAX_W, THUMB_W, CACHE_MAX
from uvk.helpers import natkey

try:
    from core.archives import is_archive, count as cbz_count, read_index
except Exception:
    def is_archive(p):
        return False
    def cbz_count(p):
        return 0
    def read_index(p, i):
        return b""


def scan(folder, pdf, sort_mode="Имя"):
    try:
        names = os.listdir(folder)
    except Exception:
        return []
    paths = [os.path.join(folder, n) for n in names
             if os.path.isfile(os.path.join(folder, n))]
    if sort_mode == "Дата":
        paths.sort(key=lambda p: os.path.getmtime(p), reverse=True)
    elif sort_mode == "Размер":
        paths.sort(key=lambda p: os.path.getsize(p), reverse=True)
    else:
        paths.sort(key=lambda p: natkey(os.path.basename(p)))
    items = []
    for path in paths:
        name = os.path.basename(path)
        ext = os.path.splitext(name)[1].lower()
        if is_archive(path):
            try:
                for p in range(cbz_count(path)):
                    items.append({"type": "cbz", "path": path, "page": p,
                                  "name": "{} [{}]".format(name, p + 1)})
            except Exception:
                pass
        elif ext in IMG_EXTS:
            n = 1
            try:
                with Image.open(path) as im:
                    n = max(1, int(getattr(im, "n_frames", 1)))
            except Exception:
                n = 1
            if n > 1:
                for p in range(n):
                    items.append({"type": "img", "path": path, "page": p,
                                  "name": "{} [{}]".format(name, p + 1)})
            else:
                items.append({"type": "img", "path": path, "page": 0, "name": name})
        elif ext == ".pdf":
            try:
                for p in range(pdf.count(path)):
                    items.append({"type": "pdf", "path": path, "page": p,
                                  "name": "{} [стр. {}]".format(name, p + 1)})
            except Exception:
                pass
    return items


def _encode(im):
    b = io.BytesIO()
    if im.mode in ("RGBA", "LA", "P"):
        im.convert("RGBA").save(b, "PNG")
        return b.getvalue(), "png"
    im.convert("RGB").save(b, "JPEG", quality=92)
    return b.getvalue(), "jpg"


def image_bytes(path, max_w=FULL_MAX_W, rotate=0, page=0):
    im = Image.open(path)
    try:
        if int(getattr(im, "n_frames", 1)) > 1:
            im.seek(min(int(page), im.n_frames - 1))
    except Exception:
        pass
    try:
        im.draft("RGB", (max_w, max_w))
    except Exception:
        pass
    im = ImageOps.exif_transpose(im)
    if im.width > max_w:
        im = im.resize((max_w, max(1, int(im.height * max_w / im.width))), Image.LANCZOS)
    if rotate:
        im = im.rotate(-rotate, expand=True)
    return _encode(im)


def cbz_bytes(path, index, max_w=FULL_MAX_W, rotate=0):
    im = Image.open(io.BytesIO(read_index(path, index)))
    if im.width > max_w:
        im = im.resize((max_w, max(1, int(im.height * max_w / im.width))), Image.LANCZOS)
    if rotate:
        im = im.rotate(-rotate, expand=True)
    return _encode(im)


def thumb_bytes(path, rotate=0, page=0):
    return image_bytes(path, max_w=THUMB_W, rotate=rotate, page=page)


def rotate_bytes(data, ext, rotate):
    im = Image.open(io.BytesIO(data))
    return _encode(im.rotate(-rotate, expand=True))


def exif_summary(path):
    try:
        from PIL import ExifTags
        with Image.open(path) as im:
            ex = im.getexif()
            want = {"Make", "Model", "DateTimeOriginal", "ExposureTime",
                    "FNumber", "ISOSpeedRatings", "FocalLength", "LensModel"}
            out = []
            for src in (ex, ex.get_ifd(0x8769)):
                for k, v in src.items():
                    nm = ExifTags.TAGS.get(k, str(k))
                    if nm in want:
                        out.append("{}: {}".format(nm, str(v)[:40]))
            return "\n".join(out[:6])
    except Exception:
        return ""


class TextureCache:
    def __init__(self, limit=CACHE_MAX):
        self.limit = limit
        self.d = OrderedDict()

    def get(self, k):
        if k in self.d:
            self.d.move_to_end(k)
            return self.d[k]
        return None

    def put(self, k, v):
        self.d[k] = v
        self.d.move_to_end(k)
        while len(self.d) > self.limit:
            self.d.popitem(last=False)

    def clear(self):
        self.d.clear()
