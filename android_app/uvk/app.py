import io
import json
import os
import threading
import urllib.error
import urllib.request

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
from kivy.uix.screenmanager import Screen, ScreenManager, FadeTransition
from kivy.uix.scrollview import ScrollView
from kivy.uix.spinner import Spinner
from kivy.uix.textinput import TextInput
from kivy.utils import platform

try:
    from jnius import autoclass
except Exception:
    autoclass = None

from uvk import config
from uvk.config import (BG, SURFACE, ACCENT, CYAN, TEXT, MUTED, ZOOM_MAX, FULL_MAX_W,
                        HQ_MAX_W, THUMB_W, STRIP_MAX, SORTS, API_URL, TAGS_URL,
                        RELEASES_URL, GALLERY_REQ)
from uvk.helpers import (styled, human, vtuple, keep_screen, immersive, copy_text, set_fit,
                         open_url, has_all_files, request_all_files,
                         check_legacy_permission, set_brightness, vibrate)
from uvk.media import (scan, image_bytes, thumb_bytes, rotate_bytes, TextureCache,
                       cbz_bytes, exif_summary)
from uvk.pdf import AndroidPdf, DesktopPdf
from uvk.screens import StartScreen, ViewScreen
from uvk.store import Store
from uvk.enhance import Enhance
try:
    from core.transforms import spread as spread_bytes
except Exception:
    spread_bytes = None


