import os

from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput

from core import transforms
from core.bookmarks import Bookmarks
from uvk.config import SURFACE, ACCENT, CYAN, TEXT


class Enhance:
    def __init__(self, app):
        self.app = app
        self.bm = Bookmarks(os.path.join(app.user_data_dir, "bookmarks.json"))

    def transform(self, data, ext):
        a = self.app
        if getattr(a, "invert_on", False):
            data, ext = transforms.invert(data, ext)
        if getattr(a, "autocrop_on", False):
            data, ext = transforms.autocrop(data, ext)
        return data, ext

    def toggle(self, name):
        setattr(self.app, name, not getattr(self.app, name, False))
        self.app.cache.clear()
        self.app.show_current()

    def bookmark(self):
        a = self.app
        if not a.items or not a.folder:
            return
        on = self.bm.toggle(a.folder, a.items[a.idx]["name"])
        a.message("Закладка добавлена" if on else "Закладка снята")

    def goto_page(self):
        a = self.app
        if not a.items:
            return
        it = a.items[a.idx]
        pages = [i for i, x in enumerate(a.items) if x["path"] == it["path"]]
        if len(pages) < 2:
            return
        box = BoxLayout(orientation="vertical", padding=dp(12), spacing=dp(8))
        inp = TextInput(hint_text="Номер страницы 1..{}".format(len(pages)),
                        multiline=False, input_filter="int", size_hint_y=None, height=dp(44))
        ok = Button(text="Перейти", size_hint_y=None, height=dp(46),
                    background_normal="", background_color=ACCENT, color=TEXT)
        box.add_widget(inp); box.add_widget(ok)
        p = Popup(title="К странице", content=box, size_hint=(0.8, 0.35),
                  separator_color=CYAN, background_color=SURFACE)

        def go(*_):
            try:
                n = int(inp.text)
            except Exception:
                return
            if 1 <= n <= len(pages):
                p.dismiss()
                a.goto_index(pages[n - 1])

        ok.bind(on_release=go)
        p.open()

    def bookmarks_dialog(self):
        a = self.app
        names = self.bm.items(a.folder or "")
        if not names:
            a.message("Закладок нет")
            return
        box = BoxLayout(orientation="vertical", padding=dp(8), spacing=dp(6))
        sv = ScrollView()
        lst = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(4))
        lst.bind(minimum_height=lst.setter("height"))
        sv.add_widget(lst); box.add_widget(sv)
        p = Popup(title="Закладки", content=box, size_hint=(0.92, 0.7),
                  separator_color=CYAN, background_color=SURFACE)
        for name in names:
            b = Button(text=name, size_hint_y=None, height=dp(42),
                       background_normal="", background_color=SURFACE, color=TEXT,
                       font_size=dp(12))

            def go(_b, nm=name):
                for i, x in enumerate(a.items):
                    if x["name"] == nm:
                        p.dismiss()
                        a.goto_index(i)
                        return

            b.bind(on_release=go)
            lst.add_widget(b)
        p.open()

    def dialog(self):
        a = self.app
        box = BoxLayout(orientation="vertical", padding=dp(12), spacing=dp(8))
        box.add_widget(Label(text="Режимы чтения", color=TEXT,
                             size_hint_y=None, height=dp(28)))
        grid = BoxLayout(orientation="vertical", spacing=dp(6))
        for title, flag in (("⇄ Разворот", "spread_on"),
                            ("◐ Инверсия (ночь)", "invert_on"),
                            ("✂ Автообрезка полей", "autocrop_on")):
            state = "вкл" if getattr(a, flag, False) else "выкл"
            b = Button(text="{}: {}".format(title, state), size_hint_y=None, height=dp(46),
                       background_normal="", background_color=SURFACE, color=TEXT)

            def flip(_b, f=flag, btn=b, t=title):
                self.toggle(f)
                btn.text = "{}: {}".format(t, "вкл" if getattr(a, f, False) else "выкл")

            b.bind(on_release=flip)
            grid.add_widget(b)
        box.add_widget(grid)
        row = BoxLayout(size_hint_y=None, height=dp(46), spacing=dp(6))
        b1 = Button(text="★ Закладка", background_normal="", background_color=ACCENT, color=TEXT)
        b2 = Button(text="# Страница", background_normal="", background_color=SURFACE, color=TEXT)
        b3 = Button(text="📚 Список", background_normal="", background_color=SURFACE, color=TEXT)
        b1.bind(on_release=lambda *x: self.bookmark())
        b2.bind(on_release=lambda *x: self.goto_page())
        b3.bind(on_release=lambda *x: self.bookmarks_dialog())
        row.add_widget(b1); row.add_widget(b2); row.add_widget(b3)
        box.add_widget(row)
        close = Button(text="Закрыть", size_hint_y=None, height=dp(44),
                       background_normal="", background_color=SURFACE, color=TEXT)
        box.add_widget(close)
        p = Popup(title="Улучшения", content=box, size_hint=(0.92, 0.72),
                  separator_color=CYAN, background_color=SURFACE)
        close.bind(on_release=p.dismiss)
        p.open()
