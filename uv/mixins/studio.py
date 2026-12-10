"""A/B-сравнение, мини-карта, светлая тема, плавные переходы,
сборка PDF из изображений, пакетная конвертация."""
import io
import os

from PyQt6.QtCore import Qt, QPropertyAnimation, QRect
from PyQt6.QtGui import QPixmap, QImage, QPainter, QColor, QPen, QFont
from PyQt6.QtWidgets import (QDialog, QVBoxLayout, QFormLayout, QComboBox, QSpinBox,
                             QPushButton, QDialogButtonBox, QFileDialog, QProgressDialog,
                             QMessageBox, QApplication, QWidget, QGraphicsOpacityEffect)


class _MiniMap(QWidget):
    def __init__(self, win):
        super().__init__(win.scroll.viewport())
        self.win = win
        self.setFixedSize(172, 120)
        self.setStyleSheet("background: rgba(18,19,25,205); border:1px solid #22d3ee; border-radius:8px;")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.hide()

    def _geom(self):
        w = self.win
        base = w._base
        disp = w.label.pixmap()
        if base is None or disp is None or disp.isNull() or base.width() == 0:
            return None
        s = min((self.width() - 12) / base.width(), (self.height() - 12) / base.height())
        dw, dh = base.width() * s, base.height() * s
        ox, oy = (self.width() - dw) / 2, (self.height() - dh) / 2
        return s, ox, oy, dw, dh

    def paintEvent(self, _e):
        w = self.win
        g = self._geom()
        p = QPainter(self)
        if not g:
            p.end()
            return
        s, ox, oy, dw, dh = g
        p.drawPixmap(int(ox), int(oy),
                     w._base.scaled(int(dw), int(dh), Qt.AspectRatioMode.KeepAspectRatio,
                                    Qt.TransformationMode.SmoothTransformation))
        disp = w.label.pixmap()
        k = w._base.width() / max(1, disp.width())
        vx = w.scroll.horizontalScrollBar().value() * k
        vy = w.scroll.verticalScrollBar().value() * k
        vw = w.scroll.viewport().width() * k
        vh = w.scroll.viewport().height() * k
        p.setPen(QPen(QColor(240, 70, 140), 2))
        p.setBrush(QColor(240, 70, 140, 45))
        p.drawRect(QRect(int(ox + vx * s), int(oy + vy * s),
                         max(3, int(vw * s)), max(3, int(vh * s))))
        p.end()

    def mousePressEvent(self, e):
        w = self.win
        g = self._geom()
        if not g:
            return
        s, ox, oy, _dw, _dh = g
        disp = w.label.pixmap()
        k = w._base.width() / max(1, disp.width())
        bx = (e.position().x() - ox) / s * k
        by = (e.position().y() - oy) / s * k
        w.scroll.horizontalScrollBar().setValue(int(bx - w.scroll.viewport().width() / 2))
        w.scroll.verticalScrollBar().setValue(int(by - w.scroll.viewport().height() / 2))


