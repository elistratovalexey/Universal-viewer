__version__ = "1.3.0"

import io
import json
import os
import re
import threading
import urllib.request

from kivy.app import App
from kivy.clock import Clock
from kivy.core.image import Image as CoreImage
from kivy.core.window import Window
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.filechooser import FileChooserListView
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.image import Image as KivyImage
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.screenmanager import Screen, ScreenManager, FadeTransition
from kivy.uix.scrollview import ScrollView
from kivy.utils import platform

GITHUB_REPO = "elistratovalexey/Universal-viewer"
API_URL = "https://api.github.com/repos/{}/releases/latest".format(GITHUB_REPO)
IMG_EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".gif", ".webp"}

BG = (0.070, 0.075, 0.098, 1)
SURFACE = (0.106, 0.118, 0.157, 1)
ACCENT = (0.184, 0.435, 0.867, 1)
CYAN = (0.133, 0.827, 0.933, 1)
TEXT = (0.914, 0.906, 0.886, 1)
MUTED = (0.651, 0.678, 0.769, 1)


def natkey(s):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", s)]


def vtuple(v):
    nums = re.findall(r"\d+", v or "")
    t = tuple(int(x) for x in nums[:3])
    return t + (0,) * (3 - len(t))


def styled(btn, color=ACCENT, size=15):
    btn.background_normal = ""
    btn.background_down = ""
    btn.background_color = color
    btn.color = TEXT
    btn.font_size = dp(size)
    return btn


class AndroidPdf:
    def __init__(self):
        from jnius import autoclass
        self.JFile = autoclass("java.io.File")
        self.PFD = autoclass("android.os.ParcelFileDescriptor")
        self.Renderer = autoclass("android.graphics.pdf.PdfRenderer")
        self.Page = autoclass("android.graphics.pdf.PdfRenderer$Page")
        self.Bitmap = autoclass("android.graphics.Bitmap")
        self.Config = autoclass("android.graphics.Bitmap$Config")
        self.Format = autoclass("android.graphics.Bitmap$CompressFormat")
        self.BAOS = autoclass("java.io.ByteArrayOutputStream")
        self.Color = autoclass("android.graphics.Color")
        self.path = None
        self.renderer = None
        self.pfd = None

    def open(self, path):
        if self.path == path and self.renderer is not None:
            return
        self.close()
        self.pfd = self.PFD.open(self.JFile(path), self.PFD.MODE_READ_ONLY)
        self.renderer = self.Renderer(self.pfd)
        self.path = path

    def count(self, path):
        self.open(path)
        return self.renderer.getPageCount()

    def texture(self, path, page_index, target_w):
        self.open(path)
        page = self.renderer.openPage(page_index)
        scale = float(target_w) / float(page.getWidth())
        w = max(1, int(page.getWidth() * scale))
        h = max(1, int(page.getHeight() * scale))
        bmp = self.Bitmap.createBitmap(w, h, self.Config.ARGB_8888)
        bmp.eraseColor(self.Color.WHITE)
        page.render(bmp, None, None, self.Page.RENDER_MODE_FOR_DISPLAY)
        page.close()
        stream = self.BAOS()
        bmp.compress(self.Format.PNG, 100, stream)
        bmp.recycle()
        data = bytes(stream.toByteArray())
        stream.close()
        return CoreImage(io.BytesIO(data), ext="png").texture

    def close(self):
        try:
            if self.renderer is not None:
                self.renderer.close()
            if self.pfd is not None:
                self.pfd.close()
        except Exception:
            pass
        self.renderer = None
        self.pfd = None
        self.path = None


class DesktopPdf:
    def __init__(self):
        import fitz
        self.fitz = fitz
        self.doc = None
        self.path = None

    def open(self, path):
        if self.path == path and self.doc is not None:
            return
        self.close()
        self.doc = self.fitz.open(path)
        self.path = path

    def count(self, path):
        self.open(path)
        return len(self.doc)

    def texture(self, path, page_index, target_w):
        self.open(path)
        page = self.doc[page_index]
        zoom = float(target_w) / float(page.rect.width)
        pix = page.get_pixmap(matrix=self.fitz.Matrix(zoom, zoom))
        return CoreImage(io.BytesIO(pix.tobytes("png")), ext="png").texture

    def close(self):
        if self.doc is not None:
            self.doc.close()
        self.doc = None
        self.path = None


