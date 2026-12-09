__version__ = "1.1.0"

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
from kivy.uix.image import Image as KivyImage
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.scrollview import ScrollView
from kivy.utils import platform

GITHUB_REPO = "elistratovalexey/Universal-viewer"
API_URL = "https://api.github.com/repos/{}/releases/latest".format(GITHUB_REPO)
IMG_EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".gif", ".webp"}


def natkey(s):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", s)]


def vtuple(v):
    nums = re.findall(r"\d+", v or "")
    t = tuple(int(x) for x in nums[:3])
    return t + (0,) * (3 - len(t))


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


class Root(BoxLayout):
    def __init__(self, app, **kw):
        super().__init__(orientation="vertical", **kw)
        self.app = app
        self._tx = None
        self._ty = None

        top = BoxLayout(size_hint_y=None, height=dp(48), padding=dp(6), spacing=dp(6))
        bfolder = Button(text="Папка", size_hint_x=None, width=dp(100))
        bfolder.bind(on_release=lambda *a: app.open_folder())
        bupd = Button(text="Обн.", size_hint_x=None, width=dp(80))
        bupd.bind(on_release=lambda *a: app.check_updates(silent=False))
        self.title = Label(text="Universal Viewer")
        top.add_widget(bfolder)
        top.add_widget(bupd)
        top.add_widget(self.title)

        self.scroll = ScrollView(do_scroll_x=False, do_scroll_y=False)
        self.image = KivyImage(fit_mode="contain", size_hint=(None, None))
        self.scroll.add_widget(self.image)
        self.scroll.bind(size=lambda *a: app.sync_image_size())
        self.image.bind(texture_size=lambda *a: app.sync_image_size())

        bottom = BoxLayout(size_hint_y=None, height=dp(56), padding=dp(6), spacing=dp(6))
        bprev = Button(text="< Назад")
        bprev.bind(on_release=lambda *a: app.prev_item())
        bnext = Button(text="Вперёд >")
        bnext.bind(on_release=lambda *a: app.next_item())
        self.counter = Label(text="0 / 0", size_hint_x=None, width=dp(110))
        bottom.add_widget(bprev)
        bottom.add_widget(self.counter)
        bottom.add_widget(bnext)

        self.add_widget(top)
        self.add_widget(self.scroll)
        self.add_widget(bottom)

    def on_touch_down(self, touch):
        if self.image.collide_point(*touch.pos):
            if touch.is_double_tap:
                self.app.toggle_zoom()
                return True
            self._tx = touch.x
            self._ty = touch.y
        return super().on_touch_down(touch)

    def on_touch_up(self, touch):
        if (self._tx is not None and not self.app.zoomed
                and self.image.collide_point(*touch.pos)):
            dx = touch.x - self._tx
            dy = touch.y - self._ty
            self._tx = None
            if abs(dx) > dp(60) and abs(dx) > abs(dy):
                if dx > 0:
                    self.app.prev_item()
                else:
                    self.app.next_item()
                return True
        self._tx = None
        return super().on_touch_up(touch)


