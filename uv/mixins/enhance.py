import os

from PyQt6.QtCore import Qt, QBuffer, QIODevice, QStandardPaths
from PyQt6.QtGui import QPixmap, QPainter, QColor
from PyQt6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLineEdit, QListWidget,
                             QPushButton, QInputDialog, QMessageBox, QLabel)

from core.bookmarks import Bookmarks
from core.diskcache import DiskCache
from core import transforms, pdfdoc


def _app_dir():
    base = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppDataLocation)
    os.makedirs(base, exist_ok=True)
    return base


class EnhanceMixin:
    # --- ленивые сервисы ---
    @property
    def bookmarks(self):
        if not hasattr(self, "_bm"):
            self._bm = Bookmarks(os.path.join(_app_dir(), "bookmarks.json"))
        return self._bm

    @property
    def diskcache(self):
        if not hasattr(self, "_dc"):
            self._dc = DiskCache(os.path.join(_app_dir(), "pages"), max_mb=256)
        return self._dc

    # --- флаги ---
    def _flag(self, name):
        return getattr(self, name, False)

    def toggle_spread(self, checked=None):
        self.spread_on = not self._flag("spread_on") if checked is None else bool(checked)
        self.show_current()

    def toggle_invert(self, checked=None):
        self.invert_on = not self._flag("invert_on") if checked is None else bool(checked)
        self.apply_view()

    def toggle_autocrop(self, checked=None):
        self.autocrop_on = not self._flag("autocrop_on") if checked is None else bool(checked)
        self.apply_view()

    # --- конвейер ---
    def _compose_raw(self, item):
        pm = self._image_for(item)
        if self._flag("spread_on") and item["type"] in ("pdf", "cbz"):
            nxt = self.idx + 1
            if nxt < len(self.items) and self.items[nxt]["path"] == item["path"]:
                b = self._image_for(self.items[nxt])
                h = max(pm.height(), b.height())
                a1 = pm.scaledToHeight(h, Qt.TransformationMode.SmoothTransformation)
                b1 = b.scaledToHeight(h, Qt.TransformationMode.SmoothTransformation)
                canvas = QPixmap(a1.width() + b1.width() + 10, h)
                canvas.fill(QColor(18, 19, 25))
                p = QPainter(canvas)
                p.drawPixmap(0, 0, a1)
                p.drawPixmap(a1.width() + 10, 0, b1)
                p.end()
                pm = canvas
        return pm

    def _post_transform(self, pm):
        if self._flag("invert_on"):
            img = pm.toImage()
            img.invertPixels()
            pm = QPixmap.fromImage(img)
        if self._flag("autocrop_on"):
            buf = QBuffer()
            buf.open(QIODevice.OpenModeFlag.WriteOnly)
            pm.save(buf, "PNG")
            data = bytes(buf.data())
            buf.close()
            try:
                out, _ = transforms.autocrop(data, "png")
                cropped = QPixmap()
                if cropped.loadFromData(out):
                    pm = cropped
            except Exception:
                pass
        return pm

    # --- шаг на разворот ---
    def next_item(self, *a):
        super().next_item(*a)
        if self._flag("spread_on") and self.items:
            it = self.items[self.idx]
            if it["type"] in ("pdf", "cbz") and it["page"] % 2 == 1:
                super().next_item(*a)

    def prev_item(self, *a):
        super().prev_item(*a)
        if self._flag("spread_on") and self.items:
            it = self.items[self.idx]
            if it["type"] in ("pdf", "cbz") and it["page"] % 2 == 1:
                super().prev_item(*a)

    # --- закладки ---
    def bookmark_toggle(self, *a):
        if not self.items or not self.folder:
            return
        name = self.items[self.idx]["name"]
        on = self.bookmarks.toggle(self.folder, name)
        self.statusBar().showMessage(("★ Закладка: " if on else "☆ Снята: ") + name, 3000)

    def bookmarks_dialog(self, *a):
        if not self.folder:
            return
        names = self.bookmarks.items(self.folder)
        if not names:
            QMessageBox.information(self, "Закладки", "В этой папке закладок нет.")
            return
        dlg = QDialog(self)
        dlg.setWindowTitle("Закладки")
        dlg.resize(460, 420)
        v = QVBoxLayout(dlg)
        lst = QListWidget()
        lst.addItems(names)
        v.addWidget(lst)
        b = QPushButton("Перейти")
        v.addWidget(b)

        def go():
            row = lst.currentRow()
            if row < 0:
                return
            target = names[row]
            for i, it in enumerate(self.items):
                if it["name"] == target:
                    dlg.accept()
                    self.goto_index(i)
                    return

        b.clicked.connect(go)
        lst.itemDoubleClicked.connect(lambda *_: go())
        dlg.exec()

    # --- переход к странице ---
    def goto_dialog(self, *a):
        if not self.items:
            return
        it = self.items[self.idx]
        pages = [i for i, x in enumerate(self.items) if x["path"] == it["path"]]
        if len(pages) < 2:
            return
        n, ok = QInputDialog.getInt(self, "К странице",
                                    "Номер страницы (1–{}):".format(len(pages)),
                                    it["page"] + 1, 1, len(pages))
        if ok:
            self.goto_index(pages[n - 1])

    # --- поиск по тексту PDF ---
    def pdf_search_dialog(self, *a):
        if not self.items:
            return
        it = self.items[self.idx]
        if it["type"] != "pdf":
            QMessageBox.information(self, "Поиск в PDF", "Откройте PDF-документ.")
            return
        dlg = QDialog(self)
        dlg.setWindowTitle("Поиск по тексту PDF")
        dlg.resize(560, 460)
        v = QVBoxLayout(dlg)
        ed = QLineEdit()
        ed.setPlaceholderText("Текст для поиска…")
        v.addWidget(ed)
        info = QLabel("")
        v.addWidget(info)
        lst = QListWidget()
        v.addWidget(lst)
        hits = []

        def run():
            hits.clear()
            lst.clear()
            q = ed.text().strip()
            if len(q) < 2:
                return
            try:
                hits.extend(pdfdoc.search(it["path"], q))
            except Exception as e:
                info.setText("Ошибка: {}".format(e))
                return
            info.setText("Найдено страниц: {}".format(len(hits)))
            for page, snippet in hits:
                lst.addItem("стр. {} — {}".format(page + 1, snippet))

        ed.returnPressed.connect(run)
        lst.itemDoubleClicked.connect(lambda *_: jump())

        def jump():
            row = lst.currentRow()
            if 0 <= row < len(hits):
                target = hits[row][0]
                for i, x in enumerate(self.items):
                    if x["path"] == it["path"] and x["page"] == target:
                        dlg.accept()
                        self.goto_index(i)
                        return

        b = QPushButton("Перейти")
        b.clicked.connect(jump)
        v.addWidget(b)
        dlg.exec()

    # --- оглавление ---
    def toc_dialog(self, *a):
        if not self.items:
            return
        it = self.items[self.idx]
        if it["type"] != "pdf":
            return
        try:
            entries = pdfdoc.toc(it["path"])
        except Exception:
            entries = []
        if not entries:
            QMessageBox.information(self, "Оглавление", "В документе нет оглавления.")
            return
        dlg = QDialog(self)
        dlg.setWindowTitle("Оглавление")
        dlg.resize(520, 520)
        v = QVBoxLayout(dlg)
        lst = QListWidget()
        for lvl, title, page in entries:
            lst.addItem("  " * max(0, lvl - 1) + title + "  ·  стр. {}".format(page + 1))
        v.addWidget(lst)
        b = QPushButton("Перейти")
        v.addWidget(b)

        def go():
            row = lst.currentRow()
            if 0 <= row < len(entries):
                target = entries[row][2]
                for i, x in enumerate(self.items):
                    if x["path"] == it["path"] and x["page"] == target:
                        dlg.accept()
                        self.goto_index(i)
                        return

        b.clicked.connect(go)
        lst.itemDoubleClicked.connect(lambda *_: go())
        dlg.exec()
