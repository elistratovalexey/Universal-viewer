from collections import OrderedDict

from PyQt6.QtCore import (Qt, QTimer, QSettings, QUrl, QEvent, QFileSystemWatcher)
from PyQt6.QtGui import QAction, QKeySequence, QDesktopServices
from PyQt6.QtWidgets import (QApplication, QMainWindow, QLabel, QFileDialog, QToolBar,
                             QStackedWidget, QWidget, QVBoxLayout, QHBoxLayout, QFormLayout,
                             QPushButton, QComboBox, QMenu, QStatusBar, QSplitter, QSlider,
                             QSpinBox, QCheckBox, QGroupBox, QScrollArea)

from uv.config import BACKGROUNDS, ORG, APP
from uv.theme import STYLE
from uv.widgets import ViewPage
from uv.workers import Loader
from uv.mixins.library import LibraryMixin
from uv.mixins.view import ViewMixin
from uv.mixins.navigation import NavigationMixin
from uv.mixins.strip import StripMixin
from uv.mixins.updates import UpdatesMixin
from uv.mixins.enhance import EnhanceMixin
from uv.mixins.inspect import InspectMixin
from uv.mixins.organize import OrganizeMixin
from uv.mixins.quality import QualityMixin
from uv.mixins.studio import StudioMixin


