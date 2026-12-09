__version__ = "1.4.0"

import ctypes
import datetime
import json
import os
import queue
import re
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from collections import OrderedDict

import fitz
from PyQt6.QtCore import (Qt, QThread, pyqtSignal, QTimer, QSettings, QUrl, QEvent,
                          QSize, QFileSystemWatcher)
from PyQt6.QtGui import (QPixmap, QImage, QImageReader, QTransform, QDesktopServices,
                         QAction, QKeySequence, QIcon, QMovie)
from PyQt6.QtWidgets import (QApplication, QMainWindow, QLabel, QScrollArea, QFileDialog,
                             QMessageBox, QToolBar, QStackedWidget, QWidget, QVBoxLayout,
                             QHBoxLayout, QFormLayout, QPushButton, QComboBox, QMenu,
                             QStatusBar, QSplitter, QSlider, QSpinBox, QCheckBox,
                             QLineEdit, QGroupBox, QDialog, QDialogButtonBox)

GITHUB_REPO = "elistratovalexey/Universal-viewer"
API_URL = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"
TAGS_URL = f"https://api.github.com/repos/{GITHUB_REPO}/tags"
IMG_EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".gif", ".webp"}
ANIM_EXTS = {".gif", ".webp"}
BACKGROUNDS = {"Тёмный": "#121319", "Графит": "#22252c", "Сепия": "#2b2519", "Светлый": "#e8e4dc"}
STRIP_MAX = 600

STYLE = """
QMainWindow, QWidget { background: #121319; color: #e9e7e2; font-size: 13px; }
QWidget#start { background: qlineargradient(x1:0,y1:0,x2:1,y2:1,
    stop:0 #171a2b, stop:0.42 #1d2340, stop:0.72 #3a1f45, stop:1 #4a2a1c); }
QLabel#brand { font-size: 30px; font-weight: 700; color: #f2f0ec; }
QLabel#hint { color: #a7adc4; font-size: 13px; }
QLabel#sect { color: #22d3ee; font-size: 11px; font-weight: 700; letter-spacing: 1px; }
QToolBar { background: #1b1e28; border: 0; spacing: 3px; padding: 6px; }
QToolBar QToolButton { padding: 6px 10px; border-radius: 7px; color: #e9e7e2; }
QToolBar QToolButton:hover { background: #2c3244; }
QToolBar QToolButton:checked { background: #2f6fdd; color: #fff; }
QStatusBar { background: #1b1e28; color: #cfd3e0; }
QGroupBox { border: 1px solid #2a2f3d; border-radius: 10px; margin-top: 12px; padding: 10px 8px 8px; }
QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 5px; color: #f5a524; font-weight: 600; }
QPushButton { background: #2f6fdd; color: #fff; border: 0; border-radius: 9px; padding: 10px 16px; font-size: 14px; }
QPushButton:hover { background: #3f80f2; }
QPushButton:disabled { background: #262a35; color: #6b7186; }
QPushButton#ghost { background: #262b38; }
QPushButton#ghost:hover { background: #333a4c; }
QPushButton#danger { background: #b3243f; }
QPushButton#danger:hover { background: #d32f4d; }
QComboBox, QSpinBox, QLineEdit { background: #1c2029; border: 1px solid #313747;
    border-radius: 7px; padding: 5px 8px; color: #e9e7e2; selection-background-color: #2f6fdd; }
QComboBox:hover, QSpinBox:hover, QLineEdit:hover { border-color: #22d3ee; }
QComboBox QAbstractItemView { background: #1c2029; border: 1px solid #313747;
    selection-background-color: #2f6fdd; color: #e9e7e2; }
QCheckBox { spacing: 8px; }
QCheckBox::indicator { width: 17px; height: 17px; border-radius: 5px; border: 1px solid #3a4152; background: #1c2029; }
QCheckBox::indicator:checked { background: #34d399; border-color: #34d399; }
QSlider::groove:horizontal { height: 6px; background: #262b38; border-radius: 3px; }
QSlider::sub-page:horizontal { background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
    stop:0 #2f6fdd, stop:0.6 #22d3ee, stop:1 #f0468c); border-radius: 3px; }
QSlider::handle:horizontal { background: #f2f0ec; width: 15px; margin: -6px 0; border-radius: 8px; }
QSlider::handle:horizontal:hover { background: #22d3ee; }
QScrollBar:vertical { background: #171a22; width: 12px; margin: 2px; border-radius: 6px; }
QScrollBar::handle:vertical { background: #38415a; min-height: 34px; border-radius: 6px; }
QScrollBar::handle:vertical:hover { background: #22d3ee; }
QScrollBar:horizontal { background: #171a22; height: 12px; margin: 2px; border-radius: 6px; }
QScrollBar::handle:horizontal { background: #38415a; min-width: 34px; border-radius: 6px; }
QScrollBar::handle:horizontal:hover { background: #f0468c; }
QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; }
QScrollBar::add-page, QScrollBar::sub-page { background: none; }
QSplitter::handle { background: #1b1e28; width: 3px; }
QWidget#searchbar { background: #1b1e28; border-bottom: 1px solid #2a2f3d; }
QWidget#panel { background: #171a22; }
QMenu { background: #1c2029; border: 1px solid #313747; }
QMenu::item { padding: 6px 22px; }
QMenu::item:selected { background: #2f6fdd; }
"""

ARROW_CSS = """
QPushButton { background: rgba(28,32,44,165); color: #f2f0ec; border: 1px solid rgba(34,211,238,70);
    border-radius: 14px; font-size: 36px; padding: 0; }
QPushButton:hover { background: rgba(47,111,221,215); border-color: #22d3ee; }
QPushButton:disabled { background: rgba(24,27,36,90); color: #565c70; border-color: rgba(80,86,105,60); }
"""

THUMB_CSS = """
QPushButton { background: #1c2029; border: 2px solid #2a2f3d; border-radius: 8px; color: #a7adc4; padding: 2px; }
QPushButton:hover { border-color: #f5a524; }
QPushButton:checked { border-color: #22d3ee; background: #23304a; color: #f2f0ec; }
"""


def natkey(s):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", s)]


def vtuple(v):
    nums = re.findall(r"\d+", v or "")
    t = tuple(int(x) for x in nums[:3])
    return t + (0,) * (3 - len(t))