class StartScreen(Screen):
    def __init__(self, app, **kw):
        super().__init__(**kw)
        self.app = app
        root = BoxLayout(orientation="vertical", padding=dp(28), spacing=dp(14))
        root.add_widget(Label(text="Universal Viewer", font_size=dp(30), bold=True,
                              color=TEXT, size_hint_y=None, height=dp(56)))
        root.add_widget(Label(text="Изображения и PDF · листание всей папки",
                              font_size=dp(14), color=MUTED, size_hint_y=None, height=dp(28)))
        self.b_open = styled(Button(text="Открыть папку", size_hint_y=None, height=dp(56)))
        self.b_open.bind(on_release=lambda *a: app.open_folder())
        self.b_last = styled(Button(text="Последняя папка", size_hint_y=None, height=dp(52)),
                             color=SURFACE)
        self.b_last.bind(on_release=lambda *a: app.open_last())
        root.add_widget(self.b_open)
        root.add_widget(self.b_last)
        root.add_widget(Label(
            text="Свайп — листание · двойной тап — зум 2.5x\n"
                 "В зуме палец двигает изображение\nСтрелки по бокам — шаг за шагом",
            font_size=dp(13), color=MUTED, halign="center"))
        self.add_widget(root)

    def refresh(self):
        last = self.app.load_last()
        self.b_last.disabled = not (last and os.path.isdir(last))
        self.b_last.text = "Последняя папка" if not last else "Последняя: " + os.path.basename(last)


class ViewScreen(Screen):
    def __init__(self, app, **kw):
        super().__init__(**kw)
        self.app = app
        self._tx = None
        self._ty = None
        root = BoxLayout(orientation="vertical")

        top = BoxLayout(size_hint_y=None, height=dp(50), padding=dp(6), spacing=dp(6))
        b_folder = styled(Button(text="Папка", size_hint_x=None, width=dp(88)), color=SURFACE, size=14)
        b_folder.bind(on_release=lambda *a: app.open_folder())
        b_zoom = styled(Button(text="Зум", size_hint_x=None, width=dp(74)), color=SURFACE, size=14)
        b_zoom.bind(on_release=lambda *a: app.toggle_zoom())
        b_upd = styled(Button(text="Обн.", size_hint_x=None, width=dp(74)), color=SURFACE, size=14)
        b_upd.bind(on_release=lambda *a: app.check_updates(silent=False))
        self.title = Label(text="Universal Viewer", color=TEXT, font_size=dp(13),
                           shorten=True, shorten_from="right")
        for w in (b_folder, b_zoom, b_upd, self.title):
            top.add_widget(w)

        self.stage = FloatLayout()
        self.scroll = ScrollView(do_scroll_x=False, do_scroll_y=False,
                                 size_hint=(1, 1), pos_hint={"x": 0, "y": 0})
        self.image = KivyImage(fit_mode="contain", size_hint=(None, None))
        self.scroll.add_widget(self.image)
        self.stage.add_widget(self.scroll)

        arrow_bg = (0.110, 0.125, 0.173, 0.72)
        self.b_prev = styled(Button(text="‹", size_hint=(None, None), size=(dp(48), dp(94)),
                                    pos_hint={"x": 0.02, "center_y": 0.5}), color=arrow_bg, size=34)
        self.b_next = styled(Button(text="›", size_hint=(None, None), size=(dp(48), dp(94)),
                                    pos_hint={"right": 0.98, "center_y": 0.5}), color=arrow_bg, size=34)
        self.b_prev.bind(on_release=lambda *a: app.prev_item())
        self.b_next.bind(on_release=lambda *a: app.next_item())
        self.stage.add_widget(self.b_prev)
        self.stage.add_widget(self.b_next)

        bottom = BoxLayout(size_hint_y=None, height=dp(58), padding=dp(6), spacing=dp(6))
        b_p = styled(Button(text="Назад"), color=SURFACE)
        b_p.bind(on_release=lambda *a: app.prev_item())
        b_n = styled(Button(text="Вперёд"), color=ACCENT)
        b_n.bind(on_release=lambda *a: app.next_item())
        self.counter = Label(text="0 / 0", color=CYAN, size_hint_x=None, width=dp(104))
        bottom.add_widget(b_p)
        bottom.add_widget(self.counter)
        bottom.add_widget(b_n)

        root.add_widget(top)
        root.add_widget(self.stage)
        root.add_widget(bottom)
        self.add_widget(root)

        self.scroll.bind(size=lambda *a: app.sync_image_size())
        self.image.bind(texture_size=lambda *a: app.sync_image_size())

    def _on_arrow(self, pos):
        return self.b_prev.collide_point(*pos) or self.b_next.collide_point(*pos)

    def on_touch_down(self, touch):
        if self.stage.collide_point(*touch.pos) and not self._on_arrow(touch.pos):
            if touch.is_double_tap:
                self.app.toggle_zoom()
                return True
            self._tx, self._ty = touch.x, touch.y
        return super().on_touch_down(touch)

    def on_touch_up(self, touch):
        if (self._tx is not None and not self.app.zoomed
                and self.stage.collide_point(*touch.pos) and not self._on_arrow(touch.pos)):
            dx, dy = touch.x - self._tx, touch.y - self._ty
            self._tx = None
            if abs(dx) > dp(58) and abs(dx) > abs(dy):
                self.app.prev_item() if dx > 0 else self.app.next_item()
                return True
        self._tx = None
        return super().on_touch_up(touch)


