import os

import fitz
from PyQt6.QtCore import Qt, QUrl
from PyQt6.QtGui import QPixmap, QImage, QImageReader, QDesktopServices
from PyQt6.QtWidgets import QApplication, QFileDialog, QMessageBox

from uv.config import IMG_EXTS
from uv.utils import natkey, send_to_trash, kind_full
from uv.widgets import ExportDialog
try:
    from core.archives import is_archive, count as cbz_count
except Exception:
    def is_archive(p):
        return False

    def cbz_count(p):
        return 0
from uv.imageload import load as load_qimage, page_count


class LibraryMixin:
    def open_folder_dialog(self, *a):
        folder = QFileDialog.getExistingDirectory(self, "Выберите папку", self.folder or "")
        if folder:
            self.load_folder(folder)

    def _filter_changed(self, i):
        self.filter_mode = ["all", "img", "pdf"][i]
        self.settings.setValue("filter", self.filter_mode)
        if self.folder:
            self.load_folder(self.folder)

    def _reload_folder(self):
        if not self.folder or not os.path.isdir(self.folder):
            return
        cur = self.items[self.idx]["name"] if self.items else ""
        self.load_folder(self.folder, select=cur)

    def load_folder(self, folder, select=None):
        self._stop_movie()
        if self.current_doc:
            self.current_doc.close()
            self.current_doc = None
        self.loader.clear()
        self.cache.clear()
        self.thumbs.clear()
        self.strip_by_key = {}
        self.folder = folder
        items = []
        try:
            names = sorted((f for f in os.listdir(folder)
                            if os.path.isfile(os.path.join(folder, f))), key=natkey)
        except Exception as e:
            QMessageBox.warning(self, "Ошибка", f"Не удалось открыть папку:\n{e}")
            return
        for f in names:
            ext = os.path.splitext(f)[1].lower()
            full = os.path.join(folder, f)
            is_img, is_pdf = ext in IMG_EXTS, ext == ".pdf"
            is_cbz = is_archive(full)
            if getattr(self, "rating_min", 0) and self.ratings.get(full) < self.rating_min:
                continue
            if self.filter_mode == "img" and not (is_img or is_cbz):
                continue
            if self.filter_mode == "pdf" and not is_pdf:
                continue
            if is_cbz:
                try:
                    for p in range(cbz_count(full)):
                        items.append({"type": "cbz", "path": full, "page": p,
                                      "name": f"{f} [{p + 1}]"})
                except Exception as e:
                    print(f"CBZ error {f}: {e}")
            elif is_img:
                n = page_count(full)
                if n > 1:
                    for p in range(n):
                        items.append({"type": "img", "path": full, "page": p,
                                      "name": f"{f} [{p + 1}]"})
                else:
                    items.append({"type": "img", "path": full, "page": 0, "name": f})
            elif is_pdf:
                try:
                    doc = fitz.open(full)
                    for p in range(len(doc)):
                        items.append({"type": "pdf", "path": full, "page": p,
                                      "name": f"{f} [стр. {p + 1}]"})
                    doc.close()
                except Exception as e:
                    print(f"PDF error {f}: {e}")
        if not items:
            mode = {"all": "Все файлы", "img": "Изображения", "pdf": "PDF"}.get(self.filter_mode, "?")
            QMessageBox.information(
                self, "Пусто",
                "В папке нет подходящих файлов.\n\n"
                f"Активный фильтр: «{mode}».\n"
                "Если в папке есть PDF или картинки — переключите фильтр на «Все файлы».")
            self.items = []
            self.stack.setCurrentIndex(0)
            return
        self.items = items
        self.idx = 0
        target = select or self.settings.value(f"pos/{folder}", "")
        for i, it in enumerate(items):
            if it["name"] == target:
                self.idx = i
                break
        self.settings.setValue("last_folder", folder)
        self._push_recent(folder)
        if self.watch_chk.isChecked():
            for d in list(self.watcher.directories()):
                self.watcher.removePath(d)
            self.watcher.addPath(folder)
        self.stack.setCurrentIndex(1)
        self._build_strip()
        self.search_changed(self.view.search.text())
        self.show_current()

    def _image_for(self, item):
        if item["type"] == "mem":
            return item["pix"]
        if getattr(self, "hq_on", False):
            return self._render_hq(item)
        key = (item["path"], item["page"])
        if key in self.cache:
            self.cache.move_to_end(key)
            return QPixmap.fromImage(self.cache[key])
        if item["type"] == "cbz":
            from core.archives import read_index
            data = read_index(item["path"], item["page"])
            img = QImage.fromData(data)
            self._store(key, img)
            return QPixmap.fromImage(img)
        if item["type"] == "img":
            img = load_qimage(item["path"], item.get("page", 0))
            if img.isNull():
                self.statusBar().showMessage("Не удалось прочитать: " + item["name"], 8000)
                return QPixmap()
        else:
            if not self.current_doc or self.current_doc.name != item["path"]:
                if self.current_doc:
                    self.current_doc.close()
                self.current_doc = fitz.open(item["path"])
            pix = self.current_doc[item["page"]].get_pixmap(dpi=150)
            img = QImage.fromData(pix.tobytes("png"))
        self._store(key, img)
        return QPixmap.fromImage(img)

    def _store(self, key, img):
        self.cache[key] = img
        self.cache.move_to_end(key)
        while len(self.cache) > 10:
            self.cache.popitem(last=False)

    def _on_loaded(self, path, page, img):
        self._store((path, page), img)

    def _preload(self):
        if not self.preload.isChecked() or not self.items:
            return
        tasks = []
        for d in (1, -1, 2, -2):
            j = self.idx + d
            if 0 <= j < len(self.items):
                it = self.items[j]
                if it["type"] == "mem":
                    continue
                if (it["path"], it["page"]) not in self.cache:
                    tasks.append((kind_full(it), it["path"], it["page"]))
        if tasks:
            self.loader.submit(tasks)

    def _push_recent(self, folder):
        rec = self.settings.value("recent", []) or []
        if not isinstance(rec, list):
            rec = []
        if folder in rec:
            rec.remove(folder)
        rec.insert(0, folder)
        self.settings.setValue("recent", rec[:8])
        self._rebuild_recent_menu()
        self._rebuild_recent_buttons()

    def _rebuild_recent_menu(self):
        self.recent_menu.clear()
        for f in (self.settings.value("recent", []) or [])[:8]:
            a = self.recent_menu.addAction(f)
            a.triggered.connect(lambda _=False, p=f: self.load_folder(p))

    def _rebuild_recent_buttons(self):
        from PyQt6.QtWidgets import QPushButton
        while self.recent_box.count():
            it = self.recent_box.takeAt(0)
            w = it.widget()
            if w:
                w.deleteLater()
        for f in (self.settings.value("recent", []) or [])[:4]:
            b = QPushButton("↺  " + os.path.basename(f.rstrip("/")))
            b.setObjectName("ghost")
            b.setFixedWidth(300)
            b.setToolTip(f)
            b.clicked.connect(lambda _=False, p=f: self.load_folder(p))
            self.recent_box.addWidget(b, alignment=Qt.AlignmentFlag.AlignCenter)

    def export_frame(self, *a):
        if self._base is None:
            return
        dlg = ExportDialog(self)
        if dlg.exec() != QDialog_Accepted():
            return
        fmt = dlg.fmt.currentText()
        ext = {"PNG": ".png", "JPEG": ".jpg", "WebP": ".webp", "BMP": ".bmp"}[fmt]
        it = self.items[self.idx]
        stem = os.path.splitext(it["name"])[0].replace("[", "").replace("]", "")
        path, _ = QFileDialog.getSaveFileName(self, "Сохранить кадр",
                                              os.path.join(self.folder or "", stem + ext),
                                              f"{fmt} (*{ext})")
        if not path:
            return
        pm = self._base
        mw = dlg.maxw.value()
        if mw and pm.width() > mw:
            pm = pm.scaledToWidth(mw, Qt.TransformationMode.SmoothTransformation)
        ok = pm.save(path, fmt, dlg.quality.value())
        self.statusBar().showMessage("Сохранено: " + path if ok else "Ошибка сохранения", 5000)

    def paste_clipboard(self, *a):
        img = QApplication.clipboard().image()
        if img.isNull():
            self.statusBar().showMessage("В буфере нет изображения", 3000)
            return
        self._stop_slide()
        self.items = [{"type": "mem", "pix": QPixmap.fromImage(img),
                       "path": "", "page": 0, "name": "Буфер обмена"}]
        self.idx = 0
        self.folder = None
        self.stack.setCurrentIndex(1)
        self._build_strip()
        self.show_current()

    def trash_current(self, *a):
        if not self.items:
            return
        it = self.items[self.idx]
        if it["type"] == "mem":
            return
        if QMessageBox.question(self, "В корзину",
                                f"Переместить в корзину?\n\n{os.path.basename(it['path'])}",
                                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
                                ) != QMessageBox.StandardButton.Yes:
            return
        if not send_to_trash(it["path"]):
            QMessageBox.warning(self, "Ошибка", "Не удалось переместить файл в корзину.")
            return
        path = it["path"]
        self._stop_slide()
        if self.current_doc and self.current_doc.name == path:
            self.current_doc.close()
            self.current_doc = None
        self.items = [x for x in self.items if x["path"] != path]
        for k in list(self.cache):
            if k[0] == path:
                del self.cache[k]
        for k in list(self.thumbs):
            if k[0] == path:
                del self.thumbs[k]
        self.statusBar().showMessage(f"В корзине: {os.path.basename(path)}", 5000)
        if not self.items:
            self._raw = self._base = None
            self.label.clear()
            self.view.strip.hide()
            self.stack.setCurrentIndex(0)
            return
        self.idx = min(self.idx, len(self.items) - 1)
        self._build_strip()
        self.search_changed(self.view.search.text())
        self.show_current()


def QDialog_Accepted():
    from PyQt6.QtWidgets import QDialog
    return QDialog.DialogCode.Accepted