def pick_asset(assets):
    suf = ".exe" if sys.platform.startswith("win") else ".deb" if sys.platform.startswith("linux") else None
    for a in assets:
        if suf and a.get("name", "").lower().endswith(suf):
            return a.get("browser_download_url")
    return None


def send_to_trash(path):
    if sys.platform.startswith("win"):
        from ctypes import wintypes

        class SHFILEOPSTRUCTW(ctypes.Structure):
            _fields_ = [("hwnd", wintypes.HWND), ("wFunc", wintypes.UINT),
                        ("pFrom", wintypes.LPCWSTR), ("pTo", wintypes.LPCWSTR),
                        ("fFlags", ctypes.c_uint16), ("fAnyOperationsAborted", wintypes.BOOL),
                        ("hNameMappings", ctypes.c_void_p), ("lpszProgressTitle", wintypes.LPCWSTR)]

        op = SHFILEOPSTRUCTW()
        op.wFunc = 3
        op.pFrom = path + "\0\0"
        op.fFlags = 0x0040 | 0x0010 | 0x0004
        try:
            return ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op)) == 0
        except Exception:
            return False
    try:
        if subprocess.run(["gio", "trash", path], capture_output=True, timeout=20).returncode == 0:
            return True
    except Exception:
        pass
    try:
        root = os.path.join(os.path.expanduser("~"), ".local", "share", "Trash")
        files, info = os.path.join(root, "files"), os.path.join(root, "info")
        os.makedirs(files, exist_ok=True)
        os.makedirs(info, exist_ok=True)
        base = os.path.basename(path)
        stem, ext = os.path.splitext(base)
        dest = os.path.join(files, base)
        n = 1
        while os.path.exists(dest):
            dest = os.path.join(files, f"{stem}.{n}{ext}")
            n += 1
        with open(os.path.join(info, os.path.basename(dest) + ".trashinfo"), "w", encoding="utf-8") as f:
            f.write("[Trash Info]\nPath=%s\nDeletionDate=%s\n" % (
                urllib.parse.quote(os.path.abspath(path)),
                datetime.datetime.now().strftime("%Y-%m-%dT%H:%M:%S")))
        os.rename(path, dest)
        return True
    except Exception:
        return False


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
        # 404 = релизов ещё нет -> пробуем теги
        try:
            tags = self._get(TAGS_URL)
            names = [t.get("name", "") for t in tags if t.get("name")]
            if names:
                best = max(names, key=vtuple)
                self.result.emit({"ok": True, "tag": best, "assets": [],
                                  "url": f"https://github.com/{GITHUB_REPO}/releases"})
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
                if kind == "img":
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