class ViewerApp(App):
    title = "Universal Viewer"

    def build(self):
        Window.clearcolor = BG
        self.pdf = AndroidPdf() if platform == "android" else DesktopPdf()
        self.items = []
        self.idx = 0
        self.zoomed = False
        self.folder = None
        self.popup = None
        self.sm = ScreenManager(transition=FadeTransition(duration=0.18))
        self.start = StartScreen(self, name="start")
        self.view = ViewScreen(self, name="view")
        self.sm.add_widget(self.start)
        self.sm.add_widget(self.view)
        Window.bind(on_keydown=self._on_key)
        return self.sm

    def on_start(self):
        self.start.refresh()
        self.sm.current = "start"
        Clock.schedule_once(lambda dt: self.check_updates(silent=True), 2.5)

    def on_stop(self):
        self.pdf.close()

    # ---------- настройки ----------
    def settings_path(self):
        return os.path.join(self.user_data_dir, "settings.json")

    def load_last(self):
        try:
            with open(self.settings_path(), "r", encoding="utf-8") as f:
                return json.load(f).get("last_folder", "")
        except Exception:
            return ""

    def save_last(self, folder):
        try:
            with open(self.settings_path(), "w", encoding="utf-8") as f:
                json.dump({"last_folder": folder}, f)
        except Exception:
            pass

    def open_last(self):
        last = self.load_last()
        if last and os.path.isdir(last):
            if self.check_permission():
                self.load_folder(last)
        else:
            self.message("Сохранённая папка недоступна.")

    # ---------- доступ ----------
    def check_permission(self):
        if platform != "android":
            return True
        from jnius import autoclass
        Build = autoclass("android.os.Build$VERSION")
        if Build.SDK_INT >= 30:
            Environment = autoclass("android.os.Environment")
            if Environment.isExternalStorageManager():
                return True
            PythonActivity = autoclass("org.kivy.android.PythonActivity")
            activity = PythonActivity.mActivity
            Intent = autoclass("android.content.Intent")
            Settings = autoclass("android.provider.Settings")
            Uri = autoclass("android.net.Uri")
            intent = Intent(Settings.ACTION_MANAGE_APP_ALL_FILES_ACCESS_PERMISSION)
            intent.setData(Uri.parse("package:" + activity.getPackageName()))
            activity.startActivity(intent)
            self.message("Включите «Доступ ко всем файлам» для Universal Viewer, "
                         "вернитесь назад и нажмите «Папка» снова.")
            return False
        from android.permissions import Permission, check_permission, request_permissions
        if not check_permission(Permission.READ_EXTERNAL_STORAGE):
            request_permissions([Permission.READ_EXTERNAL_STORAGE])
            return False
        return True

    def message(self, text):
        box = BoxLayout(orientation="vertical", padding=dp(12), spacing=dp(10))
        box.add_widget(Label(text=text, color=TEXT))
        ok = styled(Button(text="OK", size_hint_y=None, height=dp(46)))
        box.add_widget(ok)
        popup = Popup(title="Universal Viewer", content=box, size_hint=(0.88, 0.42),
                      separator_color=CYAN, background_color=SURFACE)
        ok.bind(on_release=popup.dismiss)
        popup.open()

    # ---------- папка ----------
    def open_folder(self):
        if not self.check_permission():
            return
        start = self.folder or self.load_last()
        if not start or not os.path.isdir(start):
            start = "/storage/emulated/0" if platform == "android" else os.path.expanduser("~")
        if not os.path.isdir(start):
            start = os.path.expanduser("~")
        box = BoxLayout(orientation="vertical", padding=dp(8), spacing=dp(8))
        chooser = FileChooserListView(
            path=start, dirselect=True,
            filters=[lambda folder, name: os.path.isdir(os.path.join(folder, name))])
        row = BoxLayout(size_hint_y=None, height=dp(50), spacing=dp(8))
        b_open = styled(Button(text="Открыть"))
        b_cancel = styled(Button(text="Отмена"), color=SURFACE)
        row.add_widget(b_cancel)
        row.add_widget(b_open)
        box.add_widget(chooser)
        box.add_widget(row)
        self.popup = Popup(title="Выберите папку", content=box, size_hint=(0.96, 0.9),
                           separator_color=CYAN, background_color=SURFACE)
        b_cancel.bind(on_release=self.popup.dismiss)

        def do_open(*a):
            path = chooser.selection[0] if chooser.selection else chooser.path
            self.popup.dismiss()
            self.popup = None
            self.load_folder(path)

        b_open.bind(on_release=do_open)
        self.popup.open()

    def load_folder(self, folder):
        self.pdf.close()
        self.items = []
        self.idx = 0
        try:
            names = sorted(os.listdir(folder), key=natkey)
        except Exception as e:
            self.message("Не удалось открыть папку:\n{}".format(e))
            return
        for name in names:
            path = os.path.join(folder, name)
            if not os.path.isfile(path):
                continue
            ext = os.path.splitext(name)[1].lower()
            if ext in IMG_EXTS:
                self.items.append({"type": "img", "path": path, "page": 0, "name": name})
            elif ext == ".pdf":
                try:
                    n = self.pdf.count(path)
                    for p in range(n):
                        self.items.append({"type": "pdf", "path": path, "page": p,
                                           "name": "{} [стр. {}]".format(name, p + 1)})
                except Exception:
                    pass
        self.pdf.close()
        if not self.items:
            self.message("В папке нет изображений или PDF.")
            return
        self.folder = folder
        self.save_last(folder)
        self.start.refresh()
        self.sm.current = "view"
        self.show_current()

    # ---------- зум ----------
    def sync_image_size(self):
        v = self.view
        if not self.zoomed or v.image.texture is None:
            v.image.size = v.scroll.size
            return
        tw, th = v.image.texture_size
        if tw > 0:
            w = v.scroll.width * 2.5
            v.image.size = (w, th * w / tw)
        else:
            v.image.size = v.scroll.size

    def toggle_zoom(self):
        v = self.view
        self.zoomed = not self.zoomed
        v.image.fit_mode = "fill" if self.zoomed else "contain"
        v.scroll.do_scroll_x = self.zoomed
        v.scroll.do_scroll_y = self.zoomed
        self.sync_image_size()

    # ---------- показ ----------
    def show_current(self):
        v = self.view
        if self.zoomed:
            self.toggle_zoom()
        if not self.items:
            v.counter.text = "0 / 0"
            v.title.text = "Папка не выбрана"
            v.image.source = ""
            v.image.texture = None
            return
        item = self.items[self.idx]
        try:
            if item["type"] == "img":
                v.image.texture = None
                v.image.source = item["path"]
                v.image.reload()
            else:
                target_w = max(1080, int(Window.width * 2))
                v.image.source = ""
                v.image.texture = self.pdf.texture(item["path"], item["page"], target_w)
        except Exception as e:
            v.title.text = "Ошибка: {}".format(e)
            return
        v.title.text = item["name"]
        v.counter.text = "{} / {}".format(self.idx + 1, len(self.items))
        v.b_prev.disabled = self.idx == 0
        v.b_next.disabled = self.idx >= len(self.items) - 1
        self.sync_image_size()

    def next_item(self):
        if self.items and self.idx < len(self.items) - 1:
            self.idx += 1
            self.show_current()

    def prev_item(self):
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
        if key == 27 and self.sm.current == "view":
            self.sm.current = "start"
            return True
        return False

    # ---------- обновления ----------
    def check_updates(self, silent=True):
        threading.Thread(target=self._fetch_update, args=(silent,), daemon=True).start()

    def _fetch_update(self, silent):
        try:
            req = urllib.request.Request(API_URL, headers={
                "User-Agent": "UniversalViewer/{}".format(__version__),
                "Accept": "application/vnd.github+json"})
            with urllib.request.urlopen(req, timeout=10) as r:
                data = json.load(r)
        except Exception as e:
            if not silent:
                Clock.schedule_once(lambda dt: self.message(
                    "Не удалось проверить обновления:\n{}".format(e)), 0)
            return
        tag = data.get("tag_name", "")
        if vtuple(tag) > vtuple(__version__):
            url = None
            for a in data.get("assets", []):
                if a.get("name", "").lower().endswith(".apk"):
                    url = a.get("browser_download_url")
                    break
            url = url or data.get("html_url") or \
                "https://github.com/{}/releases/latest".format(GITHUB_REPO)
            Clock.schedule_once(lambda dt: self.update_popup(tag, url), 0)
        elif not silent:
            Clock.schedule_once(lambda dt: self.message(
                "Установлена последняя версия ({}).".format(__version__)), 0)

    def update_popup(self, tag, url):
        box = BoxLayout(orientation="vertical", padding=dp(12), spacing=dp(10))
        box.add_widget(Label(text="Доступна версия {} (у вас {}).\nСкачать обновление?".format(
            tag.lstrip("v"), __version__), color=TEXT))
        row = BoxLayout(size_hint_y=None, height=dp(50), spacing=dp(8))
        later = styled(Button(text="Позже"), color=SURFACE)
        get = styled(Button(text="Скачать"))
        row.add_widget(later)
        row.add_widget(get)
        box.add_widget(row)
        popup = Popup(title="Обновление", content=box, size_hint=(0.88, 0.44),
                      separator_color=CYAN, background_color=SURFACE)
        later.bind(on_release=popup.dismiss)

        def do_get(*a):
            popup.dismiss()
            self.open_url(url)

        get.bind(on_release=do_get)
        popup.open()

    def open_url(self, url):
        if platform == "android":
            from jnius import autoclass
            Intent = autoclass("android.content.Intent")
            Uri = autoclass("android.net.Uri")
            PythonActivity = autoclass("org.kivy.android.PythonActivity")
            PythonActivity.mActivity.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(url)))
        else:
            import webbrowser
            webbrowser.open(url)


if __name__ == "__main__":
    ViewerApp().run()