class _ConvertDialog(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle("Пакетная конвертация")
        self.resize(340, 190)
        f = QFormLayout(self)
        self.fmt = QComboBox(); self.fmt.addItems(["JPEG", "PNG", "WebP", "TIFF", "BMP"])
        self.maxw = QSpinBox(); self.maxw.setRange(0, 12000); self.maxw.setValue(0)
        self.maxw.setSpecialValueText("без изменения")
        self.q = QSpinBox(); self.q.setRange(1, 100); self.q.setValue(92)
        f.addRow("Формат", self.fmt)
        f.addRow("Макс. ширина", self.maxw)
        f.addRow("Качество", self.q)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok |
                              QDialogButtonBox.StandardButton.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        f.addRow(bb)


class StudioMixin:
    # ---------- плавный переход ----------
    def show_current(self):
        super().show_current()
        if getattr(self, "fade_on", False) and not getattr(self, "_movie", None):
            eff = self.label.graphicsEffect()
            if eff is None:
                eff = QGraphicsOpacityEffect(self.label)
                self.label.setGraphicsEffect(eff)
            self._fade_anim = QPropertyAnimation(eff, b"opacity", self)
            self._fade_anim.setDuration(240)
            self._fade_anim.setStartValue(0.12)
            self._fade_anim.setEndValue(1.0)
            self._fade_anim.start()

    def toggle_fade(self, checked=None):
        self.fade_on = not getattr(self, "fade_on", False) if checked is None else bool(checked)
        if not self.fade_on and self.label.graphicsEffect():
            self.label.setGraphicsEffect(None)
        self.statusBar().showMessage(
            "Плавные переходы: " + ("вкл" if self.fade_on else "выкл"), 3000)

    # ---------- светлая тема ----------
    def toggle_theme(self, checked=None):
        from uv.theme import STYLE, LIGHT
        light = not getattr(self, "light_on", False) if checked is None else bool(checked)
        self.light_on = light
        self.setStyleSheet(LIGHT if light else STYLE)
        self.settings.setValue("light", "1" if light else "0")
        if hasattr(self, "_mini"):
            self._mini.setStyleSheet(
                "background: rgba(255,253,248,225); border:1px solid #0f7d8c; border-radius:8px;"
                if light else
                "background: rgba(18,19,25,205); border:1px solid #22d3ee; border-radius:8px;")

    # ---------- мини-карта ----------
    def toggle_minimap(self, checked=None):
        self.minimap_on = not getattr(self, "minimap_on", False) if checked is None else bool(checked)
        self._after_view()

    def _after_view(self):
        if not hasattr(self, "_mini"):
            self._mini = _MiniMap(self)
            self.scroll.horizontalScrollBar().valueChanged.connect(lambda *_: self._mini.update())
            self.scroll.verticalScrollBar().valueChanged.connect(lambda *_: self._mini.update())
        vp = self.scroll.viewport()
        self._mini.move(max(6, vp.width() - 184), max(6, vp.height() - 132))
        vis = getattr(self, "minimap_on", False) and self.zoom is not None and self._base is not None
        self._mini.setVisible(bool(vis))
        if vis:
            self._mini.raise_()
            self._mini.update()

    # ---------- A/B сравнение ----------
    def _snapshot(self):
        return dict(idx=self.idx, zoom=self.zoom, fit=self.fit_mode, rot=self.rotation,
                    h=self.scroll.horizontalScrollBar().value(),
                    v=self.scroll.verticalScrollBar().value())

    def _restore(self, s):
        self.idx = s["idx"]
        self._raw = self._image_for(self.items[self.idx])
        self.zoom, self.fit_mode, self.rotation = s["zoom"], s["fit"], s["rot"]
        self.apply_view()
        self.scroll.horizontalScrollBar().setValue(s["h"])
        self.scroll.verticalScrollBar().setValue(s["v"])
        self._sync_strip()

    def ab_pin(self, *a):
        if not self.items:
            return
        self._ab = self._snapshot()
        self._ab_showing = False
        self.statusBar().showMessage("A/B: кадр A закреплён — Tab переключает", 4000)

    def ab_toggle(self, *a):
        if not getattr(self, "_ab", None) or not self.items:
            self.statusBar().showMessage("A/B: сначала закрепите кадр A (Ctrl+Tab)", 4000)
            return
        if getattr(self, "_ab_showing", False):
            self._restore(self._ab_b)
            self._ab_showing = False
        else:
            self._ab_b = self._snapshot()
            self._restore(self._ab)
            self._ab_showing = True
        self.statusBar().showMessage(
            "A/B: показан " + ("A (закреплённый)" if self._ab_showing else "B (текущий)"), 2500)

    # ---------- сборка PDF ----------
    def build_pdf(self, *a):
        import fitz
        items = [x for x in self.items if x["type"] in ("img", "cbz")]
        if not items:
            QMessageBox.information(self, "Сборка PDF", "В списке нет изображений.")
            return
        out, _ = QFileDialog.getSaveFileName(
            self, "Собрать PDF", os.path.join(self.folder or "", "album.pdf"), "PDF (*.pdf)")
        if not out:
            return
        dlg = QProgressDialog("Сборка PDF…", "Отмена", 0, len(items), self)
        dlg.setWindowModality(Qt.WindowModality.WindowModal)
        doc = fitz.open()
        done = 0
        try:
            for i, it in enumerate(items):
                if dlg.wasCanceled():
                    break
                dlg.setValue(i)
                QApplication.processEvents()
                try:
                    if it["type"] == "cbz":
                        from core.archives import read_index
                        raw = read_index(it["path"], it["page"])
                        pix = fitz.Pixmap(raw)
                    else:
                        pm = self._image_for(it)
                        if pm.isNull():
                            continue
                        buf = io.BytesIO()
                        img = pm.toImage().convertToFormat(QImage.Format.Format_RGB888)
                        b = img.bits()
                        b.setsize(img.sizeInBytes())
                        raw = bytes(b)
                        from PIL import Image
                        im = Image.frombytes("RGB", (img.width(), img.height()), raw)
                        pb = io.BytesIO()
                        im.save(pb, "PNG")
                        pix = fitz.Pixmap(pb.getvalue())
                    if pix.n > 4:
                        pix = fitz.Pixmap(fitz.csRGB, pix)
                    page = doc.new_page(width=pix.width, height=pix.height)
                    page.insert_image(fitz.Rect(0, 0, pix.width, pix.height), pixmap=pix)
                    done += 1
                except Exception:
                    pass
            if done:
                doc.save(out, deflate=True)
        finally:
            doc.close()
            dlg.setValue(len(items))
        self.statusBar().showMessage(f"PDF собран: {done} стр. → {out}", 8000)

    # ---------- пакетная конвертация ----------
    def batch_convert(self, *a):
        from PIL import Image, ImageOps
        paths, seen = [], set()
        for x in self.items:
            p = x.get("path", "")
            if p and p not in seen and x["type"] in ("img", "cbz"):
                seen.add(p)
                paths.append(p)
        if not paths:
            return
        dlg = _ConvertDialog(self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        out = QFileDialog.getExistingDirectory(self, "Папка для результата")
        if not out:
            return
        fmt = dlg.fmt.currentText()
        ext = {"JPEG": ".jpg", "PNG": ".png", "WebP": ".webp",
               "TIFF": ".tiff", "BMP": ".bmp"}[fmt]
        mw, q = dlg.maxw.value(), dlg.q.value()
        pr = QProgressDialog("Конвертация…", "Отмена", 0, len(paths), self)
        pr.setWindowModality(Qt.WindowModality.WindowModal)
        done = 0
        for i, p in enumerate(paths):
            if pr.wasCanceled():
                break
            pr.setValue(i)
            QApplication.processEvents()
            try:
                with Image.open(p) as im:
                    im = ImageOps.exif_transpose(im)
                    if mw and im.width > mw:
                        im = im.resize((mw, max(1, int(im.height * mw / im.width))),
                                       Image.LANCZOS)
                    if fmt in ("JPEG", "BMP"):
                        im = im.convert("RGB")
                    name = os.path.splitext(os.path.basename(p))[0] + ext
                    dst = os.path.join(out, name)
                    if fmt in ("JPEG", "WebP"):
                        im.save(dst, fmt, quality=q)
                    else:
                        im.save(dst, fmt)
                    done += 1
            except Exception:
                pass
        pr.setValue(len(paths))
        QMessageBox.information(self, "Готово", f"Сконвертировано файлов: {done}\n{out}")