class ViewerApp(App):
    title = "Universal Viewer"

    def build(self):
        self.pdf = AndroidPdf() if platform == "android" else DesktopPdf()
        self.items = []
        self.idx = 0
        self.popup = None
        self.zoomed = False
        self.folder = None
        self.root_widget = Root(self)
        Window.bind(on_keydown=self._on_key)
        return self.root_widget

    def on_start(self):
        Clock.schedule_once(self._startup, 0.3)
        Clock.schedule_once(lambda dt: self.check_updates(silent=True), 2.5)

    def on_stop(self):
        self.pdf.close()

    # ---------- настройки ----------
    def _settings_path(self):
        return os.path.join(self.user_data_dir, "settings.json")

    def _load_last(self):
        try:
            with open(self._settings_path(), "r", encoding="utf-8") as f:
                return json.load(f).get("last_folder", "")
        except Exception:
            return ""

    def _save_last(self, folder):
        try:
            with open(self._settings_path(), "w", encoding="utf-8") as f:
                json.dump({"last_folder": folder}, f)
        except Exception:
            pass

    def _startup(self, dt):
        if platform == "android" and not self._check_permission():
            return
        last = self._load_last()
        if last and os.path.isdir(last):
            self.load_folder(last)
        else:
            self.open_folder()

    # ---------- доступ к файлам ----------
    def _check_permission(self):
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
            self._message("Включите «Доступ ко всем файлам» для Universal Viewer, "
                          "вернитесь назад и нажмите «Папка» снова.")
            return False
        from android.permissions import Permission, check_permission, request_permissions
        if not check_permission(Permission.READ_EXTERNAL_STORAGE):
            request_permissions([Permission.READ_EXTERNAL_STORAGE])
            return False
        return True

    def _message(self, text):
        box = BoxLayout(orientation="vertical", padding=dp(10), spacing=dp(10))
        box.add_widget(Label(text=text))
        ok = Button(text="OK", size_hint_y=None, height=dp(44))
        box.add_widget(ok)
        popup = Popup(title="Universal Viewer", content=box, size_hint=(0.85, 0.4))
        ok.bind(on_release=popup.dismiss)
        popup.open()

    # ---------- выбор папки ----------
    def open_folder(self):
        if not self._check_permission():
            return
        start = self.folder or self._load_last()
        if not start or not os.path.isdir(start):
            start = "/storage/emulated/0" if platform == "android" else os.path.expanduser("~")
        if not os.path.isdir(start):
            start = os.path.expanduser("~")
        box = BoxLayout(orientation="vertical", padding=dp(8), spacing=dp(8))
        chooser = FileChooserListView(
            path=start, dirselect=True,
            filters=[lambda folder, name: os.path.isdir(os.path.join(folder, name))])
        row = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(8))
        bopen = Button(text="Открыть")
        bcancel = Button(text="Отмена")
        row.add_widget(bcancel)
        row.add_widget(bopen)
        box.add_widget(chooser)
        box.add_widget(row)
        self.popup = Popup(title="Выберите папку", content=box, size_hint=(0.95, 0.9))
        bcancel.bind(on_release=self.popup.dismiss)

        def do_open(*a):
            path = chooser.selection[0] if chooser.selection else chooser.path
            self.popup.dismiss()
            self.popup = None
            self.load_folder(path)

        bopen.bind(on_release=do_open)
        self.popup.open()

    def load_folder(self, folder):
        self.pdf.close()
        self.items = []
        self.idx = 0
        try:
            names = sorted(os.listdir(folder), key=natkey)
        except Exception as e:
            self._message("Не удалось открыть папку:\n{}".format(e))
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
        if self.items:
            self.folder = folder
            self._save_last(folder)
        else:
            self._message("В папке нет изображений или PDF.")
        self.show_current()

    # ---------- зум ----------
    def sync_image_size(self):
        r = self.root_widget
        if not self.zoomed or self.image_texture_missing():
            r.image.size = r.scroll.size
            return
        tw, th = r.image.texture_size
        if tw > 0:
            w = r.scroll.width * 2.5
            r.image.size = (w, th * w / tw)
        else:
            r.image.size = r.scroll.size

    def image_texture_missing(self):
        return self.root_widget.image.texture is None

    def toggle_zoom(self):
        r = self.root_widget
        self.zoomed = not self.zoomed
        r.image.fit_mode = "fill" if self.zoomed else "contain"
        r.scroll.do_scroll_x = self.zoomed
        r.scroll.do_scroll_y = self.zoomed
        self.sync_image_size()

    # ---------- показ ----------
    def show_current(self):
        r = self.root_widget
        if self.zoomed:
            self.toggle_zoom()
        if not self.items:
            r.counter.text = "0 / 0"
            r.title.text = "Папка не выбрана"
            r.image.source = ""
            r.image.texture = None
            return
        item = self.items[self.idx]
        try:
            if item["type"] == "img":
                r.image.texture = None
                r.image.source = item["path"]
                r.image.reload()
            else:
                target_w = max(1080, int(Window.width * 2))
                r.image.source = ""
                r.image.texture = self.pdf.texture(item["path"], item["page"], target_w)
        except Exception as e:
            r.title.text = "Ошибка: {}".format(e)
            return
        r.title.text = item["name"]
        r.counter.text = "{} / {}".format(self.idx + 1, len(self.items))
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
                Clock.schedule_once(
                    lambda dt: self._message("Не удалось проверить обновления:\n{}".format(e)), 0)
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
            Clock.schedule_once(lambda dt: self._update_popup(tag, url), 0)
        elif not silent:
            Clock.schedule_once(
                lambda dt: self._message("Установлена последняя версия ({}).".format(__version__)), 0)

    def _update_popup(self, tag, url):
        box = BoxLayout(orientation="vertical", padding=dp(10), spacing=dp(10))
        box.add_widget(Label(text="Доступна версия {} (у вас {}).\nСкачать обновление?".format(
            tag.lstrip("v"), __version__)))
        row = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(8))
        later = Button(text="Позже")
        get = Button(text="Скачать")
        row.add_widget(later)
        row.add_widget(get)
        box.add_widget(row)
        popup = Popup(title="Обновление", content=box, size_hint=(0.85, 0.45))
        later.bind(on_release=popup.dismiss)

        def do_get(*a):
            popup.dismiss()
            self._open_url(url)

        get.bind(on_release=do_get)
        popup.open()

    def _open_url(self, url):
        if platform == "android":
            from jnius import autoclass
            Intent = autoclass("android.content.Intent")
            Uri = autoclass("android.net.Uri")
            PythonActivity = autoclass("org.kivy.android.PythonActivity")
            activity = PythonActivity.mActivity
            activity.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(url)))
        else:
            import webbrowser
            webbrowser.open(url)


if __name__ == "__main__":
    ViewerApp().run()
