from PyQt6.QtCore import QSize
from PyQt6.QtGui import QIcon, QPixmap
from PyQt6.QtWidgets import QPushButton

from uv.config import STRIP_MAX
from uv.theme import THUMB_CSS


class StripMixin:
    def _build_strip(self):
        lay = self.view.strip_lay
        while lay.count():
            it = lay.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        self.strip_by_key = {}
        self.strip_items = []
        if len(self.items) > STRIP_MAX or not self.thumbs_chk.isChecked():
            self.view.strip.hide()
            return
        w = self.thumb_size.value()
        self.view.strip.setFixedHeight(w + 34)
        for i, it in enumerate(self.items):
            b = QPushButton(str(it["page"] + 1) if it["type"] == "pdf" else str(i + 1))
            b.setStyleSheet(THUMB_CSS)
            b.setCheckable(True)
            b.setFixedSize(w, w)
            b.setIconSize(QSize(w - 8, w - 8))
            b.clicked.connect(lambda _=False, g=i: self.goto_index(g))
            lay.addWidget(b)
            self.strip_by_key[(it["path"], it["page"])] = b
            self.strip_items.append((i, b))
        lay.addStretch(1)
        self.view.strip.show()
        self._request_strip_window()

    def _request_strip_window(self):
        if not self.thumbs_chk.isChecked():
            return
        tasks = []
        for d in range(-12, 13):
            j = self.idx + d
            if 0 <= j < len(self.items):
                it = self.items[j]
                if it["type"] == "mem":
                    continue
                k = (it["path"], it["page"])
                if k not in self.thumbs:
                    tasks.append(("thumb_img" if it["type"] == "img" else "thumb_pdf",
                                  it["path"], it["page"]))
        if tasks:
            self.loader.submit(tasks)

    def _sync_strip(self):
        if not self.thumbs_chk.isChecked() or not self.strip_items:
            return
        it = self.items[self.idx]
        w = self.thumb_size.value()
        for i, b in self.strip_items:
            b.setChecked(i == self.idx)
            b.setFixedSize(w, w)
            b.setIconSize(QSize(w - 8, w - 8))
            cur = self.items[i]
            img = self.thumbs.get((cur["path"], cur["page"]))
            if img is not None:
                b.setIcon(QIcon(QPixmap.fromImage(img)))
        b = self.strip_by_key.get((it["path"], it["page"]))
        if b:
            self.view.strip.ensureWidgetVisible(b, 60, 0)

    def _on_thumb(self, path, page, img):
        self.thumbs[(path, page)] = img
        b = self.strip_by_key.get((path, page))
        if b:
            w = self.thumb_size.value()
            b.setIcon(QIcon(QPixmap.fromImage(img)))
            b.setIconSize(QSize(w - 8, w - 8))

    def _strip_toggled(self, *a):
        self.settings.setValue("thumbs", "1" if self.thumbs_chk.isChecked() else "0")
        if self.items:
            self._build_strip()
        self._sync_strip()

    def _thumb_resized(self, *a):
        self.settings.setValue("thumb_size", self.thumb_size.value())
        if self.strip_items:
            w = self.thumb_size.value()
            self.view.strip.setFixedHeight(w + 34)
            for _, b in self.strip_items:
                b.setFixedSize(w, w)
                b.setIconSize(QSize(w - 8, w - 8))