class ViewPage(QWidget):
    def __init__(self, main):
        super().__init__()
        self.main = main
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        self.searchbar = QWidget()
        self.searchbar.setObjectName("searchbar")
        sb = QHBoxLayout(self.searchbar)
        sb.setContentsMargins(10, 7, 10, 7)
        sb.setSpacing(8)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Поиск по имени…  Enter — далее, Shift+Enter — назад, Esc — закрыть")
        self.count = QLabel("0 / 0")
        self.count.setStyleSheet("color:#22d3ee;")
        b_prev = QPushButton("↑"); b_prev.setObjectName("ghost"); b_prev.setFixedWidth(40)
        b_next = QPushButton("↓"); b_next.setObjectName("ghost"); b_next.setFixedWidth(40)
        b_close = QPushButton("✕"); b_close.setObjectName("ghost"); b_close.setFixedWidth(40)
        sb.addWidget(self.search); sb.addWidget(self.count)
        sb.addWidget(b_prev); sb.addWidget(b_next); sb.addWidget(b_close)
        self.searchbar.hide()
        lay.addWidget(self.searchbar)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.label = QLabel()
        self.label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.label.setStyleSheet("background:#121319;")
        self.scroll.setWidget(self.label)
        lay.addWidget(self.scroll, 1)

        self.strip = QScrollArea()
        self.strip.setWidgetResizable(True)
        self.strip.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.strip.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.strip_host = QWidget()
        self.strip_lay = QHBoxLayout(self.strip_host)
        self.strip_lay.setContentsMargins(8, 6, 8, 6)
        self.strip_lay.setSpacing(6)
        self.strip_lay.addStretch(1)
        self.strip.setWidget(self.strip_host)
        self.strip.hide()
        lay.addWidget(self.strip)

        self.btn_prev = QPushButton("‹", self)
        self.btn_next = QPushButton("›", self)
        for b in (self.btn_prev, self.btn_next):
            b.setStyleSheet(ARROW_CSS)
            b.setFixedSize(48, 96)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.raise_()
        self.btn_prev.clicked.connect(main.prev_item)
        self.btn_next.clicked.connect(main.next_item)

        b_prev.clicked.connect(lambda: main.search_step(-1))
        b_next.clicked.connect(lambda: main.search_step(1))
        b_close.clicked.connect(main.toggle_search)
        self.search.returnPressed.connect(lambda: main.search_step(1))
        self.search.textChanged.connect(main.search_changed)

    def resizeEvent(self, e):
        y = max(0, (self.height() - 96) // 2)
        self.btn_prev.move(14, y)
        self.btn_next.move(self.width() - 48 - 14, y)
        self.btn_prev.raise_()
        self.btn_next.raise_()


class ExportDialog(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle("Сохранить кадр")
        self.resize(320, 180)
        f = QFormLayout(self)
        self.fmt = QComboBox(); self.fmt.addItems(["PNG", "JPEG", "WebP", "BMP"])
        self.maxw = QSpinBox(); self.maxw.setRange(0, 8000); self.maxw.setValue(0)
        self.maxw.setSpecialValueText("без ограничения")
        self.quality = QSpinBox(); self.quality.setRange(1, 100); self.quality.setValue(92)
        f.addRow("Формат", self.fmt)
        f.addRow("Макс. ширина", self.maxw)
        f.addRow("Качество", self.quality)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Save |
                              QDialogButtonBox.StandardButton.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        f.addRow(bb)


class UniversalViewer(QMainWindow):
    def __init__(self, start_path=None):
        super().__init__()
        self.setWindowTitle("Universal Viewer")
        self.setStyleSheet(STYLE)
        self.setAcceptDrops(True)
        self.settings = QSettings("elistratovalexey", "UniversalViewer")

        self.items, self.idx, self.folder = [], 0, None
        self.current_doc = None
        self._raw = self._base = None
        self.zoom = None
        self.fit_mode = "contain"
        self.rotation = 0
        self.flip_h = self.flip_v = False
        self._drag = False
        self._drag_pos = None
        self._sync = False
        self._upd = None
        self._movie = None
        self.cache = OrderedDict()
        self.thumbs = {}
        self.strip_by_key = {}
        self.strip_items = []
        self.matches = []
        self.match_pos = -1
        self.filter_mode = self.settings.value("filter", "all")

        self.slide_timer = QTimer(self)
        self.slide_timer.setInterval(int(self.settings.value("interval", 3)) * 1000)
        self.slide_timer.timeout.connect(self._slide_next)
        self.hide_timer = QTimer(self)
        self.hide_timer.setInterval(2500)
        self.hide_timer.setSingleShot(True)
        self.hide_timer.timeout.connect(self._arrows_idle)
        self.watch_timer = QTimer(self)
        self.watch_timer.setInterval(500)
        self.watch_timer.setSingleShot(True)
        self.watch_timer.timeout.connect(self._reload_folder)

        self.watcher = QFileSystemWatcher(self)
        self.watcher.directoryChanged.connect(lambda *_: self.watch_timer.start())

        self.loader = Loader()
        self.loader.loaded.connect(self._on_loaded)
        self.loader.thumbed.connect(self._on_thumb)
        self.loader.start()

        self._build_ui()
        self._make_toolbar()
        self._restore_panel()

        geo = self.settings.value("geometry")
        self.restoreGeometry(geo) if geo else self.resize(1280, 820)

        if start_path and os.path.isdir(start_path):
            self.load_folder(start_path)
        elif start_path and os.path.isfile(start_path):
            self.load_folder(os.path.dirname(start_path), select=os.path.basename(start_path))
        else:
            self.stack.setCurrentIndex(0)

        QTimer.singleShot(1200, lambda: self.check_updates(silent=True))

    # ---------------- UI ----------------
    def _build_ui(self):
        self.stack = QStackedWidget()
        start = QWidget(); start.setObjectName("start")
        v = QVBoxLayout(start); v.setAlignment(Qt.AlignmentFlag.AlignCenter); v.setSpacing(14)
        brand = QLabel("Universal Viewer"); brand.setObjectName("brand")
        brand.setAlignment(Qt.AlignmentFlag.AlignCenter)
        sub = QLabel("Изображения и PDF · листание всей папки")
        sub.setObjectName("hint"); sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        b_open = QPushButton("📁  Открыть папку…"); b_open.setFixedWidth(300)
        b_open.clicked.connect(self.open_folder_dialog)
        v.addWidget(brand); v.addWidget(sub); v.addSpacing(8)
        v.addWidget(b_open, alignment=Qt.AlignmentFlag.AlignCenter)
        self.recent_box = QVBoxLayout(); self.recent_box.setSpacing(6)
        v.addLayout(self.recent_box)
        hint = QLabel("или перетащите папку / файл, вставьте из буфера (Ctrl+V)\n\n"
                      "‹ › и ← → — листание · колесо — зум к курсору · зажать ЛКМ — панорама\n"
                      "F — вписать · 1 — 100% · R — поворот · [ ] — отразить · S — слайдшоу\n"
                      "Ctrl+F — поиск · Del — в корзину · Ctrl+S — сохранить · P — панель · F11 — полный экран")
        hint.setObjectName("hint"); hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        v.addSpacing(6); v.addWidget(hint)
        self.stack.addWidget(start)
        self._rebuild_recent_buttons()

        self.view = ViewPage(self)
        self.scroll = self.view.scroll
        self.label = self.view.label
        self.scroll.viewport().installEventFilter(self)
        self.stack.addWidget(self.view)

        left = QWidget(); ll = QVBoxLayout(left)
        ll.setContentsMargins(0, 0, 0, 0); ll.addWidget(self.stack)

        self.panel = QScrollArea(); self.panel.setObjectName("panel")
        self.panel.setWidgetResizable(True)
        self.panel.setMinimumWidth(292); self.panel.setMaximumWidth(340)
        host = QWidget(); host.setObjectName("panel")
        pv = QVBoxLayout(host); pv.setContentsMargins(12, 12, 12, 12); pv.setSpacing(10)
        cap = QLabel("УПРАВЛЕНИЕ ВИДОМ"); cap.setObjectName("sect"); pv.addWidget(cap)

        g_view = QGroupBox("Масштаб и поворот"); fv = QFormLayout(g_view)
        self.z_slider = QSlider(Qt.Orientation.Horizontal); self.z_slider.setRange(5, 1200)
        self.z_slider.setValue(100); self.z_slider.valueChanged.connect(self._zoom_slider)
        self.z_value = QLabel("вписано")
        row = QHBoxLayout(); row.addWidget(self.z_slider, 1); row.addWidget(self.z_value); fv.addRow(row)
        self.fit_box = QComboBox(); self.fit_box.addItems(["Вписать целиком", "По ширине", "По высоте", "Вручную"])
        self.fit_box.currentIndexChanged.connect(self._fit_changed)
        fv.addRow("Режим", self.fit_box)
        self.rot_box = QComboBox(); self.rot_box.addItems(["0°", "90°", "180°", "270°"])
        self.rot_box.currentIndexChanged.connect(self._rot_changed); fv.addRow("Поворот", self.rot_box)
        self.bg_box = QComboBox(); self.bg_box.addItems(list(BACKGROUNDS))
        self.bg_box.currentTextChanged.connect(self._bg_changed); fv.addRow("Фон", self.bg_box)
        self.smooth = QCheckBox("Плавное масштабирование"); self.smooth.setChecked(True)
        self.smooth.toggled.connect(lambda *_: self.apply_view()); fv.addRow(self.smooth)
        fh = QHBoxLayout()
        self.fh_btn = QPushButton("⇋ Отразить H"); self.fh_btn.setObjectName("ghost")
        self.fh_btn.setCheckable(True); self.fh_btn.toggled.connect(self._flip_changed)
        self.fv_btn = QPushButton("⇵ Отразить V"); self.fv_btn.setObjectName("ghost")
        self.fv_btn.setCheckable(True); self.fv_btn.toggled.connect(self._flip_changed)
        fh.addWidget(self.fh_btn); fh.addWidget(self.fv_btn); fv.addRow(fh)
        pv.addWidget(g_view)

        g_show = QGroupBox("Показ и листание"); fs = QFormLayout(g_show)
        self.interval = QSpinBox(); self.interval.setRange(1, 60); self.interval.setSuffix(" с")
        self.interval.setValue(3); self.interval.valueChanged.connect(self._interval_changed)
        fs.addRow("Слайдшоу", self.interval)
        self.slide_chk = QCheckBox("Запустить слайдшоу"); self.slide_chk.toggled.connect(self.toggle_slideshow)
        fs.addRow(self.slide_chk)
        self.filter_box = QComboBox(); self.filter_box.addItems(["Все файлы", "Изображения", "PDF"])
        self.filter_box.setCurrentIndex(["all", "img", "pdf"].index(self.filter_mode))
        self.filter_box.currentIndexChanged.connect(self._filter_changed); fs.addRow("Фильтр", self.filter_box)
        self.arrows_chk = QCheckBox("Стрелки поверх изображения"); self.arrows_chk.setChecked(True)
        self.arrows_chk.toggled.connect(self._arrows_toggled); fs.addRow(self.arrows_chk)
        self.autohide = QCheckBox("Скрывать стрелки в покое"); self.autohide.toggled.connect(self._arrows_toggled)
        fs.addRow(self.autohide)
        self.preload = QCheckBox("Предзагрузка соседних"); self.preload.setChecked(True); fs.addRow(self.preload)
        self.watch_chk = QCheckBox("Следить за папкой"); self.watch_chk.setChecked(True); fs.addRow(self.watch_chk)
        pv.addWidget(g_show)

        g_strip = QGroupBox("Лента миниатюр"); fsp = QFormLayout(g_strip)
        self.thumbs_chk = QCheckBox("Показывать ленту"); self.thumbs_chk.setChecked(True)
        self.thumbs_chk.toggled.connect(self._strip_toggled); fsp.addRow(self.thumbs_chk)
        self.thumb_size = QSlider(Qt.Orientation.Horizontal); self.thumb_size.setRange(60, 200)
        self.thumb_size.setValue(96); self.thumb_size.valueChanged.connect(self._thumb_resized)
        fsp.addRow("Размер", self.thumb_size)
        pv.addWidget(g_strip)

        g_act = QGroupBox("Действия"); va = QVBoxLayout(g_act)
        b_reset = QPushButton("Сбросить вид"); b_reset.setObjectName("ghost"); b_reset.clicked.connect(self.reset_view)
        b_export = QPushButton("💾  Сохранить как…"); b_export.clicked.connect(self.export_frame)
        b_trash = QPushButton("🗑  В корзину"); b_trash.setObjectName("danger"); b_trash.clicked.connect(self.trash_current)
        va.addWidget(b_reset); va.addWidget(b_export); va.addWidget(b_trash)
        pv.addWidget(g_act)

        g_info = QGroupBox("Файл"); fi = QVBoxLayout(g_info)
        self.info_name = QLabel("—"); self.info_name.setWordWrap(True)
        self.info_meta = QLabel("—"); self.info_meta.setObjectName("hint"); self.info_meta.setWordWrap(True)
        fi.addWidget(self.info_name); fi.addWidget(self.info_meta)
        pv.addWidget(g_info); pv.addStretch(1)
        self.panel.setWidget(host)

        split = QSplitter(Qt.Orientation.Horizontal)
        split.addWidget(left); split.addWidget(self.panel)
        split.setStretchFactor(0, 1); split.setStretchFactor(1, 0)
        split.setSizes([960, 300])
        self.setCentralWidget(split)

        self.setStatusBar(QStatusBar())
        self.status_info = QLabel(""); self.statusBar().addPermanentWidget(self.status_info)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self._context_menu)

    def _make_toolbar(self):
        tb = QToolBar("Главная"); tb.setMovable(False); self.addToolBar(tb)

        def act(text, slot, sc=None, check=False):
            a = QAction(text, self); a.triggered.connect(slot)
            if sc: a.setShortcut(QKeySequence(sc))
            if check: a.setCheckable(True)
            tb.addAction(a); return a

        act("📁 Открыть", self.open_folder_dialog, "O")
        self.recent_action = QAction("⏱ Недавние", self)
        self.recent_menu = QMenu(self); self.recent_action.setMenu(self.recent_menu)
        tb.addAction(self.recent_action); self._rebuild_recent_menu()
        tb.addSeparator()
        act("◀", self.prev_item); act("▶", self.next_item)
        tb.addSeparator()
        act("−", lambda *a: self.zoom_step(0.8)); act("+", lambda *a: self.zoom_step(1.25))
        act("Вписать", self.fit_view, "F"); act("100%", self.actual_size, "1")
        act("↻", self.rotate_view, "R")
        self.slide_action = act("▶ Слайдшоу", self._slide_action, "S", True)
        act("🔍 Поиск", self.toggle_search, "Ctrl+F")
        self.panel_action = act("☰ Панель", self.toggle_panel, "P", True)
        act("⛶", self.toggle_fullscreen, "F11")
        act("⟳ Обновления", lambda *a: self.check_updates(False), "U")

    def _restore_panel(self):
        self.interval.setValue(int(self.settings.value("interval", 3)))
        self.thumb_size.setValue(int(self.settings.value("thumb_size", 96)))
        self.bg_box.setCurrentText(self.settings.value("bg", "Тёмный"))
        self.smooth.setChecked(self.settings.value("smooth", "1") == "1")
        self.preload.setChecked(self.settings.value("preload", "1") == "1")
        self.watch_chk.setChecked(self.settings.value("watch", "1") == "1")
        self.arrows_chk.setChecked(self.settings.value("arrows", "1") == "1")
        self.autohide.setChecked(self.settings.value("autohide", "0") == "1")
        self.thumbs_chk.setChecked(self.settings.value("thumbs", "1") == "1")
        show_panel = self.settings.value("panel", "1") == "1"
        self.panel.setVisible(show_panel); self.panel_action.setChecked(show_panel)
        self._bg_changed(self.bg_box.currentText())

    # ---------------- недавние ----------------
    def _push_recent(self, folder):
        rec = self.settings.value("recent", []) or []
        if not isinstance(rec, list): rec = []
        if folder in rec: rec.remove(folder)
        rec.insert(0, folder)
        self.settings.setValue("recent", rec[:8])
        self._rebuild_recent_menu(); self._rebuild_recent_buttons()

    def _rebuild_recent_menu(self):
        self.recent_menu.clear()
        for f in (self.settings.value("recent", []) or [])[:8]:
            a = self.recent_menu.addAction(f)
            a.triggered.connect(lambda _=False, p=f: self.load_folder(p))

    def _rebuild_recent_buttons(self):
        while self.recent_box.count():
            it = self.recent_box.takeAt(0)
            w = it.widget()
            if w: w.deleteLater()
        for f in (self.settings.value("recent", []) or [])[:4]:
            b = QPushButton("↺  " + os.path.basename(f).rstrip("/"))
            b.setObjectName("ghost"); b.setFixedWidth(300); b.setToolTip(f)
            b.clicked.connect(lambda _=False, p=f: self.load_folder(p))
            self.recent_box.addWidget(b, alignment=Qt.AlignmentFlag.AlignCenter)

    # ---------------- папки ----------------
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
            self.current_doc.close(); self.current_doc = None
        self.loader.clear(); self.cache.clear(); self.thumbs.clear()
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
            if self.filter_mode == "img" and not is_img: continue
            if self.filter_mode == "pdf" and not is_pdf: continue
            if is_img:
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
            QMessageBox.information(self, "Пусто", "В папке нет подходящих файлов.")
            self.items = []
            self.stack.setCurrentIndex(0)
            return
        self.items = items
        self.idx = 0
        target = select or self.settings.value(f"pos/{folder}", "")
        for i, it in enumerate(items):
            if it["name"] == target:
                self.idx = i; break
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
        key = (item["path"], item["page"])
        if key in self.cache:
            self.cache.move_to_end(key)
            return QPixmap.fromImage(self.cache[key])
        if item["type"] == "img":
            r = QImageReader(item["path"]); r.setAutoTransform(True)
            img = r.read()
            if img.isNull():
                return QPixmap(item["path"])
        else:
            if not self.current_doc or self.current_doc.name != item["path"]:
                if self.current_doc: self.current_doc.close()
                self.current_doc = fitz.open(item["path"])
            pix = self.current_doc[item["page"]].get_pixmap(dpi=150)
            img = QImage.fromData(pix.tobytes("png"))
        self._store(key, img)
        return QPixmap.fromImage(img)

    def _store(self, key, img):
        self.cache[key] = img; self.cache.move_to_end(key)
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
                if it["type"] == "mem": continue
                if (it["path"], it["page"]) not in self.cache:
                    tasks.append(("img" if it["type"] == "img" else "pdf", it["path"], it["page"]))
        if tasks: self.loader.submit(tasks)

    # ---------------- лента миниатюр ----------------
    def _build_strip(self):
        lay = self.view.strip_lay
        while lay.count():
            it = lay.takeAt(0)
            if it.widget(): it.widget().deleteLater()
        self.strip_by_key = {}; self.strip_items = []
        if len(self.items) > STRIP_MAX or not self.thumbs_chk.isChecked():
            self.view.strip.hide(); return
        w = self.thumb_size.value()
        self.view.strip.setFixedHeight(w + 34)
        for i, it in enumerate(self.items):
            b = QPushButton(str(it["page"] + 1) if it["type"] == "pdf" else str(i + 1))
            b.setStyleSheet(THUMB_CSS); b.setCheckable(True); b.setFixedSize(w, w)
            b.setIconSize(QSize(w - 8, w - 8))
            b.clicked.connect(lambda _=False, g=i: self.goto_index(g))
            lay.addWidget(b)
            self.strip_by_key[(it["path"], it["page"])] = b
            self.strip_items.append((i, b))
        lay.addStretch(1)
        self.view.strip.show()
        self._request_strip_window()

    def _request_strip_window(self):
        if not self.thumbs_chk.isChecked(): return
        tasks = []
        for d in range(-12, 13):
            j = self.idx + d
            if 0 <= j < len(self.items):
                it = self.items[j]
                if it["type"] == "mem": continue
                k = (it["path"], it["page"])
                if k not in self.thumbs:
                    tasks.append(("thumb_img" if it["type"] == "img" else "thumb_pdf",
                                  it["path"], it["page"]))
        if tasks: self.loader.submit(tasks)

    def _sync_strip(self):
        if not self.thumbs_chk.isChecked() or not self.strip_items:
            return
        it = self.items[self.idx]
        w = self.thumb_size.value()
        for i, b in self.strip_items:
            b.setChecked(i == self.idx)
            b.setFixedSize(w, w); b.setIconSize(QSize(w - 8, w - 8))
            cur = self.items[i]
            img = self.thumbs.get((cur["path"], cur["page"]))
            if img is not None:
                b.setIcon(QIcon(QPixmap.fromImage(img)))
        b = self.strip_by_key.get((it["path"], it["page"]))
        if b: self.view.strip.ensureWidgetVisible(b, 60, 0)

    def _on_thumb(self, path, page, img):
        self.thumbs[(path, page)] = img
        b = self.strip_by_key.get((path, page))
        if b:
            w = self.thumb_size.value()
            b.setIcon(QIcon(QPixmap.fromImage(img)))
            b.setIconSize(QSize(w - 8, w - 8))

    def _strip_toggled(self, *a):
        self.settings.setValue("thumbs", "1" if self.thumbs_chk.isChecked() else "0")
        if self.items: self._build_strip()
        self._sync_strip()

    def _thumb_resized(self, *a):
        self.settings.setValue("thumb_size", self.thumb_size.value())
        if self.strip_items:
            w = self.thumb_size.value()
            self.view.strip.setFixedHeight(w + 34)
            for _, b in self.strip_items:
                b.setFixedSize(w, w); b.setIconSize(QSize(w - 8, w - 8))

    # ---------------- показ ----------------
    def _stop_movie(self):
        if self._movie:
            self._movie.stop(); self._movie = None
            self.label.setMovie(None)

    def show_current(self):
        self.rotation = 0; self.zoom = None; self.fit_mode = "contain"
        self.flip_h = self.flip_v = False
        self.fh_btn.setChecked(False); self.fv_btn.setChecked(False)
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
                self.statusBar().showMessage(f"{self.idx + 1} / {len(self.items)}    {item['name']}  (анимация)")
                self.info_name.setText(item["name"]); self.info_meta.setText("анимированное изображение")
                self._sync_strip(); self._preload()
                self.settings.setValue(f"pos/{self.folder}", item["name"])
                return
        self._raw = self._image_for(item)
        self.apply_view()
        self._preload(); self._sync_strip()
        if self.folder:
            self.settings.setValue(f"pos/{self.folder}", item["name"])

    def apply_view(self):
        if self._raw is None or self._movie:
            return
        pm = self._raw
        tr = QTransform()
        if self.rotation: tr.rotate(self.rotation)
        if self.flip_h: tr.scale(-1, 1)
        if self.flip_v: tr.scale(1, -1)
        if not tr.isIdentity():
            pm = pm.transformed(tr, Qt.TransformationMode.SmoothTransformation)
        self._base = pm
        mode = (Qt.TransformationMode.SmoothTransformation if self.smooth.isChecked()
                else Qt.TransformationMode.FastTransformation)
        vp = self.scroll.viewport().size()
        if self.zoom is None:
            self.scroll.setWidgetResizable(True)
            if self.fit_mode == "width":
                w = vp.width(); h = max(1, int(w * pm.height() / max(1, pm.width())))
                scaled = pm.scaled(w, h, Qt.AspectRatioMode.KeepAspectRatio, mode)
            elif self.fit_mode == "height":
                h = vp.height(); w = max(1, int(h * pm.width() / max(1, pm.height())))
                scaled = pm.scaled(w, h, Qt.AspectRatioMode.KeepAspectRatio, mode)
            else:
                scaled = pm.scaled(vp, Qt.AspectRatioMode.KeepAspectRatio, mode)
            pct = scaled.width() / max(1, pm.width()) * 100
            ztext = {"contain": "вписано", "width": "по ширине", "height": "по высоте"}[self.fit_mode]
        else:
            self.scroll.setWidgetResizable(False)
            scaled = pm.scaled(max(1, int(pm.width() * self.zoom)),
                               max(1, int(pm.height() * self.zoom)),
                               Qt.AspectRatioMode.KeepAspectRatio, mode)
            pct = self.zoom * 100; ztext = f"{int(pct)}%"
        self.label.setPixmap(scaled); self.label.resize(scaled.size())
        self._sync = True
        self.z_slider.setValue(max(5, min(1200, int(pct))))
        self.z_value.setText(ztext)
        self.rot_box.setCurrentIndex(self.rotation // 90)
        self._sync = False
        self.view.btn_prev.setEnabled(self.idx > 0)
        self.view.btn_next.setEnabled(self.idx < len(self.items) - 1)
        self.scroll.viewport().setCursor(Qt.CursorShape.OpenHandCursor if self.zoom is not None
                                         else Qt.CursorShape.ArrowCursor)
        it = self.items[self.idx]
        self.setWindowTitle(f"{it['name']} — Universal Viewer")
        self.statusBar().showMessage(f"{self.idx + 1} / {len(self.items)}    {it['name']}")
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

    def _clamp(self, z): return max(0.05, min(12.0, z))

    def zoom_step(self, factor):
        if self._base is None or self._movie: return
        vp = self.scroll.viewport().size()
        base = self.zoom if self.zoom is not None else min(
            vp.width() / max(1, self._base.width()), vp.height() / max(1, self._base.height()))
        self.zoom = self._clamp(base * factor); self.fit_mode = "manual"
        self.fit_box.setCurrentIndex(3)
        self.apply_view()

    def zoom_at(self, factor, anchor):
        if self._base is None or self._movie: return
        cur = self.label.pixmap().size() if self.label.pixmap() else self._base.size()
        hx = self.scroll.horizontalScrollBar().value(); vy = self.scroll.verticalScrollBar().value()
        ix = (hx + anchor.x()) / max(1, cur.width()); iy = (vy + anchor.y()) / max(1, cur.height())
        self.zoom_step(factor)
        new = self.label.pixmap().size()
        self.scroll.horizontalScrollBar().setValue(int(ix * new.width() - anchor.x()))
        self.scroll.verticalScrollBar().setValue(int(iy * new.height() - anchor.y()))

    def _zoom_slider(self, v):
        if self._sync or self._base is None or self._movie: return
        self.zoom = self._clamp(v / 100.0); self.fit_mode = "manual"
        self.fit_box.setCurrentIndex(3); self.apply_view()

    def _fit_changed(self, i):
        if self._sync: return
        self.fit_mode = ["contain", "width", "height", "manual"][i]
        if self.fit_mode != "manual": self.zoom = None
        self.apply_view()

    def _rot_changed(self, i):
        if self._sync: return
        self.rotation = i * 90; self.apply_view()

    def _flip_changed(self, *a):
        self.flip_h = self.fh_btn.isChecked(); self.flip_v = self.fv_btn.isChecked()
        self.apply_view()

    def _bg_changed(self, name):
        self.label.setStyleSheet(f"background:{BACKGROUNDS.get(name, '#121319')};")
        self.settings.setValue("bg", name)

    def fit_view(self, *a):
        self.zoom = None; self.fit_mode = "contain"; self.fit_box.setCurrentIndex(0); self.apply_view()

    def actual_size(self, *a):
        self.zoom = 1.0; self.fit_mode = "manual"; self.fit_box.setCurrentIndex(3); self.apply_view()

    def rotate_view(self, *a):
        self.rotation = (self.rotation + 90) % 360; self.apply_view()

    def reset_view(self, *a):
        self.rotation = 0; self.zoom = None; self.fit_mode = "contain"
        self.flip_h = self.flip_v = False
        self.fh_btn.setChecked(False); self.fv_btn.setChecked(False)
        self.fit_box.setCurrentIndex(0)
        self.scroll.horizontalScrollBar().setValue(0); self.scroll.verticalScrollBar().setValue(0)
        self.apply_view()

    def toggle_panel(self, *a):
        vis = self.panel.isVisible()
        self.panel.setVisible(not vis)
        self.panel_action.setChecked(not vis)
        self.settings.setValue("panel", "0" if vis else "1")

    # ---------------- навигация ----------------
    def goto_index(self, i):
        if 0 <= i < len(self.items):
            self._stop_slide(); self.idx = i; self.show_current()

    def _stop_slide(self):
        if self.slide_timer.isActive():
            self.slide_timer.stop()
            self.slide_action.setChecked(False); self.slide_chk.setChecked(False)

    def next_item(self, *a):
        self._stop_slide()
        if self.items and self.idx < len(self.items) - 1:
            self.idx += 1; self.show_current()

    def prev_item(self, *a):
        self._stop_slide()
        if self.items and self.idx > 0:
            self.idx -= 1; self.show_current()

    def _slide_next(self):
        if self.items:
            self.idx = (self.idx + 1) % len(self.items); self.show_current()

    def _interval_changed(self, v):
        self.slide_timer.setInterval(v * 1000); self.settings.setValue("interval", v)

    def toggle_slideshow(self, checked):
        self.slide_action.setChecked(bool(checked)); self.slide_chk.setChecked(bool(checked))
        self.slide_timer.start() if checked else self.slide_timer.stop()

    def _slide_action(self, checked): self.toggle_slideshow(checked)

    def toggle_fullscreen(self, *a):
        if self.isFullScreen():
            self.showNormal()
            self.panel.setVisible(self.panel_action.isChecked())
            self.addToolBar(self.findChild(QToolBar)) if False else None
            for w in (self.findChildren(QToolBar) + [self.statusBar()]):
                w.setVisible(True)
        else:
            self.showFullScreen()
            for w in (self.findChildren(QToolBar) + [self.statusBar()]):
                w.setVisible(False)
            self.panel.setVisible(False)

    # ---------------- стрелки ----------------
    def _arrows_toggled(self, *a):
        on = self.arrows_chk.isChecked()
        self.settings.setValue("arrows", "1" if on else "0")
        self.settings.setValue("autohide", "1" if self.autohide.isChecked() else "0")
        vis = on and bool(self.items) and not (self.autohide.isChecked() and self.hide_timer.isActive())
        self.view.btn_prev.setVisible(vis); self.view.btn_next.setVisible(vis)
        if on and self.autohide.isChecked(): self.hide_timer.start()

    def _arrows_idle(self):
        if self.autohide.isChecked():
            self.view.btn_prev.hide(); self.view.btn_next.hide()

    def _arrows_wake(self):
        if self.arrows_chk.isChecked() and self.items:
            self.view.btn_prev.show(); self.view.btn_next.show()
            self.view.btn_prev.raise_(); self.view.btn_next.raise_()
            if self.autohide.isChecked(): self.hide_timer.start()

    # ---------------- поиск ----------------
    def toggle_search(self, *a):
        bar = self.view.searchbar
        if bar.isVisible(): bar.hide()
        else:
            bar.show(); self.view.search.setFocus(); self.view.search.selectAll()
            self.search_changed(self.view.search.text())

    def search_changed(self, text):
        q = text.strip().lower()
        self.matches = [i for i, it in enumerate(self.items) if q and q in it["name"].lower()]
        self.match_pos = -1
        if not self.matches:
            self.view.count.setText("0 / 0"); return
        nxt = next((k for k, i in enumerate(self.matches) if i >= self.idx), 0)
        self.match_pos = nxt
        self.view.count.setText(f"{nxt + 1} / {len(self.matches)}")

    def search_step(self, direction):
        if not self.matches: return
        self.match_pos = (self.match_pos + direction) % len(self.matches)
        self.view.count.setText(f"{self.match_pos + 1} / {len(self.matches)}")
        self.goto_index(self.matches[self.match_pos])

    # ---------------- действия ----------------
    def export_frame(self, *a):
        if self._base is None: return
        dlg = ExportDialog(self)
        if dlg.exec() != QDialog.DialogCode.Accepted: return
        fmt = dlg.fmt.currentText()
        ext = {"PNG": ".png", "JPEG": ".jpg", "WebP": ".webp", "BMP": ".bmp"}[fmt]
        it = self.items[self.idx]
        stem = os.path.splitext(it["name"])[0].replace("[", "").replace("]", "")
        path, _ = QFileDialog.getSaveFileName(self, "Сохранить кадр",
                                              os.path.join(self.folder or "", stem + ext),
                                              f"{fmt} (*{ext})")
        if not path: return
        pm = self._base
        mw = dlg.maxw.value()
        if mw and pm.width() > mw:
            pm = pm.scaledToWidth(mw, Qt.TransformationMode.SmoothTransformation)
        ok = pm.save(path, fmt, dlg.quality.value())
        self.statusBar().showMessage("Сохранено: " + path if ok else "Ошибка сохранения", 5000)

    def paste_clipboard(self, *a):
        img = QApplication.clipboard().image()
        if img.isNull():
            self.statusBar().showMessage("В буфере нет изображения", 3000); return
        self._stop_slide()
        self.items = [{"type": "mem", "pix": QPixmap.fromImage(img),
                       "path": "", "page": 0, "name": "Буфер обмена"}]
        self.idx = 0; self.folder = None
        self.stack.setCurrentIndex(1)
        self._build_strip(); self.show_current()

    def trash_current(self, *a):
        if not self.items: return
        it = self.items[self.idx]
        if it["type"] == "mem": return
        if QMessageBox.question(self, "В корзину",
                                f"Переместить в корзину?\n\n{os.path.basename(it['path'])}",
                                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
                                ) != QMessageBox.StandardButton.Yes:
            return
        if not send_to_trash(it["path"]):
            QMessageBox.warning(self, "Ошибка", "Не удалось переместить файл в корзину."); return
        path = it["path"]
        self._stop_slide()
        if self.current_doc and self.current_doc.name == path:
            self.current_doc.close(); self.current_doc = None
        self.items = [x for x in self.items if x["path"] != path]
        for k in list(self.cache):
            if k[0] == path: del self.cache[k]
        for k in list(self.thumbs):
            if k[0] == path: del self.thumbs[k]
        self.statusBar().showMessage(f"В корзине: {os.path.basename(path)}", 5000)
        if not self.items:
            self._raw = self._base = None; self.label.clear()
            self.view.strip.hide(); self.stack.setCurrentIndex(0); return
        self.idx = min(self.idx, len(self.items) - 1)
        self._build_strip(); self.search_changed(self.view.search.text()); self.show_current()

    # ---------------- мышь ----------------
    def eventFilter(self, obj, event):
        if obj is self.scroll.viewport():
            t = event.type()
            if t == QEvent.Type.Wheel:
                self.zoom_at(1.25 if event.angleDelta().y() > 0 else 0.8, event.position().toPoint())
                return True
            if t == QEvent.Type.MouseButtonPress and event.button() == Qt.MouseButton.LeftButton:
                self._arrows_wake()
                if self.zoom is not None and not self._movie:
                    self._drag = True; self._drag_pos = event.position().toPoint()
                    self.scroll.viewport().setCursor(Qt.CursorShape.ClosedHandCursor)
                    return True
            elif t == QEvent.Type.MouseMove:
                if self._drag:
                    d = event.position().toPoint() - self._drag_pos
                    self._drag_pos = event.position().toPoint()
                    self.scroll.horizontalScrollBar().setValue(
                        self.scroll.horizontalScrollBar().value() - d.x())
                    self.scroll.verticalScrollBar().setValue(
                        self.scroll.verticalScrollBar().value() - d.y())
                    return True
                self._arrows_wake()
            elif t == QEvent.Type.MouseButtonRelease and self._drag:
                self._drag = False
                self.scroll.viewport().setCursor(Qt.CursorShape.OpenHandCursor)
                return True
        return super().eventFilter(obj, event)

    def keyPressEvent(self, event):
        k = event.key()
        ctrl = event.modifiers() & Qt.KeyboardModifier.ControlModifier
        shift = event.modifiers() & Qt.KeyboardModifier.ShiftModifier
        if k == Qt.Key.Key_Escape:
            if self.view.searchbar.isVisible(): self.view.searchbar.hide()
            elif self.isFullScreen(): self.toggle_fullscreen()
            else: self.close()
            return
        if self.view.search.hasFocus() and k in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.search_step(-1 if shift else 1); return
        if k in (Qt.Key.Key_Right, Qt.Key.Key_Space, Qt.Key.Key_PageDown): self.next_item()
        elif k in (Qt.Key.Key_Left, Qt.Key.Key_PageUp): self.prev_item()
        elif k == Qt.Key.Key_Home and self.items: self.goto_index(0)
        elif k == Qt.Key.Key_End and self.items: self.goto_index(len(self.items) - 1)
        elif k in (Qt.Key.Key_Plus, Qt.Key.Key_Equal): self.zoom_step(1.25)
        elif k == Qt.Key.Key_Minus: self.zoom_step(0.8)
        elif k == Qt.Key.Key_0: self.fit_view()
        elif k == Qt.Key.Key_BracketLeft: self.fh_btn.toggle()
        elif k == Qt.Key.Key_BracketRight: self.fv_btn.toggle()
        elif k == Qt.Key.Key_R:
            self.rotation = (self.rotation - 90) % 360 if shift else (self.rotation + 90) % 360
            self.apply_view()
        elif k == Qt.Key.Key_Delete: self.trash_current()
        elif k == Qt.Key.Key_V and ctrl: self.paste_clipboard()
        elif k == Qt.Key.Key_S and ctrl: self.export_frame()
        elif k == Qt.Key.Key_C and ctrl and self.items:
            text = self.items[self.idx].get("path", "") if shift else self.items[self.idx]["name"]
            QApplication.clipboard().setText(text)
            self.statusBar().showMessage("Скопировано в буфер обмена", 3000)
        else:
            super().keyPressEvent(event)

    def resizeEvent(self, event):
        super().resizeEvent(event); self.apply_view()

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls(): e.acceptProposedAction()

    def dropEvent(self, e):
        for url in e.mimeData().urls():
            p = url.toLocalFile()
            if os.path.isdir(p): self.load_folder(p); break
            if os.path.isfile(p):
                self.load_folder(os.path.dirname(p), select=os.path.basename(p)); break

    def _context_menu(self, pos):
        m = QMenu(self)
        m.addAction("📁 Открыть папку…", self.open_folder_dialog)
        if self.folder:
            m.addAction("🗔 Показать папку в проводнике",
                        lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(self.folder)))
        if self.items:
            m.addSeparator()
            m.addAction("Копировать имя файла",
                        lambda: QApplication.clipboard().setText(self.items[self.idx]["name"]))
            m.addAction("Копировать полный путь",
                        lambda: QApplication.clipboard().setText(self.items[self.idx].get("path", "")))
            m.addAction("💾 Сохранить как…", self.export_frame)
            m.addAction("🗑 В корзину", self.trash_current)
            m.addSeparator()
            m.addAction("↻ Повернуть", self.rotate_view)
            m.addAction("Вписать (F)", self.fit_view)
            m.addAction("100% (1)", self.actual_size)
            m.addAction("🔍 Поиск (Ctrl+F)", self.toggle_search)
        m.addSeparator()
        m.addAction("📋 Вставить из буфера (Ctrl+V)", self.paste_clipboard)
        m.addAction("⟳ Проверить обновления", lambda: self.check_updates(False))
        m.exec(self.mapToGlobal(pos))

    # ---------------- обновления ----------------
    def check_updates(self, silent=True):
        if self._upd is not None and self._upd.isRunning(): return
        self._upd = UpdateCheck()
        self._upd.result.connect(lambda res: self._on_update_result(res, silent))
        self._upd.start()

    def _on_update_result(self, res, silent):
        if not res["ok"]:
            if not silent:
                QMessageBox.warning(self, "Обновление", f"Не удалось проверить:\n{res['error']}")
            return
        tag = res.get("tag", "")
        if not tag:
            if not silent:
                QMessageBox.information(self, "Обновление",
                                        "Релизов ещё нет — проверка появится после первого релиза.")
            return
        if vtuple(tag) <= vtuple(__version__):
            if not silent:
                QMessageBox.information(self, "Обновление", f"У вас последняя версия ({__version__}).")
            return
        url = pick_asset(res["assets"]) or res["url"] or f"https://github.com/{GITHUB_REPO}/releases"
        if QMessageBox.question(self, "Доступно обновление",
                                f"Доступна версия {tag.lstrip('v')} (у вас {__version__}).\n"
                                "Открыть страницу загрузки?",
                                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
                                ) == QMessageBox.StandardButton.Yes:
            QDesktopServices.openUrl(QUrl(url))

    def closeEvent(self, event):
        self.slide_timer.stop(); self.hide_timer.stop(); self.watch_timer.stop()
        self._stop_movie()
        self.loader.stop(); self.loader.wait(2000)
        if self.current_doc: self.current_doc.close()
        self.settings.setValue("geometry", self.saveGeometry())
        self.settings.setValue("smooth", "1" if self.smooth.isChecked() else "0")
        self.settings.setValue("preload", "1" if self.preload.isChecked() else "0")
        self.settings.setValue("watch", "1" if self.watch_chk.isChecked() else "0")
        if self.folder:
            self.settings.setValue("last_folder", self.folder)
            if self.items:
                self.settings.setValue(f"pos/{self.folder}", self.items[self.idx]["name"])
        super().closeEvent(event)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    start = sys.argv[1] if len(sys.argv) > 1 else None
    v = UniversalViewer(start)
    v.show()
    sys.exit(app.exec())