class UniversalViewer(QMainWindow, StudioMixin, EnhanceMixin, InspectMixin, OrganizeMixin,
                      QualityMixin, LibraryMixin, ViewMixin, NavigationMixin,
                      StripMixin, UpdatesMixin):
    def __init__(self, start_path=None):
        super().__init__()
        self.setWindowTitle("Universal Viewer")
        self.setStyleSheet(STYLE)
        self.setAcceptDrops(True)
        self.settings = QSettings(ORG, APP)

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

        if start_path and __import__("os").path.isdir(start_path):
            self.load_folder(start_path)
        elif start_path and __import__("os").path.isfile(start_path):
            import os
            self.load_folder(os.path.dirname(start_path), select=os.path.basename(start_path))
        else:
            self.stack.setCurrentIndex(0)

        QTimer.singleShot(1200, lambda: self.check_updates(silent=True))

    def _build_ui(self):
        self.stack = QStackedWidget()
        start = QWidget()
        start.setObjectName("start")
        v = QVBoxLayout(start)
        v.setAlignment(Qt.AlignmentFlag.AlignCenter)
        v.setSpacing(14)
        brand = QLabel("Universal Viewer")
        brand.setObjectName("brand")
        brand.setAlignment(Qt.AlignmentFlag.AlignCenter)
        sub = QLabel("Изображения и PDF · листание всей папки")
        sub.setObjectName("hint")
        sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        b_open = QPushButton("📁  Открыть папку…")
        b_open.setFixedWidth(300)
        b_open.clicked.connect(self.open_folder_dialog)
        v.addWidget(brand)
        v.addWidget(sub)
        v.addSpacing(8)
        v.addWidget(b_open, alignment=Qt.AlignmentFlag.AlignCenter)
        self.recent_box = QVBoxLayout()
        self.recent_box.setSpacing(6)
        v.addLayout(self.recent_box)
        hint = QLabel("или перетащите папку / файл, вставьте из буфера (Ctrl+V)\n\n"
                      "‹ › и ← → — листание · колесо — зум к курсору · зажать ЛКМ — панорама\n"
                      "F — вписать · 1 — 100% · R — поворот · [ ] — отразить · S — слайдшоу\n"
                      "Ctrl+F — поиск · Del — корзина · Ctrl+S — сохранить · P — панель · F11 — полный экран")
        hint.setObjectName("hint")
        hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        v.addSpacing(6)
        v.addWidget(hint)
        self.stack.addWidget(start)
        self._rebuild_recent_buttons()

        self.view = ViewPage(self)
        self.scroll = self.view.scroll
        self.label = self.view.label
        self.scroll.viewport().installEventFilter(self)
        self.stack.addWidget(self.view)

        left = QWidget()
        ll = QVBoxLayout(left)
        ll.setContentsMargins(0, 0, 0, 0)
        ll.addWidget(self.stack)

        self.panel = QScrollArea()
        self.panel.setObjectName("panel")
        self.panel.setWidgetResizable(True)
        self.panel.setMinimumWidth(292)
        self.panel.setMaximumWidth(340)
        host = QWidget()
        host.setObjectName("panel")
        pv = QVBoxLayout(host)
        pv.setContentsMargins(12, 12, 12, 12)
        pv.setSpacing(10)
        cap = QLabel("УПРАВЛЕНИЕ ВИДОМ")
        cap.setObjectName("sect")
        pv.addWidget(cap)

        g_view = QGroupBox("Масштаб и поворот")
        fv = QFormLayout(g_view)
        self.z_slider = QSlider(Qt.Orientation.Horizontal)
        self.z_slider.setRange(5, 1200)
        self.z_slider.setValue(100)
        self.z_slider.valueChanged.connect(self._zoom_slider)
        self.z_value = QLabel("вписано")
        row = QHBoxLayout()
        row.addWidget(self.z_slider, 1)
        row.addWidget(self.z_value)
        fv.addRow(row)
        self.fit_box = QComboBox()
        self.fit_box.addItems(["Вписать целиком", "По ширине", "По высоте", "Вручную"])
        self.fit_box.currentIndexChanged.connect(self._fit_changed)
        fv.addRow("Режим", self.fit_box)
        self.rot_box = QComboBox()
        self.rot_box.addItems(["0°", "90°", "180°", "270°"])
        self.rot_box.currentIndexChanged.connect(self._rot_changed)
        fv.addRow("Поворот", self.rot_box)
        self.bg_box = QComboBox()
        self.bg_box.addItems(list(BACKGROUNDS))
        self.bg_box.currentTextChanged.connect(self._bg_changed)
        fv.addRow("Фон", self.bg_box)
        self.smooth = QCheckBox("Плавное масштабирование")
        self.smooth.setChecked(True)
        self.smooth.toggled.connect(lambda *_: self.apply_view())
        fv.addRow(self.smooth)
        fh = QHBoxLayout()
        self.fh_btn = QPushButton("⇋ Отразить H")
        self.fh_btn.setObjectName("ghost")
        self.fh_btn.setCheckable(True)
        self.fh_btn.toggled.connect(self._flip_changed)
        self.fv_btn = QPushButton("⇵ Отразить V")
        self.fv_btn.setObjectName("ghost")
        self.fv_btn.setCheckable(True)
        self.fv_btn.toggled.connect(self._flip_changed)
        fh.addWidget(self.fh_btn)
        fh.addWidget(self.fv_btn)
        fv.addRow(fh)
        pv.addWidget(g_view)

        g_show = QGroupBox("Показ и листание")
        fs = QFormLayout(g_show)
        self.interval = QSpinBox()
        self.interval.setRange(1, 60)
        self.interval.setSuffix(" с")
        self.interval.setValue(3)
        self.interval.valueChanged.connect(self._interval_changed)
        fs.addRow("Слайдшоу", self.interval)
        self.slide_chk = QCheckBox("Запустить слайдшоу")
        self.slide_chk.toggled.connect(self.toggle_slideshow)
        fs.addRow(self.slide_chk)
        self.filter_box = QComboBox()
        self.filter_box.addItems(["Все файлы", "Изображения", "PDF"])
        self.filter_box.setCurrentIndex(["all", "img", "pdf"].index(self.filter_mode))
        self.filter_box.currentIndexChanged.connect(self._filter_changed)
        fs.addRow("Фильтр", self.filter_box)
        self.arrows_chk = QCheckBox("Стрелки поверх изображения")
        self.arrows_chk.setChecked(True)
        self.arrows_chk.toggled.connect(self._arrows_toggled)
        fs.addRow(self.arrows_chk)
        self.autohide = QCheckBox("Скрывать стрелки в покое")
        self.autohide.toggled.connect(self._arrows_toggled)
        fs.addRow(self.autohide)
        self.preload = QCheckBox("Предзагрузка соседних")
        self.preload.setChecked(True)
        fs.addRow(self.preload)
        self.watch_chk = QCheckBox("Следить за папкой")
        self.watch_chk.setChecked(True)
        fs.addRow(self.watch_chk)
        pv.addWidget(g_show)

        g_strip = QGroupBox("Лента миниатюр")
        fsp = QFormLayout(g_strip)
        self.thumbs_chk = QCheckBox("Показывать ленту")
        self.thumbs_chk.setChecked(True)
        self.thumbs_chk.toggled.connect(self._strip_toggled)
        fsp.addRow(self.thumbs_chk)
        self.thumb_size = QSlider(Qt.Orientation.Horizontal)
        self.thumb_size.setRange(60, 200)
        self.thumb_size.setValue(96)
        self.thumb_size.valueChanged.connect(self._thumb_resized)
        fsp.addRow("Размер", self.thumb_size)
        pv.addWidget(g_strip)

        g_act = QGroupBox("Действия")
        va = QVBoxLayout(g_act)
        b_reset = QPushButton("Сбросить вид")
        b_reset.setObjectName("ghost")
        b_reset.clicked.connect(self.reset_view)
        b_export = QPushButton("💾  Сохранить как…")
        b_export.clicked.connect(self.export_frame)
        b_trash = QPushButton("🗑  В корзину")
        b_trash.setObjectName("danger")
        b_trash.clicked.connect(self.trash_current)
        va.addWidget(b_reset)
        va.addWidget(b_export)
        va.addWidget(b_trash)
        pv.addWidget(g_act)

        g_info = QGroupBox("Файл")
        fi = QVBoxLayout(g_info)
        self.info_name = QLabel("—")
        self.info_name.setWordWrap(True)
        self.info_meta = QLabel("—")
        self.info_meta.setObjectName("hint")
        self.info_meta.setWordWrap(True)
        fi.addWidget(self.info_name)
        fi.addWidget(self.info_meta)
        pv.addWidget(g_info)
        pv.addStretch(1)
        self.panel.setWidget(host)

        split = QSplitter(Qt.Orientation.Horizontal)
        split.addWidget(left)
        split.addWidget(self.panel)
        split.setStretchFactor(0, 1)
        split.setStretchFactor(1, 0)
        split.setSizes([960, 300])
        self.setCentralWidget(split)

        self.setStatusBar(QStatusBar())
        self.status_info = QLabel("")
        self.statusBar().addPermanentWidget(self.status_info)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self._context_menu)

    def _make_toolbar(self):
        tb = QToolBar("Главная")
        tb.setMovable(False)
        self.addToolBar(tb)

        def act(text, slot, sc=None, check=False):
            a = QAction(text, self)
            a.triggered.connect(slot)
            if sc:
                a.setShortcut(QKeySequence(sc))
            if check:
                a.setCheckable(True)
            tb.addAction(a)
            return a

        act("📁 Открыть", self.open_folder_dialog, "O")
        self.recent_action = QAction("⏱ Недавние", self)
        self.recent_menu = QMenu(self)
        self.recent_action.setMenu(self.recent_menu)
        tb.addAction(self.recent_action)
        self._rebuild_recent_menu()
        tb.addSeparator()
        act("◀", self.prev_item)
        act("▶", self.next_item)
        tb.addSeparator()
        act("−", lambda *a: self.zoom_step(0.8))
        act("+", lambda *a: self.zoom_step(1.25))
        act("Вписать", self.fit_view, "F")
        act("100%", self.actual_size, "1")
        act("↻", self.rotate_view, "R")
        self.slide_action = act("▶ Слайдшоу", self._slide_action, "S", True)
        act("🔍 Поиск", self.toggle_search, "Ctrl+F")
        self.panel_action = act("☰ Панель", self.toggle_panel, "P", True)
        act("⛶", self.toggle_fullscreen, "F11")
        act("✨ HQ", self.toggle_hq, "H", True)
        act("⌨ Клавиши", self.help_dialog, "F1")
        act("⟳ Обновления", lambda *a: self.check_updates(False), "U")
        tb.addSeparator()
        act("⇄ Разворот", self.toggle_spread, "D", True)
        act("◐ Инверсия", self.toggle_invert, "I", True)
        act("✂ Поля", self.toggle_autocrop, None, True)
        act("★", self.bookmark_toggle, "B")
        act("📚 Закладки", self.bookmarks_dialog)
        act("# Страница", self.goto_dialog, "G")
        act("🔎 В PDF", self.pdf_search_dialog, "Ctrl+Shift+F")
        act("📑 Оглавление", self.toc_dialog)
        act("⇇ Манга RTL", self.toggle_rtl, "M", True)
        act("📦 Экспорт страниц", self.batch_export)
        self.tools_action = QAction("🧰 Инструменты", self)
        tm = QMenu(self)

        def madd(text, slot, sc=None):
            a = QAction(text, self)
            a.triggered.connect(slot)
            if sc:
                a.setShortcut(QKeySequence(sc))
            tm.addAction(a)
            return a

        madd("ℹ EXIF / метаданные", self.exif_dialog, "E")
        madd("📊 Гистограмма", self.histogram_dialog)
        madd("▦ Сетка третей", self.toggle_grid)
        madd("🗺 Мини-карта", self.toggle_minimap)
        tm.addSeparator()
        madd("🅰🅱 Закрепить кадр A", self.ab_pin, "Ctrl+Tab")
        madd("🅰🅱 Переключить A/B", self.ab_toggle, "Tab")
        madd("🌗 Светлая / тёмная тема", self.toggle_theme)
        madd("🌊 Плавные переходы", self.toggle_fade)
        tm.addSeparator()
        madd("★ Фильтр по рейтингу", self.rating_filter_dialog)
        madd("📥 Выбрать папку-приёмник", self.choose_target)
        madd("⧉ Копировать в приёмник", self.quick_copy, "Ctrl+K")
        madd("➡ Переместить в приёмник", self.quick_move, "Ctrl+M")
        tm.addSeparator()
        madd("✏ Переименовать", self.rename_current, "F2")
        madd("✏✏ Пакетное переименование", self.batch_rename)
        madd("🖨 Печать", self.print_current, "Ctrl+P")
        madd("🗂 Контактный лист", self.contact_sheet)
        madd("👯 Поиск дубликатов", self.duplicates_dialog)
        tm.addSeparator()
        madd("📕 Собрать PDF из изображений", self.build_pdf)
        madd("🔄 Пакетная конвертация", self.batch_convert)
        madd("📄 Копировать текст PDF", self.copy_page_text)
        madd("🔎 Поиск по всем PDF", self.search_all_pdfs)
        madd("🔀 Случайный порядок", self.toggle_shuffle)
        self.tools_action.setMenu(tm)
        tb.addAction(self.tools_action)
        self.addActions(tm.actions())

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
        self.panel.setVisible(show_panel)
        self.panel_action.setChecked(show_panel)
        self._bg_changed(self.bg_box.currentText())
        if self.settings.value("light", "0") == "1":
            self.toggle_theme(True)

    def eventFilter(self, obj, event):
        if obj is self.scroll.viewport():
            t = event.type()
            if t == QEvent.Type.Wheel:
                self.zoom_at(1.25 if event.angleDelta().y() > 0 else 0.8,
                             event.position().toPoint())
                return True
            if t == QEvent.Type.MouseButtonPress and event.button() == Qt.MouseButton.LeftButton:
                self._arrows_wake()
                if self.zoom is not None and not self._movie:
                    self._drag = True
                    self._drag_pos = event.position().toPoint()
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
                self._probe(event.position().toPoint(), event.modifiers())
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
            if self.view.searchbar.isVisible():
                self.view.searchbar.hide()
            elif self.isFullScreen():
                self.toggle_fullscreen()
            else:
                self.close()
            return
        if self.view.search.hasFocus() and k in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.search_step(-1 if shift else 1)
            return
        if k in (Qt.Key.Key_Right, Qt.Key.Key_Space, Qt.Key.Key_PageDown):
            self.next_item()
        elif k in (Qt.Key.Key_Left, Qt.Key.Key_PageUp):
            self.prev_item()
        elif k == Qt.Key.Key_Home and self.items:
            self.goto_index(0)
        elif k == Qt.Key.Key_End and self.items:
            self.goto_index(len(self.items) - 1)
        elif k in (Qt.Key.Key_Plus, Qt.Key.Key_Equal):
            self.zoom_step(1.25)
        elif k == Qt.Key.Key_Minus:
            self.zoom_step(0.8)
        elif k == Qt.Key.Key_0:
            self.fit_view()
        elif k == Qt.Key.Key_BracketLeft:
            self.fh_btn.toggle()
        elif k == Qt.Key.Key_BracketRight:
            self.fv_btn.toggle()
        elif k == Qt.Key.Key_R:
            self.rotation = (self.rotation - 90) % 360 if shift else (self.rotation + 90) % 360
            self.apply_view()
        elif ctrl and k in (Qt.Key.Key_0, Qt.Key.Key_1, Qt.Key.Key_2,
                            Qt.Key.Key_3, Qt.Key.Key_4, Qt.Key.Key_5):
            self.set_rating(k - Qt.Key.Key_0)
        elif k == Qt.Key.Key_Tab and ctrl:
            self.ab_pin()
        elif k == Qt.Key.Key_Tab:
            self.ab_toggle()
        elif k == Qt.Key.Key_Delete:
            self.trash_current()
        elif k == Qt.Key.Key_V and ctrl:
            self.paste_clipboard()
        elif k == Qt.Key.Key_S and ctrl:
            self.export_frame()
        elif k == Qt.Key.Key_C and ctrl and self.items:
            text = self.items[self.idx].get("path", "") if shift else self.items[self.idx]["name"]
            QApplication.clipboard().setText(text)
            self.statusBar().showMessage("Скопировано в буфер обмена", 3000)
        else:
            super().keyPressEvent(event)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.apply_view()

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        import os
        for url in e.mimeData().urls():
            p = url.toLocalFile()
            if os.path.isdir(p):
                self.load_folder(p)
                break
            if os.path.isfile(p):
                self.load_folder(os.path.dirname(p), select=os.path.basename(p))
                break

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

    def closeEvent(self, event):
        self.slide_timer.stop()
        self.hide_timer.stop()
        self.watch_timer.stop()
        self._stop_movie()
        self.loader.stop()
        self.loader.wait(2000)
        if self.current_doc:
            self.current_doc.close()
        self.settings.setValue("geometry", self.saveGeometry())
        self.settings.setValue("smooth", "1" if self.smooth.isChecked() else "0")
        self.settings.setValue("preload", "1" if self.preload.isChecked() else "0")
        self.settings.setValue("watch", "1" if self.watch_chk.isChecked() else "0")
        if self.folder:
            self.settings.setValue("last_folder", self.folder)
            if self.items:
                self.settings.setValue(f"pos/{self.folder}", self.items[self.idx]["name"])
        super().closeEvent(event)
