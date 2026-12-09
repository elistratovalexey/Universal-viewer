__version__ = "1.1.0"

import json
import os
import re
import sys
import urllib.request

import fitz  # PyMuPDF
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QTimer, QSettings, QUrl, QEvent
from PyQt6.QtGui import (QPixmap, QImageReader, QTransform, QDesktopServices,
                         QAction, QKeySequence)
from PyQt6.QtWidgets import (QApplication, QMainWindow, QLabel, QScrollArea,
                             QStatusBar, QFileDialog, QMessageBox, QToolBar)

GITHUB_REPO = "elistratovalexey/Universal-viewer"
API_URL = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"
IMG_EXTS = {'.jpg', '.jpeg', '.png', '.bmp', '.gif', '.webp'}


def natkey(s):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", s)]


def vtuple(v):
    nums = re.findall(r"\d+", v or "")
    t = tuple(int(x) for x in nums[:3])
    return t + (0,) * (3 - len(t))


def pick_asset(assets):
    if sys.platform.startswith("win"):
        suf = ".exe"
    elif sys.platform.startswith("linux"):
        suf = ".deb"
    else:
        return None
    for a in assets:
        if a.get("name", "").lower().endswith(suf):
            return a.get("browser_download_url")
    return None


class UpdateCheck(QThread):
    result = pyqtSignal(dict)

    def run(self):
        try:
            req = urllib.request.Request(API_URL, headers={
                "User-Agent": f"UniversalViewer/{__version__}",
                "Accept": "application/vnd.github+json"})
            with urllib.request.urlopen(req, timeout=10) as r:
                data = json.load(r)
            self.result.emit({"ok": True, "tag": data.get("tag_name", ""),
                              "url": data.get("html_url", ""),
                              "assets": data.get("assets", [])})
        except Exception as e:
            self.result.emit({"ok": False, "error": str(e)})


