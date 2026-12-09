import json
import queue
import urllib.error
import urllib.request

import fitz
from PyQt6.QtCore import QThread, pyqtSignal, QSize
from PyQt6.QtGui import QImage, QImageReader

from uv import __version__
from uv.config import API_URL, TAGS_URL
from uv.utils import vtuple


class UpdateCheck(QThread):
    result = pyqtSignal(dict)

    def _get(self, url):
        req = urllib.request.Request(url, headers={
            "User-Agent": f"UniversalViewer/{__version__}",
            "Accept": "application/vnd.github+json"})
        with urllib.request.urlopen(req, timeout=10) as r:
            return json.load(r)

    def run(self):
        try:
            data = self._get(API_URL)
            self.result.emit({"ok": True, "tag": data.get("tag_name", ""),
                              "url": data.get("html_url", ""),
                              "assets": data.get("assets", [])})
            return
        except urllib.error.HTTPError as e:
            if e.code != 404:
                self.result.emit({"ok": False, "error": f"HTTP {e.code}"})
                return
        except Exception as e:
            self.result.emit({"ok": False, "error": str(e)})
            return
        try:
            tags = self._get(TAGS_URL)
            names = [t.get("name", "") for t in tags if t.get("name")]
            if names:
                best = max(names, key=vtuple)
                self.result.emit({"ok": True, "tag": best, "assets": [], "url": ""})
            else:
                self.result.emit({"ok": True, "tag": "", "assets": [], "url": ""})
        except Exception as e:
            self.result.emit({"ok": False, "error": str(e)})


class Loader(QThread):
    loaded = pyqtSignal(str, int, object)
    thumbed = pyqtSignal(str, int, object)

    def __init__(self):
        super().__init__()
        self.q = queue.Queue()
        self._stop = False

    def submit(self, tasks):
        for t in tasks:
            self.q.put(t)

    def clear(self):
        try:
            while True:
                self.q.get_nowait()
        except queue.Empty:
            pass

    def stop(self):
        self._stop = True
        self.q.put(None)

    def run(self):
        while not self._stop:
            task = self.q.get()
            if task is None:
                break
            kind, path, page = task
            try:
                if kind in ("cbz", "thumb_cbz"):
                    from core.archives import read_index
                    raw = read_index(path, page)
                    if kind == "cbz":
                        img = QImage.fromData(raw)
                        if not img.isNull():
                            self.loaded.emit(path, page, img)
                    else:
                        import io as _io
                        from PIL import Image as _P
                        im = _P.open(_io.BytesIO(raw))
                        im.thumbnail((200, 200))
                        b = _io.BytesIO()
                        im.convert("RGB").save(b, "PNG")
                        img = QImage.fromData(b.getvalue())
                        if not img.isNull():
                            self.thumbed.emit(path, page, img)
                elif kind == "img":
                    r = QImageReader(path)
                    r.setAutoTransform(True)
                    img = r.read()
                    if not img.isNull():
                        self.loaded.emit(path, page, img)
                elif kind == "pdf":
                    doc = fitz.open(path)
                    pix = doc[page].get_pixmap(dpi=150)
                    img = QImage.fromData(pix.tobytes("png"))
                    doc.close()
                    if not img.isNull():
                        self.loaded.emit(path, page, img)
                elif kind == "thumb_img":
                    r = QImageReader(path)
                    r.setAutoTransform(True)
                    r.setScaledSize(QSize(200, 200))
                    img = r.read()
                    if not img.isNull():
                        self.thumbed.emit(path, page, img)
                elif kind == "thumb_pdf":
                    doc = fitz.open(path)
                    pg = doc[page]
                    z = 200.0 / max(1.0, pg.rect.width)
                    pix = pg.get_pixmap(matrix=fitz.Matrix(z, z))
                    img = QImage.fromData(pix.tobytes("png"))
                    doc.close()
                    if not img.isNull():
                        self.thumbed.emit(path, page, img)
            except Exception:
                pass
