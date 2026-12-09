"""EXIF, гистограмма, лупа, пипетка, сетка, текст PDF."""
import io
import os

from PyQt6.QtCore import Qt, QBuffer, QIODevice, QUrl
from PyQt6.QtGui import (QPainter, QColor, QPainterPath, QDesktopServices, QPixmap)
from PyQt6.QtWidgets import (QDialog, QVBoxLayout, QLabel, QWidget, QListWidget,
                             QPushButton, QLineEdit, QMessageBox, QApplication)


class _Hist(QWidget):
    def __init__(self, counts):
        super().__init__()
        self.counts = counts
        self.setMinimumSize(420, 220)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(18, 19, 25))
        w, h = self.width(), self.height()
        mx = max(1, max(max(c) for c in self.counts))
        base = [QColor(240, 70, 70), QColor(60, 220, 120), QColor(80, 140, 255)]
        for ch, c in enumerate(self.counts):
            path = QPainterPath()
            path.moveTo(0, h)
            for i, v in enumerate(c):
                path.lineTo(i * w / 255.0, h - v * h / mx)
            path.lineTo(w, h)
            path.closeSubpath()
            col = QColor(base[ch])
            col.setAlpha(95)
            p.fillPath(path, col)
        p.end()


class _Grid(QWidget):
    def paintEvent(self, _e):
        p = QPainter(self)
        p.setPen(QColor(34, 211, 238, 130))
        w, h = self.width(), self.height()
        for i in (1, 2):
            p.drawLine(int(w * i / 3), 0, int(w * i / 3), h)
            p.drawLine(0, int(h * i / 3), w, int(h * i / 3))
        p.end()


