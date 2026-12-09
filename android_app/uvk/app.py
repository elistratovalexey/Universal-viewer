import io
import os
import threading
import urllib.error
import urllib.request
import json

from kivy.app import App
from kivy.clock import Clock
from kivy.core.image import Image as CoreImage
from kivy.core.window import Window
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.filechooser import FileChooserListView
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.scrollview import ScrollView
from kivy.uix.screenmanager import ScreenManager, FadeTransition
from kivy.uix.spinner import Spinner
from kivy.uix.textinput import TextInput
from kivy.utils import platform

from uvk import config
from uvk.config import (BG, SURFACE, ACCENT, CYAN, TEXT, MUTED, ZOOM_MAX,
                        FULL_MAX_W, THUMB_W, STRIP_MAX, SORTS,
                        API_URL, TAGS_URL, RELEASES_URL)
from uvk.helpers import (styled, human, vtuple, keep_screen, immersive,
                         copy_text, open_url, has_all_files, request_all_files,
                         check_legacy_permission)
from uvk.media import scan, image_bytes, thumb_bytes, rotate_bytes, TextureCache
from uvk.pdf import AndroidPdf, DesktopPdf
from uvk.screens import StartScreen, ViewScreen
from uvk.store import Store


class ViewerApp(App):
    title = "Universal Viewer"

    def build(self):
        Window.clearcolor = BG
        self.store = Store(self.user_data_dir)
        self.pdf = AndroidPdf() if platform == "android" else DesktopPdf()
        self.cache = TextureCache()
        self.items, self.idx, self.folder = [], 0, None
        self.scale = 1.0
        self.rotation = 0
        self.popup = None
        self.slide_event = None
        self.thumb_queue = []
        self.thumb_buttons = {}
        self.sm = ScreenManager(transition=FadeTransition(duration=0.15))
        self.start = StartScreen(self, name="start")
        self.view = ViewScreen(self, name="view")
        self.sm.add_widget(self.start)
        self.sm.add_widget(self.view)
        Window.bind(on_keydown=self._on_key)
        return self.sm

    def on_start(self):
        self.start.refresh()
        self.sm.current = "start"
        Clock.schedule_interval(self._thumb_tick, 0.05)
        Clock.schedule_once(lambda dt: self.check_updates(silent=True), 2.5)

    def on_stop(self):
        self.pdf.close()
        keep_screen(False)

    # ---------- настройки ----------
    def prefs_strip(self):
        return self.store.get("strip", True)

    def prefs_sort(self):
        return self.store.get("sort", "Имя")

    def prefs_interval(self):
        return int(self.store.get("interval", 3))

    # ---------- доступ ----------
    def ensure_permission(self):
        if platform != "android":
            return True
        if has_all_files():
            return True
        from jnius import autoclass
        if autoclass("android.os.Build$VERSION").SDK_INT >= 30:
            request_all_files()
            self.message("Включите «Доступ ко всем файлам», вернитесь назад и нажмите «Папка» снова.")
            return False
        return check_legacy_permission()

    # ---------- папки ----------
    def open_folder(self, *a):
        if not self.ensure_permission():
            return
        start = self.folder or (self.store.recent()[:1] or ["/storage/emulated/0"])[0]
        if not os.path.isdir(start):
            start = os.path.expanduser("~")
        box = BoxLayout(orientation="vertical", padding=dp(8), spacing=dp(8))
        chooser = FileChooserListView(
            path=start, dirselect=True,
            filters=[lambda f, n: os.path.isdir(os.path.join(f, n))])
        row = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(8))
        ok = styled(Button(text="Открыть"))
        cancel = styled(Button(text="Отмена"), color=SURFACE)
        row.add_widget(cancel)
        row.add_widget(ok)
        box.add_widget(chooser)
        box.add_widget(row)
        self.popup = Popup(title="Папка", content=box, size_hint=(0.96, 0.9),
                           separator_color=CYAN, background_color=SURFACE)
        cancel.bind(on_release=self.popup.dismiss)

        def do_open(*_):
            path = chooser.selection[0] if chooser.selection else chooser.path
            self.popup.dismiss()
            self.load_folder(path)

        ok.bind(on_release=do_open)
        self.popup.open()

    def open_recent(self, path):
        if self.ensure_permission():
            self.load_folder(path)

    def load_folder(self, folder):
        self.stop_slideshow()
        self.pdf.close()
        self.cache.clear()
        self.thumb_queue = []
        items = scan(folder, self.pdf, self.prefs_sort())
        self.pdf.close()
        if not items:
            self.message("В папке нет изображений или PDF.")
            return
        self.folder = folder
        self.items = items
        self.idx = 0
        target = self.store.get_pos(folder)
        for i, it in enumerate(items):
            if it["name"] == target:
                self.idx = i
                break
        self.store.push_recent(folder)
        self.start.refresh()
        self.sm.current = "view"
        self.build_strip()
        self.show_current()

    # ---------- лента ----------
    def build_strip(self):
        v = self.view
        v.strip.clear_widgets()
        self.thumb_buttons = {}
        self.thumb_queue = []
        if not self.prefs_strip() or len(self.items) > STRIP_MAX:
            v.strip_scroll.height = 0
            v.strip_scroll.opacity = 0
            return
        v.strip_scroll.height = dp(96)
        v.strip_scroll.opacity = 1
        tdir = os.path.join(self.user_data_dir, "thumbs")
        os.makedirs(tdir, exist_ok=True)
        self.tdir = tdir
        for i, it in enumerate(self.items):
            b = Button(text=str(i + 1), size_hint=(None, 1), width=dp(88),
                       background_normal="", background_down="",
                       background_color=SURFACE, color=MUTED, font_size=dp(11),
                       border=(0, 0, 0, 0))
            b.bind(on_release=lambda _b, g=i: self.goto_index(g))
            v.strip.add_widget(b)
            self.thumb_buttons[i] = b
            self.thumb_queue.append(i)

    def _thumb_tick(self, dt):
        if not self.thumb_queue:
            return
        for _ in range(2):
            if not self.thumb_queue:
                break
            near = min(self.thumb_queue, key=lambda i: abs(i - self.idx))
            self.thumb_queue.remove(near)
            it = self.items[near]
            b = self.thumb_buttons.get(near)
            if b is None:
                continue
            fn = os.path.join(self.tdir, "{}_{}.png".format(abs(hash((it["path"], it["page"]))), near))
            if os.path.exists(fn):
                b.background_normal = fn
                b.background_down = fn
                b.text = ""
                continue
            try:
                if it["type"] == "img":
                    data, _ext = thumb_bytes(it["path"])
                else:
                    data = self.pdf.page_bytes(it["path"], it["page"], THUMB_W)
                with open(fn, "wb") as f:
                    f.write(data)
                b.background_normal = fn
                b.background_down = fn
                b.text = ""
            except Exception:
                pass

    def highlight_strip(self):
        for i, b in self.thumb_buttons.items():
            b.background_color = ACCENT if i == self.idx else SURFACE
        b = self.thumb_buttons.get(self.idx)
        if b and self.view.strip.width > 0:
            frac = max(0.0, min(1.0, (b.x - self.view.strip.x) / max(1, self.view.strip.width)))
            self.view.strip_scroll.scroll_x = frac

    # ---------- показ ----------
    def current_bytes(self, item):
        if item["type"] == "img":
            return image_bytes(item["path"], FULL_MAX_W, self.rotation)
        data = self.pdf.page_bytes(item["path"], item["page"], FULL_MAX_W)
        if self.rotation:
            data, _ = rotate_bytes(data, "png", self.rotation)
        return data, "png"

    def show_current(self):
        v = self.view
        if not self.items:
            return
        self.scale = 1.0
        self.set_scroll(False)
        item = self.items[self.idx]
        key = (item["path"], item["page"], self.rotation)
        tex = self.cache.get(key)
        if tex is None:
            try:
                data, ext = self.current_bytes(item)
                tex = CoreImage(io.BytesIO(data), ext=ext).texture
                self.cache.put(key, tex)
            except Exception as e:
                v.title.text = "Ошибка: {}".format(e)
                return
        v.image.texture = tex
        v.image.source = ""
        v.title.text = item["name"]
        v.counter.text = "{} / {}".format(self.idx + 1, len(self.items))
        v.b_prev.disabled = self.idx == 0
        v.b_next.disabled = self.idx >= len(self.items) - 1
        self.sync_image_size()
        self.highlight_strip()
        if self.folder:
            self.store.set_pos(self.folder, item["name"])

    def sync_image_size(self):
        v = self.view
        if self.scale <= 1.01 or v.image.texture is None:
            v.image.fit_mode = "contain"
            v.image.size = v.scroll.size
            return
        v.image.fit_mode = "fill"
        tw, th = v.image.texture_size
        if tw > 0:
            w = v.scroll.width * self.scale
            v.image.size = (w, th * w / tw)
        else:
            v.image.size = v.scroll.size

    def set_scroll(self, on):
        self.view.scroll.do_scroll_x = on
        self.view.scroll.do_scroll_y = on

    def set_scale(self, s):
        self.scale = max(1.0, min(ZOOM_MAX, float(s)))
        self.set_scroll(self.scale > 1.01)
        self.sync_image_size()

    def toggle_zoom(self):
        self.set_scale(2.5 if self.scale <= 1.01 else 1.0)

    def rotate(self):
        self.rotation = (self.rotation + 90) % 360
        self.show_current()

    # ---------- навигация ----------
    def goto_index(self, i):
        if 0 <= i < len(self.items):
            self.idx = i
            self.show_current()

    def next_item(self, *a):
        if self.items and self.idx < len(self.items) - 1:
            self.idx += 1
            self.show_current()

    def prev_item(self, *a):
        if self.items and self.idx > 0:
            self.idx -= 1
            self.show_current()

    def _on_key(self, window, key, scancode, codepoint, modifiers):
        if key in (275, 32):
            self.next_item()
            return True
        if key == 276:
            self.prev_item()
            return True
        if key == 27:
            if self.sm.current == "view":
                self.stop_slideshow()
                self.sm.current = "start"
                return True
        return False

    # ---------- слайдшоу ----------
    def start_slideshow(self):
        self.stop_slideshow()
        keep_screen(True)
        self.slide_event = Clock.schedule_interval(
            lambda dt: self.goto_index((self.idx + 1) % max(1, len(self.items))),
            self.prefs_interval())

    def stop_slideshow(self):
        if self.slide_event:
            self.slide_event.cancel()
            self.slide_event = None
            keep_screen(False)

    # ---------- диалоги ----------
    def message(self, text):
        box = BoxLayout(orientation="vertical", padding=dp(12), spacing=dp(10))
        box.add_widget(Label(text=text, color=TEXT))
        ok = styled(Button(text="OK", size_hint_y=None, height=dp(44)))
        box.add_widget(ok)
        p = Popup(title="Universal Viewer", content=box, size_hint=(0.88, 0.4),
                  separator_color=CYAN, background_color=SURFACE)
        ok.bind(on_release=p.dismiss)
        p.open()

    def info_dialog(self):
        if not self.items:
            return
        it = self.items[self.idx]
        try:
            size = human(os.path.getsize(it["path"]))
        except Exception:
            size = "?"
        tex = self.view.image.texture
        dims = "{}×{}".format(tex.width, tex.height) if tex else "?"
        text = "{}\n{}\n{}\nПоворот: {}°".format(it["name"], size, dims, self.rotation)
        box = BoxLayout(orientation="vertical", padding=dp(12), spacing=dp(8))
        box.add_widget(Label(text=text, color=TEXT, halign="center"))
        row = BoxLayout(size_hint_y=None, height=dp(46), spacing=dp(6))
        b_rot = styled(Button(text="↻ Повернуть"))
        b_copy = styled(Button(text="Копировать путь"), color=SURFACE)
        b_close = styled(Button(text="Закрыть"), color=SURFACE)
        row.add_widget(b_rot); row.add_widget(b_copy); row.add_widget(b_close)
        box.add_widget(row)
        p = Popup(title="Файл", content=box, size_hint=(0.9, 0.5),
                  separator_color=CYAN, background_color=SURFACE)
        b_rot.bind(on_release=lambda *a: (p.dismiss(), self.rotate()))
        b_copy.bind(on_release=lambda *a: (copy_text(it["path"]), p.dismiss()))
        b_close.bind(on_release=p.dismiss)
        p.open()

    def search_dialog(self):
        if not self.items:
            return
        box = BoxLayout(orientation="vertical", padding=dp(8), spacing=dp(8))
        inp = TextInput(hint_text="Имя файла…", multiline=False, size_hint_y=None, height=dp(44))
        sv = ScrollView()
        lst = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(4))
        lst.bind(minimum_height=lst.setter("height"))
        sv.add_widget(lst)
        box.add_widget(inp)
        box.add_widget(sv)
        p = Popup(title="Поиск", content=box, size_hint=(0.94, 0.8),
                  separator_color=CYAN, background_color=SURFACE)

        def refill(*_):
            lst.clear_widgets()
            q = inp.text.strip().lower()
            if not q:
                return
            hits = [i for i, it in enumerate(self.items) if q in it["name"].lower()][:100]
            for i in hits:
                b = styled(Button(text=self.items[i]["name"], size_hint_y=None,
                                  height=dp(42), halign="left"), color=SURFACE, size=12)
                b.bind(on_release=lambda _b, g=i: (p.dismiss(), self.goto_index(g)))
                lst.add_widget(b)

        inp.bind(text=refill)
        p.open()
        Clock.schedule_once(lambda dt: setattr(inp, "focus", True), 0.2)

    def settings_dialog(self):
        box = BoxLayout(orientation="vertical", padding=dp(12), spacing=dp(10))
        row1 = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(8))
        row1.add_widget(Label(text="Сортировка", color=TEXT))
        sp_sort = Spinner(text=self.prefs_sort(), values=SORTS,
                          background_normal="", background_color=SURFACE, color=TEXT)
        row1.add_widget(sp_sort)
        row2 = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(8))
        row2.add_widget(Label(text="Слайдшоу, с", color=TEXT))
        sp_int = Spinner(text=str(self.prefs_interval()), values=["2", "3", "5", "10", "20"],
                         background_normal="", background_color=SURFACE, color=TEXT)
        row2.add_widget(sp_int)
        row3 = BoxLayout(size_hint_y=None, height=dp(46), spacing=dp(6))
        b_strip = styled(Button(text="Лента: " + ("вкл" if self.prefs_strip() else "выкл")), color=SURFACE)
        b_slide = styled(Button(text="Слайдшоу"), color=ACCENT)
        b_imm = styled(Button(text="Иммерсив"), color=SURFACE)
        row3.add_widget(b_strip); row3.add_widget(b_slide); row3.add_widget(b_imm)
        close = styled(Button(text="Закрыть", size_hint_y=None, height=dp(44)), color=SURFACE)
        box.add_widget(row1); box.add_widget(row2); box.add_widget(row3)
        box.add_widget(Label(text="Тап по картинке скрывает панели", color=MUTED, font_size=dp(12)))
        box.add_widget(close)
        p = Popup(title="Настройки", content=box, size_hint=(0.92, 0.62),
                  separator_color=CYAN, background_color=SURFACE)

        def apply_sort(spinner, text):
            self.store.set("sort", text)
            if self.folder:
                p.dismiss()
                self.load_folder(self.folder)

        sp_sort.bind(text=apply_sort)
        sp_int.bind(text=lambda s, t: self.store.set("interval", int(t)))

        def toggle_strip(*_):
            val = not self.prefs_strip()
            self.store.set("strip", val)
            b_strip.text = "Лента: " + ("вкл" if val else "выкл")
            self.build_strip()
            self.highlight_strip()

        b_strip.bind(on_release=toggle_strip)
        b_slide.bind(on_release=lambda *a: (p.dismiss(), self.start_slideshow()))
        b_imm.bind(on_release=lambda *a: (p.dismiss(), immersive(True), self.view.set_chrome(False)))
        close.bind(on_release=p.dismiss)
        p.open()

    # ---------- обновления ----------
    def check_updates_manual(self):
        self.check_updates(silent=False)

    def check_updates(self, silent=True):
        threading.Thread(target=self._fetch_update, args=(silent,), daemon=True).start()

    def _get(self, url):
        req = urllib.request.Request(url, headers={
            "User-Agent": "UniversalViewer/{}".format(config.APP_VERSION),
            "Accept": "application/vnd.github+json"})
        with urllib.request.urlopen(req, timeout=10) as r:
            return json.load(r)

    def _fetch_update(self, silent):
        tag, url, assets = "", "", []
        try:
            data = self._get(API_URL)
            tag = data.get("tag_name", "")
            url = data.get("html_url", "")
            assets = data.get("assets", [])
        except urllib.error.HTTPError as e:
            if e.code != 404:
                if not silent:
                    Clock.schedule_once(lambda dt: self.message("Ошибка проверки: HTTP {}".format(e.code)), 0)
                return
            try:
                tags = self._get(TAGS_URL)
                names = [t.get("name", "") for t in tags if t.get("name")]
                tag = max(names, key=vtuple) if names else ""
            except Exception:
                tag = ""
        except Exception as e:
            if not silent:
                Clock.schedule_once(lambda dt: self.message("Не удалось проверить:\n{}".format(e)), 0)
            return
        if not tag:
            if not silent:
                Clock.schedule_once(lambda dt: self.message("Релизов ещё нет."), 0)
            return
        if vtuple(tag) <= vtuple(config.APP_VERSION):
            if not silent:
                Clock.schedule_once(lambda dt: self.message(
                    "У вас последняя версия ({}).".format(config.APP_VERSION)), 0)
            return
        link = url or RELEASES_URL
        for a in assets:
            if a.get("name", "").lower().endswith(".apk"):
                link = a.get("browser_download_url")
                break
        Clock.schedule_once(lambda dt: self._update_popup(tag, link), 0)

    def _update_popup(self, tag, url):
        box = BoxLayout(orientation="vertical", padding=dp(12), spacing=dp(10))
        box.add_widget(Label(text="Доступна версия {}\n(у вас {})".format(
            tag.lstrip("v"), config.APP_VERSION), color=TEXT))
        row = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(8))
        later = styled(Button(text="Позже"), color=SURFACE)
        get = styled(Button(text="Скачать"))
        row.add_widget(later); row.add_widget(get)
        box.add_widget(row)
        p = Popup(title="Обновление", content=box, size_hint=(0.88, 0.42),
                  separator_color=CYAN, background_color=SURFACE)
        later.bind(on_release=p.dismiss)
        get.bind(on_release=lambda *a: (p.dismiss(), open_url(url)))
        p.open()
