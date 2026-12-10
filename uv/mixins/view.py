import os

from PyQt6.QtCore import Qt, QSize
from PyQt6.QtGui import QTransform, QMovie

from uv.config import BACKGROUNDS, ANIM_EXTS


class ViewMixin:
    def _stop_movie(self):
        if self._movie:
            self._movie.stop()
            self._movie = None
            self.label.setMovie(None)

    def show_current(self):
        self.rotation = 0
        self.zoom = None
        self.fit_mode = "contain"
        self.flip_h = self.flip_v = False
        self.fh_btn.setChecked(False)
        self.fv_btn.setChecked(False)
        if not self.items:
            return
        self._stop_movie()
        item = self.items[self.idx]
        ext = os.path.splitext(item.get("path", ""))[1].lower()
        if item["type"] == "img" and ext in ANIM_EXTS:
            movie = QMovie(item["path"])
            if movie.isValid() and movie.frameCount() != 1:
                self._movie = movie
                self.label.setMovie(movie)
                vp = self.scroll.viewport().size()
                fr = movie.frameRect()
                sc = min(vp.width() / max(1, fr.width()), vp.height() / max(1, fr.height()))
                movie.setScaledSize(QSize(int(fr.width() * sc), int(fr.height() * sc)))
                movie.start()
                self.view.btn_prev.setEnabled(self.idx > 0)
                self.view.btn_next.setEnabled(self.idx < len(self.items) - 1)
                self.statusBar().showMessage(
                    f"{self.idx + 1} / {len(self.items)}    {item['name']}  (анимация)")
                self.info_name.setText(item["name"])
                self.info_meta.setText("анимированное изображение")
                self._sync_strip()
                self._preload()
                if self.folder:
                    self.settings.setValue(f"pos/{self.folder}", item["name"])
                return
        self._raw = self._compose_raw(item)
        self.apply_view()
        self._preload()
        self._sync_strip()
        if self.folder:
            self.settings.setValue(f"pos/{self.folder}", item["name"])

    def apply_view(self):
        if self._raw is None or self._movie:
            return
        pm = self._raw
        tr = QTransform()
        if self.rotation:
            tr.rotate(self.rotation)
        if self.flip_h:
            tr.scale(-1, 1)
        if self.flip_v:
            tr.scale(1, -1)
        if not tr.isIdentity():
            pm = pm.transformed(tr, Qt.TransformationMode.SmoothTransformation)
        pm = self._post_transform(pm)
        self._base = pm
        mode = (Qt.TransformationMode.SmoothTransformation if self.smooth.isChecked()
                else Qt.TransformationMode.FastTransformation)
        vp = self.scroll.viewport().size()
        if self.zoom is None:
            self.scroll.setWidgetResizable(True)
            if self.fit_mode == "width":
                w = vp.width()
                h = max(1, int(w * pm.height() / max(1, pm.width())))
                scaled = pm.scaled(w, h, Qt.AspectRatioMode.KeepAspectRatio, mode)
            elif self.fit_mode == "height":
                h = vp.height()
                w = max(1, int(h * pm.width() / max(1, pm.height())))
                scaled = pm.scaled(w, h, Qt.AspectRatioMode.KeepAspectRatio, mode)
            else:
                scaled = pm.scaled(vp, Qt.AspectRatioMode.KeepAspectRatio, mode)
            pct = scaled.width() / max(1, pm.width()) * 100
            ztext = {"contain": "вписано", "width": "по ширине",
                     "height": "по высоте"}[self.fit_mode]
        else:
            self.scroll.setWidgetResizable(False)
            scaled = pm.scaled(max(1, int(pm.width() * self.zoom)),
                               max(1, int(pm.height() * self.zoom)),
                               Qt.AspectRatioMode.KeepAspectRatio, mode)
            pct = self.zoom * 100
            ztext = f"{int(pct)}%"
        self.label.setPixmap(scaled)
        self.label.resize(scaled.size())
        self._sync = True
        self.z_slider.setValue(max(5, min(1200, int(pct))))
        self.z_value.setText(ztext)
        self.rot_box.setCurrentIndex(self.rotation // 90)
        self._sync = False
        self.view.btn_prev.setEnabled(self.idx > 0)
        self.view.btn_next.setEnabled(self.idx < len(self.items) - 1)
        self.scroll.viewport().setCursor(
            Qt.CursorShape.OpenHandCursor if self.zoom is not None else Qt.CursorShape.ArrowCursor)
        it = self.items[self.idx]
        self.setWindowTitle(f"{it['name']} — Universal Viewer")
        doc = [x for x in self.items if x["path"] == it["path"]]
        pct = int((it["page"] + 1) * 100 / max(1, len(doc))) if len(doc) > 1 else 100
        self.statusBar().showMessage(
            f"{self.idx + 1} / {len(self.items)}    {it['name']}    ·    прочитано {pct}%")
        self.status_info.setText(f"{ztext}  ·  {pm.width()}×{pm.height()} px ")
        self.info_name.setText(it["name"])
        try:
            size = os.path.getsize(it["path"]) / 1024
            meta = f"{size:,.0f} КБ · {pm.width()}×{pm.height()} px"
        except Exception:
            meta = f"{pm.width()}×{pm.height()} px"
        if it["type"] == "pdf":
            total = sum(1 for x in self.items if x["path"] == it["path"])
            meta += f" · страница {it['page'] + 1} из {total}"
        self.info_meta.setText(meta)
        self._arrows_toggled()
        self._after_view()

    def _clamp(self, z):
        return max(0.05, min(12.0, z))

    def zoom_step(self, factor):
        if self._base is None or self._movie:
            return
        vp = self.scroll.viewport().size()
        base = self.zoom if self.zoom is not None else min(
            vp.width() / max(1, self._base.width()), vp.height() / max(1, self._base.height()))
        self.zoom = self._clamp(base * factor)
        self.fit_mode = "manual"
        self.fit_box.setCurrentIndex(3)
        self.apply_view()

    def zoom_at(self, factor, anchor):
        if self._base is None or self._movie:
            return
        cur = self.label.pixmap().size() if self.label.pixmap() else self._base.size()
        hx = self.scroll.horizontalScrollBar().value()
        vy = self.scroll.verticalScrollBar().value()
        ix = (hx + anchor.x()) / max(1, cur.width())
        iy = (vy + anchor.y()) / max(1, cur.height())
        self.zoom_step(factor)
        new = self.label.pixmap().size()
        self.scroll.horizontalScrollBar().setValue(int(ix * new.width() - anchor.x()))
        self.scroll.verticalScrollBar().setValue(int(iy * new.height() - anchor.y()))

    def _zoom_slider(self, v):
        if self._sync or self._base is None or self._movie:
            return
        self.zoom = self._clamp(v / 100.0)
        self.fit_mode = "manual"
        self.fit_box.setCurrentIndex(3)
        self.apply_view()

    def _fit_changed(self, i):
        if self._sync:
            return
        self.fit_mode = ["contain", "width", "height", "manual"][i]
        if self.fit_mode != "manual":
            self.zoom = None
        self.apply_view()

    def _rot_changed(self, i):
        if self._sync:
            return
        self.rotation = i * 90
        self.apply_view()

    def _flip_changed(self, *a):
        self.flip_h = self.fh_btn.isChecked()
        self.flip_v = self.fv_btn.isChecked()
        self.apply_view()

    def _bg_changed(self, name):
        self.label.setStyleSheet(f"background:{BACKGROUNDS.get(name, '#121319')};")
        self.settings.setValue("bg", name)

    def fit_view(self, *a):
        self.zoom = None
        self.fit_mode = "contain"
        self.fit_box.setCurrentIndex(0)
        self.apply_view()

    def actual_size(self, *a):
        self.zoom = 1.0
        self.fit_mode = "manual"
        self.fit_box.setCurrentIndex(3)
        self.apply_view()

    def rotate_view(self, *a):
        self.rotation = (self.rotation + 90) % 360
        self.apply_view()

    def reset_view(self, *a):
        self.rotation = 0
        self.zoom = None
        self.fit_mode = "contain"
        self.flip_h = self.flip_v = False
        self.fh_btn.setChecked(False)
        self.fv_btn.setChecked(False)
        self.fit_box.setCurrentIndex(0)
        self.scroll.horizontalScrollBar().setValue(0)
        self.scroll.verticalScrollBar().setValue(0)
        self.apply_view()

    def toggle_panel(self, *a):
        vis = self.panel.isVisible()
        self.panel.setVisible(not vis)
        self.panel_action.setChecked(not vis)
        self.settings.setValue("panel", "0" if vis else "1")
