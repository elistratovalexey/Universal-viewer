"""CBZ/ZIP как последовательность страниц."""
import zipfile
from functools import lru_cache

from core.nat import natkey

IMG = (".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp")


def is_archive(path):
    return path.lower().endswith((".cbz", ".zip"))


@lru_cache(maxsize=48)
def list_images(path):
    with zipfile.ZipFile(path) as z:
        names = [n for n in z.namelist()
                 if n.lower().endswith(IMG) and not n.startswith("__MACOSX")]
    return sorted(names, key=natkey)


def count(path):
    return len(list_images(path))


def read_index(path, i):
    names = list_images(path)
    if 0 <= i < len(names):
        with zipfile.ZipFile(path) as z:
            return z.read(names[i])
    return b""