class UniversalViewer(QMainWindow):
    def __init__(self, start_path=None):
        super().__init__()
        self.setWindowTitle("Универсальный просмотрщик")
        self.settings = QSettings("elistratovalexey", "UniversalViewer")
        geo = self.settings.value("geometry")
        if geo:
            self.restoreGeometry(geo)
        else:
            self.resize(1000, 700)

        self.label = QLabel()
        self.label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.scroll_area = QScrollArea()
        self.scroll_area.setWidget(self.label)
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.viewport().installEventFilter(self)
        self.setCentralWidget(self.scroll_area)
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)

        self.items = []
        self.current_index = 0
        self.current_doc = None
        self._raw = None
        self.zoom = None          # None = вписать в окно
        self.rotation = 0
        self._drag_pos = None
        self._upd = None
        self.folder = None

        self.slide_timer = QTimer(self)
        self.slide_timer.setInterval(3000)
        self.slide_timer.timeout.connect(self._slide_next)

        self._make_toolbar()

        start = start_path or self.settings.value("last_folder", "")
        if start and os.path.isdir(start):
            self.load_folder(start)
        elif start and os.path.isfile(start):
            self.load_folder(os.path.dirname(start))
        else:
            self.open_folder_dialog()

        QTimer.singleShot(1200, lambda: self.check_updates(silent=True))

    # ---------- интерфейс ----------
    def _make_toolbar(self):
        tb = QToolBar("Главная")
        tb.setMovable(False)
        self.addToolBar(tb)

        def act(text, slot, shortcut=None, checkable=False):
            a = QAction(text, self)
            a.triggered.connect(slot)
            if shortcut:
                a.setShortcut(QKeySequence(shortcut))
            if checkable:
                a.setCheckable(True)
            tb.addAction(a)
            return a

        act("Открыть", self.open_folder_dialog, "O")
        act("◀", self.prev_item)
        act("▶", self.next_item)
        act("−", lambda *a: self.zoom_step(0.8))
        act("+", lambda *a: self.zoom_step(1.25))
        act("Вписать", self.fit_view, "F")
        act("100%", self.actual_size)
        act("Повернуть", self.rotate_view, "R")
        self.slide_action = act("Слайдшоу", self.toggle_slideshow, "S", checkable=True)
        act("Полный экран", self.toggle_fullscreen, "F11")
        act("Обновления", lambda *a: self.check_updates(silent=False), "U")

    # ---------- файлы ----------
    def load_folder(self, folder_path):
        self.items = []
        self.current_doc = None
        self.folder = folder_path
        files = sorted((f for f in os.listdir(folder_path)
                        if os.path.isfile(os.path.join(folder_path, f))), key=natkey)
        for f in files:
            ext = os.path.splitext(f)[1].lower()
            full = os.path.join(folder_path, f)
            if ext in IMG_EXTS:
                self.items.append({'type': 'img', 'path': full, 'page': 0, 'name': f})
            elif ext == '.pdf':
                try:
                    doc = fitz.open(full)
                    for p in range(len(doc)):
                        self.items.append({'type': 'pdf', 'path': full, 'page': p,
                                           'name': f"{f} [стр. {p + 1}]"})
                    doc.close()
                except Exception as e:
                    print(f"Ошибка чтения PDF {f}: {e}")
        self.settings.setValue("last_folder", folder_path)
        self.current_index = 0
        self.show_current()

    def get_pixmap(self, item):
        if item['type'] == 'img':
            reader = QImageReader(item['path'])
            reader.setAutoTransform(True)   # учёт EXIF-ориентации
            img = reader.read()
            if not img.isNull():
                return QPixmap.fromImage(img)
            return QPixmap(item['path'])
        if not self.current_doc or self.current_doc.name != item['path']:
            if self.current_doc:
                self.current_doc.close()
            self.current_doc = fitz.open(item['path'])
        page = self.current_doc[item['page']]
        pix = page.get_pixmap(dpi=150)
        pm = QPixmap()
        pm.loadFromData(pix.tobytes("png"))
        return pm

    # ---------- отображение ----------
    def show_current(self):
        self.rotation = 0
        self.zoom = None
        if not self.items:
            self.label.setText("Папка пуста или нет поддерживаемых файлов")
            self.status_bar.showMessage("Нет файлов")
            return
        self._raw = self.get_pixmap(self.items[self.current_index])
        self.apply_view()

    def apply_view(self):
        if self._raw is None:
            return
        pm = self._raw
        if self.rotation:
            pm = pm.transformed(QTransform().rotate(self.rotation),
                                Qt.TransformationMode.SmoothTransformation)
        vp = self.scroll_area.viewport().size()
        if self.zoom is None:
            self.scroll_area.setWidgetResizable(True)
            scaled = pm.scaled(vp, Qt.AspectRatioMode.KeepAspectRatio,
                               Qt.TransformationMode.SmoothTransformation)
            ztext = "вписано"
        else:
            self.scroll_area.setWidgetResizable(False)
            scaled = pm.scaled(int(pm.width() * self.zoom), int(pm.height() * self.zoom),
                               Qt.AspectRatioMode.KeepAspectRatio,
                               Qt.TransformationMode.SmoothTransformation)
            ztext = f"{int(self.zoom * 100)}%"
        self.label.setPixmap(scaled)
        self.label.resize(scaled.size())
        item = self.items[self.current_index]
        self.setWindowTitle(f"{item['name']} - Просмотрщик")
        self.status_bar.showMessage(
            f"{self.current_index + 1} / {len(self.items)} | {item['name']} | {ztext}")

    def zoom_step(self, factor):
        if self._raw is None:
            return
        if self.zoom is None:
            vp = self.scroll_area.viewport().size()
            base = min(vp.width() / max(1, self._raw.width()),
                       vp.height() / max(1, self._raw.height()))
            self.zoom = base
        self.zoom = max(0.05, min(10.0, self.zoom * factor))
        self.apply_view()

    def fit_view(self, *a):
        self.zoom = None
        self.apply_view()

    def actual_size(self, *a):
        self.zoom = 1.0
        self.apply_view()

    def rotate_view(self, *a):
        self.rotation = (self.rotation + 90) % 360
        self.apply_view()

    # ---------- навигация ----------
    def _stop_slide(self):
        if self.slide_timer.isActive():
            self.slide_timer.stop()
            self.slide_action.setChecked(False)

    def next_item(self, *a):
        self._stop_slide()
        if self.items and self.current_index < len(self.items) - 1:
            self.current_index += 1
            self.show_current()

    def prev_item(self, *a):
        self._stop_slide()
        if self.items and self.current_index > 0:
            self.current_index -= 1
            self.show_current()

    def _slide_next(self):
        if not self.items:
            return
        self.current_index = (self.current_index + 1) % len(self.items)
        self.show_current()

    def toggle_slideshow(self, checked):
        if checked:
            self.slide_timer.start()
        else:
            self.slide_timer.stop()

    def toggle_fullscreen(self, *a):
        if self.isFullScreen():
            self.showNormal()
        else:
            self.showFullScreen()

    def open_folder_dialog(self, *a):
        folder = QFileDialog.getExistingDirectory(self, "Выберите папку", self.folder or "")
        if folder:
            self.load_folder(folder)

    # ---------- мышь: зум и панорама ----------
    def eventFilter(self, obj, event):
        if obj is self.scroll_area.viewport():
            t = event.type()
            if t == QEvent.Type.Wheel:
                self.zoom_step(1.25 if event.angleDelta().y() > 0 else 0.8)
                return True
            if t == QEvent.Type.MouseButtonPress and event.button() == Qt.MouseButton.LeftButton:
                if self.zoom is not None:
                    self._drag_pos = event.position().toPoint()
                    return True
            elif t == QEvent.Type.MouseMove and self._drag_pos is not None:
                d = event.position().toPoint() - self._drag_pos
                self._drag_pos = event.position().toPoint()
                h = self.scroll_area.horizontalScrollBar()
                v = self.scroll_area.verticalScrollBar()
                h.setValue(h.value() - d.x())
                v.setValue(v.value() - d.y())
                return True
            elif t == QEvent.Type.MouseButtonRelease:
                self._drag_pos = None
        return super().eventFilter(obj, event)

    def keyPressEvent(self, event):
        k = event.key()
        if k in (Qt.Key.Key_Right, Qt.Key.Key_Space, Qt.Key.Key_PageDown):
            self.next_item()
        elif k in (Qt.Key.Key_Left, Qt.Key.Key_PageUp):
            self.prev_item()
        elif k == Qt.Key.Key_Home and self.items:
            self._stop_slide(); self.current_index = 0; self.show_current()
        elif k == Qt.Key.Key_End and self.items:
            self._stop_slide(); self.current_index = len(self.items) - 1; self.show_current()
        elif k in (Qt.Key.Key_Plus, Qt.Key.Key_Equal):
            self.zoom_step(1.25)
        elif k == Qt.Key.Key_Minus:
            self.zoom_step(0.8)
        elif k == Qt.Key.Key_1:
            self.actual_size()
        elif k == Qt.Key.Key_Escape:
            if self.isFullScreen():
                self.showNormal()
            else:
                self.close()
        else:
            super().keyPressEvent(event)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.apply_view()

    # ---------- обновления ----------
    def check_updates(self, silent=True):
        if self._upd is not None and self._upd.isRunning():
            return
        self._upd = UpdateCheck()
        self._upd.result.connect(lambda res: self._on_update_result(res, silent))
        self._upd.start()

    def _on_update_result(self, res, silent):
        if not res["ok"]:
            if not silent:
                QMessageBox.warning(self, "Обновление",
                                    f"Не удалось проверить обновления:\n{res['error']}")
            return
        tag = res["tag"]
        if vtuple(tag) <= vtuple(__version__):
            if not silent:
                QMessageBox.information(self, "Обновление",
                                        f"Установлена последняя версия ({__version__}).")
            return
        url = pick_asset(res["assets"]) or res["url"] or \
            f"https://github.com/{GITHUB_REPO}/releases/latest"
        answer = QMessageBox.question(
            self, "Доступно обновление",
            f"Доступна версия {tag.lstrip('v')} (у вас {__version__}).\n"
            "Открыть страницу загрузки?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if answer == QMessageBox.StandardButton.Yes:
            QDesktopServices.openUrl(QUrl(url))

    def closeEvent(self, event):
        self.slide_timer.stop()
        if self.current_doc:
            self.current_doc.close()
        self.settings.setValue("geometry", self.saveGeometry())
        if self.folder:
            self.settings.setValue("last_folder", self.folder)
        super().closeEvent(event)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    start = sys.argv[1] if len(sys.argv) > 1 else None
    v = UniversalViewer(start)
    v.show()
    sys.exit(app.exec())