class ViewerApp(App):
    title = "Universal Viewer"

    # ---------------- жизненный цикл ----------------
    def build(self):
        try:
            return self._build_impl()
        except Exception as e:
            return self._crash_screen(e)

    def _build_impl(self):
        Window.clearcolor = BG
        self.store = Store(self.user_data_dir)
        self.pdf = AndroidPdf() if platform == "android" else DesktopPdf()
        self.cache = TextureCache()
        self.items, self.idx, self.folder = [], 0, None
        self.scale, self.rotation = 1.0, 0
        self.popup = None
        self.slide_event = None
        self.thumb_queue, self.thumb_buttons = [], {}
        self.brightness = 0.6
        self._upd_busy = False
        self._upd_ready = False
        self._upd_result = None
        self.enh = Enhance(self)
        self.sm = ScreenManager(transition=FadeTransition(duration=0.15))
        self.start = StartScreen(self, name="start")
        self.view = ViewScreen(self, name="view")
        self.sm.add_widget(self.start)
        self.sm.add_widget(self.view)
        Window.bind(on_keydown=self._on_key)
        return self.sm

    def on_start(self):
        try:
            self._on_start_impl()
        except Exception as e:
            self._show_crash(e)

    def _on_start_impl(self):
        self.start.refresh()
        self.sm.current = "start"
        Clock.schedule_interval(self._thumb_tick, 0.05)
        Clock.schedule_interval(self._poll_updates, 0.25)
        Clock.schedule_once(lambda dt: self.check_updates(silent=True), 2.5)

    def on_resume(self):
        try:
            if platform == "android" and has_all_files():
                last = (self.store.recent() or [None])[0]
                if last and self.sm.current == "start":
                    self.load_folder(last)
            self.start.refresh()
        except Exception:
            pass

    def on_stop(self):
        self.pdf.close()
        keep_screen(False)

    # ---------------- настройки ----------------
    def prefs_strip(self):
        return self.store.get("strip", True)

    def prefs_sort(self):
        return self.store.get("sort", "Имя")

    def prefs_interval(self):
        return int(self.store.get("interval", 3))

    def set_brightness(self, v):
        self.brightness = max(0.02, min(1.0, float(v)))
        set_brightness(self.brightness)

    # ---------------- доступ ----------------
    def ensure_permission(self):
        if platform != "android":
            return True
        if has_all_files():
            return True
        if autoclass and autoclass("android.os.Build$VERSION").SDK_INT >= 30:
            request_all_files()
            self.message("Включите «Доступ ко всем файлам», вернитесь назад — папка откроется сама.")
            return False
        return check_legacy_permission()

    def request_files(self, *a):
        if platform != "android":
            return
        if autoclass and autoclass("android.os.Build$VERSION").SDK_INT >= 30:
            request_all_files()
            self.message("Включите тумблер «Доступ ко всем файлам» и вернитесь назад.")
        else:
            check_legacy_permission()

    # ---------------- папки ----------------
    def open_folder(self, *a):
        if not self.ensure_permission():
            return
        start = self.folder or (self.store.recent() or ["/storage/emulated/0"])[0]
        if not os.path.isdir(start):
            start = os.path.expanduser("~")
        box = BoxLayout(orientation="vertical", padding=dp(8), spacing=dp(8))
        chooser = FileChooserListView(
            path=start, dirselect=True,
            filters=[lambda f, n: os.path.isdir(os.path.join(f, n))])
        row = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(8))
        ok = styled(Button(text="Открыть"))
        cancel = styled(Button(text="Отмена"), color=SURFACE)
        row.add_widget(cancel); row.add_widget(ok)
        box.add_widget(chooser); box.add_widget(row)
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

    def load_folder(self, folder, select=None):
        self.stop_slideshow()
        self.pdf.close()
        self.cache.clear()
        self.thumb_queue = []
        items = scan(folder, self.pdf, self.prefs_sort())
        self.pdf.close()
        if not items:
            self.message("В папке нет изображений, PDF или CBZ.")
            return
        self.folder, self.items, self.idx = folder, items, 0
        target = select or self.store.get_pos(folder)
        for i, it in enumerate(items):
            if it["name"] == target:
                self.idx = i
                break
        self.store.push_recent(folder)
        self.start.refresh()
        self.sm.current = "view"
        self.build_strip()
        self.show_current()

    # ---------------- галерея ----------------
    def open_gallery(self, *a):
        if platform != "android":
            self.message("Доступно только на Android")
            return
        from android import activity
        intent = autoclass("android.content.Intent")
        media = autoclass("android.provider.MediaStore$Images$Media")
        it = intent(intent.ACTION_PICK)
        it.setDataAndType(media.EXTERNAL_CONTENT_URI, "image/*")
        activity.bind(on_activity_result=self._gallery_result)
        autoclass("org.kivy.android.PythonActivity").mActivity.startActivityForResult(it, GALLERY_REQ)

    def _gallery_result(self, request, result, data):
        try:
            from android import activity
            activity.unbind(on_activity_result=self._gallery_result)
        except Exception:
            pass
        if request != GALLERY_REQ or result != -1 or data is None:
            return
        uri = data.getData()
        path = self._uri_to_path(uri) or self._copy_uri(uri)
        if path:
            self.load_folder(os.path.dirname(path), select=os.path.basename(path))
        else:
            self.message("Не удалось открыть выбранное изображение")

    def _uri_to_path(self, uri):
        try:
            ctx = autoclass("org.kivy.android.PythonActivity").mActivity
            cur = ctx.getContentResolver().query(uri, None, None, None, None)
            if cur is None:
                return None
            idx = cur.getColumnIndex("_data")
            val = cur.getString(idx) if idx >= 0 and cur.moveToFirst() else None
            cur.close()
            return val
        except Exception:
            return None

    def _copy_uri(self, uri):
        import time as _t
        try:
            ctx = autoclass("org.kivy.android.PythonActivity").mActivity
            ins = ctx.getContentResolver().openInputStream(uri)
            d = os.path.join(self.user_data_dir, "gallery")
            os.makedirs(d, exist_ok=True)
            out = os.path.join(d, "picked_{}.jpg".format(int(_t.time())))
            with open(out, "wb") as f:
                while True:
                    chunk = ins.read(1 << 16)
                    if not chunk:
                        break
                    f.write(chunk)
            ins.close()
            return out
        except Exception:
            return None

    # ---------------- лента миниатюр ----------------
    def build_strip(self):
        v = self.view
        v.strip.clear_widgets()
        self.thumb_buttons, self.thumb_queue = {}, []
        if not self.prefs_strip() or len(self.items) > STRIP_MAX:
            v.strip_scroll.height = 0
            v.strip_scroll.opacity = 0
            return
        v.strip_scroll.height = dp(96)
        v.strip_scroll.opacity = 1
        self.tdir = os.path.join(self.user_data_dir, "thumbs")
        os.makedirs(self.tdir, exist_ok=True)
        for i, it in enumerate(self.items):
            b = Button(text=str(i + 1), size_hint=(None, 1), width=dp(88),
                       background_normal="", background_down="",
                       background_color=(1, 1, 1, 1), color=MUTED, font_size=dp(11),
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
            fn = os.path.join(self.tdir, "t{}_{}.png".format(
                abs(hash((it["path"], it["page"]))), near))
            if os.path.exists(fn):
                b.background_normal = fn
                b.background_down = fn
                b.text = ""
                continue
            try:
                if it["type"] == "cbz":
                    data, _e = cbz_bytes(it["path"], it["page"], THUMB_W)
                elif it["type"] == "img":
                    data, _e = thumb_bytes(it["path"])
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
            b.background_color = (0.55, 0.82, 1.0, 1) if i == self.idx else (1, 1, 1, 1)
        b = self.thumb_buttons.get(self.idx)
        if b and self.view.strip.width > 0:
            frac = max(0.0, min(1.0, (b.x - self.view.strip.x) / max(1, self.view.strip.width)))
            self.view.strip_scroll.scroll_x = frac

    # ---------------- рендер ----------------
    def _maxw(self):
        return HQ_MAX_W if getattr(self, "hq_on", False) else FULL_MAX_W

    def _page(self, it):
        mw = self._maxw()
        if it["type"] == "cbz":
            return cbz_bytes(it["path"], it["page"], mw, self.rotation)
        if it["type"] == "img":
            try:
                return image_bytes(it["path"], mw, self.rotation,
                                   page=it.get("page", 0))
            except TypeError:
                return image_bytes(it["path"], mw, self.rotation)
        data, ext = self.pdf.page_bytes(it["path"], it["page"], mw), "png"
        if self.rotation:
            data, ext = rotate_bytes(data, "png", self.rotation)
        return data, ext

    def current_bytes(self, item):
        data, ext = self._page(item)
        if getattr(self, "spread_on", False) and spread_bytes and item["type"] in ("pdf", "cbz"):
            nxt = self.idx + 1
            if nxt < len(self.items) and self.items[nxt]["path"] == item["path"]:
                d2, e2 = self._page(self.items[nxt])
                data, ext = spread_bytes(data, d2, ext)
        return self.enh.transform(data, ext)

    def show_current(self):
        v = self.view
        if not self.items:
            return
        self.scale = 1.0
        self.set_scroll(False)
        item = self.items[self.idx]
        key = (item["path"], item["page"], self.rotation,
               getattr(self, "spread_on", False), getattr(self, "invert_on", False),
               getattr(self, "autocrop_on", False), getattr(self, "hq_on", False))
        tex = self.cache.get(key)
        if tex is None:
            try:
                data, ext = self.current_bytes(item)
                tex = CoreImage(io.BytesIO(data), ext=ext).texture
                self.cache.put(key, tex)
            except Exception as e:
                v.title.text = "Ошибка: {}".format(e)
                v.counter.text = "{} / {}".format(self.idx + 1, len(self.items))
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
            set_fit(v.image, "contain")
            v.image.size = v.scroll.size
            return
        set_fit(v.image, "fill")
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

    def toggle_hq(self):
        self.hq_on = not getattr(self, "hq_on", False)
        self.cache.clear()
        self.show_current()

    # ---------------- навигация ----------------
    def goto_index(self, i):
        if 0 <= i < len(self.items):
            self.idx = i
            self.show_current()

    def next_item(self, *a):
        if self.items and self.idx < len(self.items) - 1:
            self.idx += 1
            if getattr(self, "spread_on", False):
                it = self.items[self.idx]
                if it["type"] in ("pdf", "cbz") and it["page"] % 2 == 1 \
                        and self.idx < len(self.items) - 1:
                    self.idx += 1
            vibrate(10)
            self.show_current()

    def prev_item(self, *a):
        if self.items and self.idx > 0:
            self.idx -= 1
            vibrate(10)
            self.show_current()

    def _on_key(self, window, key, scancode, codepoint, modifiers):
        if key in (275, 32):
            self.next_item()
            return True
        if key == 276:
            self.prev_item()
            return True
        if key == 27 and self.sm.current == "view":
            self.stop_slideshow()
            self.sm.current = "start"
            return True
        return False

    # ---------------- слайдшоу ----------------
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

    # ---------------- диалоги ----------------
    def message(self, text):
      try:
        box = BoxLayout(orientation="vertical", padding=dp(12), spacing=dp(10))
        box.add_widget(Label(text=text, color=TEXT))
        ok = styled(Button(text="OK", size_hint_y=None, height=dp(44)))
        box.add_widget(ok)
        p = Popup(title="Universal Viewer", content=box, size_hint=(0.9, 0.45),
                  separator_color=CYAN, background_color=SURFACE)
        ok.bind(on_release=p.dismiss)
        p.open()
      except Exception:
        pass

    def enhance_dialog(self):
        self.enh.dialog()

    def help_dialog(self, *a):
        self.message("Свайп — листание\n"
                     "Двойной тап — зум 2.5x\n"
                     "Щипок — плавный зум\n"
                     "Тап — скрыть панели\n"
                     "Свайп вверх/вниз у ЛЕВОГО края — яркость\n"
                     "⚡ — разворот, ночь, поля, HQ, закладки\n"
                     "⚙ — сортировка, слайдшоу, лента\n"
                     "🖼 — открыть из Галереи")

    def info_dialog(self, *a):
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
        ex = exif_summary(it["path"])
        if ex:
            text += "\n\n" + ex
        box = BoxLayout(orientation="vertical", padding=dp(12), spacing=dp(8))
        box.add_widget(Label(text=text, color=TEXT, halign="center"))
        row = BoxLayout(size_hint_y=None, height=dp(46), spacing=dp(6))
        b_rot = styled(Button(text="↻ Повернуть"))
        b_copy = styled(Button(text="Копировать путь"), color=SURFACE)
        b_close = styled(Button(text="Закрыть"), color=SURFACE)
        row.add_widget(b_rot); row.add_widget(b_copy); row.add_widget(b_close)
        box.add_widget(row)
        p = Popup(title="Файл", content=box, size_hint=(0.92, 0.6),
                  separator_color=CYAN, background_color=SURFACE)
        b_rot.bind(on_release=lambda *x: (p.dismiss(), self.rotate()))
        b_copy.bind(on_release=lambda *x: (copy_text(it["path"]), p.dismiss()))
        b_close.bind(on_release=p.dismiss)
        p.open()

    def search_dialog(self, *a):
        if not self.items:
            return
        box = BoxLayout(orientation="vertical", padding=dp(8), spacing=dp(8))
        inp = TextInput(hint_text="Имя файла…", multiline=False,
                        size_hint_y=None, height=dp(44))
        sv = ScrollView()
        lst = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(4))
        lst.bind(minimum_height=lst.setter("height"))
        sv.add_widget(lst)
        box.add_widget(inp); box.add_widget(sv)
        p = Popup(title="Поиск", content=box, size_hint=(0.94, 0.8),
                  separator_color=CYAN, background_color=SURFACE)

        def refill(*_):
            lst.clear_widgets()
            q = inp.text.strip().lower()
            if not q:
                return
            for i in [i for i, it in enumerate(self.items) if q in it["name"].lower()][:100]:
                b = styled(Button(text=self.items[i]["name"], size_hint_y=None,
                                  height=dp(42)), color=SURFACE, size=12)
                b.bind(on_release=lambda _b, g=i: (p.dismiss(), self.goto_index(g)))
                lst.add_widget(b)

        inp.bind(text=refill)
        p.open()
        Clock.schedule_once(lambda dt: setattr(inp, "focus", True), 0.2)

    def settings_dialog(self, *a):
        box = BoxLayout(orientation="vertical", padding=dp(12), spacing=dp(10))
        r1 = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(8))
        r1.add_widget(Label(text="Сортировка", color=TEXT))
        sp_sort = Spinner(text=self.prefs_sort(), values=SORTS, background_normal="",
                          background_color=SURFACE, color=TEXT)
        r1.add_widget(sp_sort)
        r2 = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(8))
        r2.add_widget(Label(text="Слайдшоу, с", color=TEXT))
        sp_int = Spinner(text=str(self.prefs_interval()), values=["2", "3", "5", "10", "20"],
                         background_normal="", background_color=SURFACE, color=TEXT)
        r2.add_widget(sp_int)
        r3 = BoxLayout(size_hint_y=None, height=dp(46), spacing=dp(6))
        b_strip = styled(Button(text="Лента: " + ("вкл" if self.prefs_strip() else "выкл")),
                           color=SURFACE)
        b_slide = styled(Button(text="Слайдшоу"), color=ACCENT)
        b_imm = styled(Button(text="Иммерсив"), color=SURFACE)
        r3.add_widget(b_strip); r3.add_widget(b_slide); r3.add_widget(b_imm)
        close = styled(Button(text="Закрыть", size_hint_y=None, height=dp(44)), color=SURFACE)
        box.add_widget(r1); box.add_widget(r2); box.add_widget(r3)
        box.add_widget(Label(text="Яркость — свайп у левого края", color=MUTED, font_size=dp(12)))
        box.add_widget(close)
        p = Popup(title="Настройки", content=box, size_hint=(0.92, 0.66),
                  separator_color=CYAN, background_color=SURFACE)

        def apply_sort(_s, t):
            self.store.set("sort", t)
            if self.folder:
                p.dismiss()
                self.load_folder(self.folder)

        sp_sort.bind(text=apply_sort)
        sp_int.bind(text=lambda _s, t: self.store.set("interval", int(t)))

        def toggle_strip(*_):
            val = not self.prefs_strip()
            self.store.set("strip", val)
            b_strip.text = "Лента: " + ("вкл" if val else "выкл")
            self.build_strip()
            self.highlight_strip()

        b_strip.bind(on_release=toggle_strip)
        b_slide.bind(on_release=lambda *x: (p.dismiss(), self.start_slideshow()))
        b_imm.bind(on_release=lambda *x: (p.dismiss(), immersive(True), self.view.set_chrome(False)))
        close.bind(on_release=p.dismiss)
        p.open()

    # ---------------- обновления ----------------
    def check_updates_manual(self):
        self.check_updates(silent=False)

    def check_updates(self, silent=True):
        if getattr(self, "_upd_busy", False):
            return
        self._upd_busy = True
        self._upd_ready = False
        self._upd_result = None
        if not silent:
            try:
                self.view.title.text = "Проверка обновлений…"
            except Exception:
                pass
        threading.Thread(target=self._update_worker, args=(silent,), daemon=True).start()

    def _get(self, url):
        req = urllib.request.Request(url, headers={
            "User-Agent": "UniversalViewer/{}".format(config.APP_VERSION),
            "Accept": "application/vnd.github+json"})
        with urllib.request.urlopen(req, timeout=12) as r:
            return json.load(r)

    def _update_worker(self, silent):
        res = {"silent": bool(silent), "tag": "", "url": "", "assets": [], "error": ""}
        try:
            d = self._get(API_URL)
            res["tag"] = d.get("tag_name") or ""
            res["url"] = d.get("html_url") or ""
            res["assets"] = d.get("assets") or []
        except urllib.error.HTTPError as exc:
            code = getattr(exc, "code", 0)
            if code == 404:
                try:
                    tags = self._get(TAGS_URL)
                    names = [t.get("name", "") for t in tags if t.get("name")]
                    res["tag"] = max(names, key=vtuple) if names else ""
                    res["url"] = RELEASES_URL
                except Exception as exc2:
                    res["error"] = str(exc2)
            else:
                res["error"] = "HTTP {}".format(code)
        except Exception as exc:
            res["error"] = str(exc)
        finally:
            self._upd_result = res
            self._upd_ready = True

    def _poll_updates(self, dt):
        if not getattr(self, "_upd_ready", False):
            return
        self._upd_ready = False
        self._upd_busy = False
        res = self._upd_result or {}
        self._upd_result = None
        silent = res.get("silent", True)
        try:
            if res.get("error"):
                if not silent:
                    self.message("Не удалось проверить обновления:\n{}".format(res["error"]))
                return
            tag = res.get("tag") or ""
            if not tag:
                if not silent:
                    self.message("Релизов ещё нет — проверка заработает после первого релиза.")
                return
            if vtuple(tag) <= vtuple(config.APP_VERSION):
                if not silent:
                    self.message("У вас последняя версия ({})".format(config.APP_VERSION))
                return
            link = res.get("url") or RELEASES_URL
            for a in res.get("assets") or []:
                if (a.get("name") or "").lower().endswith(".apk"):
                    link = a.get("browser_download_url") or link
                    break
            self._update_popup(tag, link)
        except Exception as e:
            self._show_crash(e)

    def _update_popup(self, tag, url):
        box = BoxLayout(orientation="vertical", padding=dp(12), spacing=dp(10))
        box.add_widget(Label(text="Доступна версия {}\n(у вас {})".format(
            str(tag).lstrip("v"), config.APP_VERSION), color=TEXT))
        row = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(8))
        later = styled(Button(text="Позже"), color=SURFACE)
        get = styled(Button(text="Скачать"))
        row.add_widget(later)
        row.add_widget(get)
        box.add_widget(row)
        p = Popup(title="Обновление", content=box, size_hint=(0.88, 0.42),
                  separator_color=CYAN, background_color=SURFACE)
        later.bind(on_release=p.dismiss)

        def do_get(*_a):
            p.dismiss()
            try:
                open_url(url)
            except Exception as e:
                self.message("Не удалось открыть ссылку:\n{}".format(e))

        get.bind(on_release=do_get)
        p.open()

    # ---------------- отказоустойчивость ----------------
    def _write_crash(self, text):
        try:
            with open(os.path.join(self.user_data_dir, "crash.log"), "a", encoding="utf-8") as f:
                f.write(text + "\n")
        except Exception:
            pass

    def _show_crash(self, e):
        import traceback
        text = "".join(traceback.format_exception(type(e), e, e.__traceback__))
        self._write_crash(text)
        self.message(text[-800:])

    def _crash_screen(self, e):
        import traceback
        text = "".join(traceback.format_exception(type(e), e, e.__traceback__))
        self._write_crash(text)
        self._crash_text = text
        sc = Screen(name="crash")
        box = BoxLayout(orientation="vertical", padding=dp(10), spacing=dp(8))
        box.add_widget(Label(text="Ошибка запуска — текст можно скопировать",
                             color=CYAN, size_hint_y=None, height=dp(30), font_size=dp(14)))
        sv = ScrollView(size_hint=(1, 1))
        lab = Label(text=text, color=TEXT, font_size=dp(11),
                    halign="left", valign="top", size_hint_y=None, markup=False)
        lab.bind(width=lambda inst, w: setattr(inst, "text_size", (w, None)))
        lab.bind(texture_size=lambda inst, val: setattr(inst, "height", max(dp(200), val[1] + dp(24))))
        sv.add_widget(lab)
        box.add_widget(sv)
        row = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(6))
        b_copy = styled(Button(text="Копировать текст"))
        b_copy.bind(on_release=lambda *a: (copy_text(self._crash_text),
                                          self.message("Скопировано в буфер обмена")))
        b_perm = styled(Button(text="Доступ к файлам"), color=SURFACE)
        b_perm.bind(on_release=self.request_files)
        row.add_widget(b_copy)
        row.add_widget(b_perm)
        box.add_widget(row)
        sc.add_widget(box)
        sm = ScreenManager()
        sm.add_widget(sc)
        return sm