class InspectMixin:
    # ---------- лупа и пипетка ----------
    def _ensure_overlay(self):
        vp = self.scroll.viewport()
        if not hasattr(self, "_loupe"):
            self._loupe = QLabel(vp)
            self._loupe.setFixedSize(190, 190)
            self._loupe.setStyleSheet(
                "border:2px solid #22d3ee; border-radius:8px; background:#121319;")
            self._loupe.hide()
            self._grid = _Grid(vp)
            self._grid.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            self._grid.hide()
        if hasattr(self, "_grid"):
            self._grid.setGeometry(vp.rect())

    def _probe(self, pos, modifiers):
        self._ensure_overlay()
        pm = self.label.pixmap()
        if pm is None or pm.isNull():
            self._loupe.hide()
            return
        x = self.scroll.horizontalScrollBar().value() + pos.x()
        y = self.scroll.verticalScrollBar().value() + pos.y()
        if not (0 <= x < pm.width() and 0 <= y < pm.height()):
            self._loupe.hide()
            return
        img = pm.toImage()
        c = img.pixelColor(int(x), int(y))
        self.status_info.setText(
            f"{self.status_info.text().split('  ·  RGB')[0]}  ·  RGB {c.red()},{c.green()},{c.blue()}"
            f"  ·  {int(x)},{int(y)}")
        if modifiers & Qt.KeyboardModifier.AltModifier:
            r = 32
            crop = pm.copy(max(0, int(x) - r), max(0, int(y) - r), r * 2, r * 2)
            self._loupe.setPixmap(crop.scaled(186, 186,
                                              Qt.AspectRatioMode.KeepAspectRatio,
                                              Qt.TransformationMode.FastTransformation))
            vp = self.scroll.viewport()
            lx = min(vp.width() - 195, max(5, pos.x() + 24))
            ly = min(vp.height() - 195, max(5, pos.y() + 24))
            self._loupe.move(int(lx), int(ly))
            self._loupe.show()
            self._loupe.raise_()
        else:
            self._loupe.hide()

    def toggle_grid(self, checked=None):
        self._ensure_overlay()
        on = not self._grid.isVisible() if checked is None else bool(checked)
        self._grid.setGeometry(self.scroll.viewport().rect())
        self._grid.setVisible(on)
        if on:
            self._grid.raise_()

    # ---------- EXIF ----------
    def exif_dialog(self, *a):
        if not self.items:
            return
        it = self.items[self.idx]
        path = it.get("path", "")
        if not path or not os.path.isfile(path):
            return
        rows, gps = [], None
        try:
            from PIL import Image, ExifTags
            with Image.open(path) as im:
                rows.append(("Формат", im.format))
                rows.append(("Размер", f"{im.width}×{im.height}"))
                rows.append(("Режим", im.mode))
                ex = im.getexif()
                for k, v in ex.items():
                    rows.append((ExifTags.TAGS.get(k, str(k)), str(v)[:120]))
                for k, v in ex.get_ifd(0x8769).items():
                    rows.append((ExifTags.TAGS.get(k, str(k)), str(v)[:120]))
                g = ex.get_ifd(0x8825)
                if g:
                    gd = {ExifTags.GPSTAGS.get(k, k): v for k, v in g.items()}

                    def dec(v):
                        return float(v[0]) + float(v[1]) / 60 + float(v[2]) / 3600

                    if "GPSLatitude" in gd and "GPSLongitude" in gd:
                        lat = dec(gd["GPSLatitude"])
                        lon = dec(gd["GPSLongitude"])
                        if gd.get("GPSLatitudeRef") == "S":
                            lat = -lat
                        if gd.get("GPSLongitudeRef") == "W":
                            lon = -lon
                        gps = (lat, lon)
                        rows.append(("GPS", f"{lat:.6f}, {lon:.6f}"))
        except Exception as e:
            rows.append(("EXIF недоступен", str(e)))
        dlg = QDialog(self)
        dlg.setWindowTitle("Метаданные")
        dlg.resize(560, 560)
        v = QVBoxLayout(dlg)
        lst = QListWidget()
        for k, val in rows:
            lst.addItem(f"{k}: {val}")
        v.addWidget(lst)
        if gps:
            b = QPushButton("🗺 Показать на карте")
            b.clicked.connect(lambda: QDesktopServices.openUrl(
                QUrl(f"https://www.openstreetmap.org/?mlat={gps[0]}&mlon={gps[1]}#map=16/{gps[0]}/{gps[1]}")))
            v.addWidget(b)
        cp = QPushButton("Копировать всё")
        cp.clicked.connect(lambda: QApplication.clipboard().setText(
            "\n".join(f"{k}: {val}" for k, val in rows)))
        v.addWidget(cp)
        dlg.exec()

    # ---------- гистограмма ----------
    def histogram_dialog(self, *a):
        if self._base is None:
            return
        try:
            from PIL import Image
            buf = QBuffer()
            buf.open(QIODevice.OpenModeFlag.WriteOnly)
            self._base.save(buf, "PNG")
            data = bytes(buf.data())
            buf.close()
            im = Image.open(io.BytesIO(data)).convert("RGB").resize((256, 256))
            h = im.histogram()
            counts = [h[0:256], h[256:512], h[512:768]]
        except Exception as e:
            QMessageBox.warning(self, "Гистограмма", str(e))
            return
        dlg = QDialog(self)
        dlg.setWindowTitle("Гистограмма RGB")
        v = QVBoxLayout(dlg)
        v.addWidget(_Hist(counts))
        dlg.exec()

    # ---------- текст PDF ----------
    def copy_page_text(self, *a):
        if not self.items:
            return
        it = self.items[self.idx]
        if it["type"] != "pdf":
            QMessageBox.information(self, "Текст", "Откройте PDF.")
            return
        try:
            import fitz
            doc = fitz.open(it["path"])
            text = doc[it["page"]].get_text()
            doc.close()
        except Exception as e:
            QMessageBox.warning(self, "Текст", str(e))
            return
        QApplication.clipboard().setText(text)
        self.statusBar().showMessage(f"Скопировано символов: {len(text)}", 5000)

    def search_all_pdfs(self, *a):
        try:
            from core import pdfdoc
        except Exception:
            QMessageBox.warning(self, "Поиск", "Модуль core недоступен.")
            return
        paths, seen = [], set()
        for it in self.items:
            if it["type"] == "pdf" and it["path"] not in seen:
                seen.add(it["path"])
                paths.append(it["path"])
        if not paths:
            return
        dlg = QDialog(self)
        dlg.setWindowTitle("Поиск по всем PDF папки")
        dlg.resize(640, 520)
        v = QVBoxLayout(dlg)
        ed = QLineEdit()
        ed.setPlaceholderText("Текст…")
        v.addWidget(ed)
        info = QLabel(f"PDF в папке: {len(paths)}")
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
            for p in paths:
                try:
                    for page, snip in pdfdoc.search(p, q, limit=40):
                        hits.append((p, page, snip))
                        lst.addItem(f"{os.path.basename(p)} · стр.{page + 1} — {snip}")
                except Exception:
                    pass
            info.setText(f"Совпадений: {len(hits)}")

        def jump():
            r = lst.currentRow()
            if 0 <= r < len(hits):
                p, page, _ = hits[r]
                for i, x in enumerate(self.items):
                    if x["path"] == p and x["page"] == page:
                        dlg.accept()
                        self.goto_index(i)
                        return

        ed.returnPressed.connect(run)
        lst.itemDoubleClicked.connect(lambda *_: jump())
        b = QPushButton("Перейти")
        b.clicked.connect(jump)
        v.addWidget(b)
        dlg.exec()
