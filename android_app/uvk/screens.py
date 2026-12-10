import os

from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.image import Image as KivyImage
from kivy.uix.label import Label
from kivy.uix.screenmanager import Screen
from kivy.uix.scrollview import ScrollView

from uvk.config import SURFACE, ACCENT, CYAN, TEXT, MUTED, ARROW_BG
from uvk.helpers import styled, set_fit, safe_add

try:
    from uvk.helpers import has_all_files
except Exception:
    def has_all_files():
        return False


class StartScreen(Screen):
    def __init__(self, app, **kw):
        super().__init__(**kw)
        self.app = app
        root = BoxLayout(orientation="vertical", padding=dp(22), spacing=dp(10))

        root.add_widget(Label(text="Universal Viewer", font_size=dp(26), bold=True,
                              color=TEXT, size_hint_y=None, height=dp(46)))

        b = styled(Button(text="Открыть папку", size_hint_y=None, height=dp(52)))
        b.bind(on_release=lambda *a: app.open_folder())
        root.add_widget(b)

        bg = styled(Button(text="Из галереи", size_hint_y=None, height=dp(48)),
                    color=SURFACE, size=14)
        bg.bind(on_release=lambda *a: app.open_gallery())
        root.add_widget(bg)

        self.perm = styled(Button(text="Разрешить доступ к файлам",
                                  size_hint_y=None, height=dp(46)), color=ACCENT, size=13)
        self.perm.bind(on_release=lambda *a: app.request_files())
        root.add_widget(self.perm)

        self.recent_box = BoxLayout(orientation="vertical", spacing=dp(6), size_hint_y=None)
        self.recent_box.bind(minimum_height=self.recent_box.setter("height"))
        root.add_widget(self.recent_box)

        hint = Label(text="Свайп — листание · двойной тап и щипок — зум\n"
                          "Тап — скрыть панели · у левого края — яркость",
                     font_size=dp(12), color=MUTED, halign="center")
        root.add_widget(hint)
        self.add_widget(root)

    def refresh(self):
        try:
            ok = has_all_files()
        except Exception:
            ok = False
        self.perm.text = "Доступ к файлам есть" if ok else "Разрешить доступ к файлам"
        self.perm.disabled = bool(ok)
        self.recent_box.clear_widgets()
        try:
            recent = self.app.store.recent()[:4]
        except Exception:
            recent = []
        for path in recent:
            b = styled(Button(text=os.path.basename(path.rstrip("/")),
                              size_hint_y=None, height=dp(44)), color=SURFACE, size=13)
            b.bind(on_release=lambda _b, p=path: self.app.open_recent(p))
            self.recent_box.add_widget(b)


class ViewScreen(Screen):
    def __init__(self, app, **kw):
        super().__init__(**kw)
        self.app = app
        self.touches = {}
        self._pinch0 = None
        self._scale0 = 1.0
        self._tx = None
        self._ty = None
        self.chrome = True
        self._bright_uid = None
        self._bright_y = 0.0
        self._bright_v = 0.6

        root = BoxLayout(orientation="vertical")

        self.bar_top = BoxLayout(orientation="vertical", size_hint_y=None,
                                 height=dp(80), padding=dp(4), spacing=dp(2))
        nav = ScrollView(size_hint_y=None, height=dp(46), do_scroll_y=False)
        btns = BoxLayout(orientation="horizontal", size_hint_x=None,
                         spacing=dp(4), padding=(dp(2), 0))
        btns.bind(minimum_width=btns.setter("width"))
        for text, cb, w in (("Папка", app.open_folder, 76),
                            ("Поиск", app.search_dialog, 76),
                            ("Настр", app.settings_dialog, 74),
                            ("Режим", app.enhance_dialog, 76),
                            ("?", app.help_dialog, 40),
                            ("Обн", app.check_updates_manual, 62)):
            b = styled(Button(text=text, size_hint_x=None, width=dp(w)),
                       color=SURFACE, size=12)
            b.bind(on_release=lambda _b, c=cb: c())
            btns.add_widget(b)
        nav.add_widget(btns)
        self.bar_top.add_widget(nav)
        self.title = Label(text="", color=CYAN, font_size=dp(12),
                           size_hint_y=None, height=dp(28),
                           shorten=True, shorten_from="right", halign="left")
        self.title.bind(width=lambda inst, w: setattr(inst, "text_size", (w, None)))
        self.bar_top.add_widget(self.title)

        self.stage = FloatLayout()

        self.scroll = ScrollView(do_scroll_x=False, do_scroll_y=False,
                                 size_hint=(1, 1), pos_hint={"x": 0, "y": 0})
        self.image = KivyImage(size_hint=(None, None))
        set_fit(self.image, "contain")
        safe_add(self.scroll, self.image)
        self.stage.add_widget(self.scroll)

        self.b_prev = styled(Button(text="<", size_hint=(None, None), size=(dp(46), dp(92)),
                                    pos_hint={"x": 0.02, "center_y": 0.5}), color=ARROW_BG, size=30)
        self.b_next = styled(Button(text=">", size_hint=(None, None), size=(dp(46), dp(92)),
                                    pos_hint={"right": 0.98, "center_y": 0.5}), color=ARROW_BG, size=30)
        self.b_prev.bind(on_release=lambda *a: app.prev_item())
        self.b_next.bind(on_release=lambda *a: app.next_item())
        self.stage.add_widget(self.b_prev)
        self.stage.add_widget(self.b_next)

        self.strip_scroll = ScrollView(size_hint_y=None, height=dp(96), do_scroll_y=False)
        self.strip = BoxLayout(orientation="horizontal", size_hint_x=None,
                               spacing=dp(4), padding=dp(4))
        self.strip.bind(minimum_width=self.strip.setter("width"))
        safe_add(self.strip_scroll, self.strip)

        self.bar_bottom = BoxLayout(size_hint_y=None, height=dp(54), padding=dp(5), spacing=dp(5))
        bp = styled(Button(text="Назад"), color=SURFACE)
        bp.bind(on_release=lambda *a: app.prev_item())
        bn = styled(Button(text="Вперёд"), color=ACCENT)
        bn.bind(on_release=lambda *a: app.next_item())
        bz = styled(Button(text="Зум", size_hint_x=None, width=dp(70)), color=SURFACE)
        bz.bind(on_release=lambda *a: app.toggle_zoom())
        bi = styled(Button(text="Инфо", size_hint_x=None, width=dp(70)), color=SURFACE)
        bi.bind(on_release=lambda *a: app.info_dialog())
        self.counter = Label(text="0 / 0", color=CYAN, size_hint_x=None, width=dp(76), font_size=dp(13))
        self.bar_bottom.add_widget(bp)
        self.bar_bottom.add_widget(self.counter)
        self.bar_bottom.add_widget(bn)
        self.bar_bottom.add_widget(bz)
        self.bar_bottom.add_widget(bi)

        root.add_widget(self.bar_top)
        root.add_widget(self.stage)
        root.add_widget(self.strip_scroll)
        root.add_widget(self.bar_bottom)
        self.add_widget(root)

        self.scroll.bind(size=lambda *a: app.sync_image_size())
        self.image.bind(texture_size=lambda *a: app.sync_image_size())

    def set_chrome(self, visible):
        self.chrome = visible
        self.bar_top.height = dp(80) if visible else 0
        self.bar_top.opacity = 1 if visible else 0
        self.bar_top.disabled = not visible
        self.bar_bottom.height = dp(54) if visible else 0
        self.bar_bottom.opacity = 1 if visible else 0
        self.bar_bottom.disabled = not visible
        h = dp(96) if (visible and self.app.prefs_strip()) else 0
        self.strip_scroll.height = h
        self.strip_scroll.opacity = 1 if h else 0

    def _busy(self, pos):
        return self.b_prev.collide_point(*pos) or self.b_next.collide_point(*pos)

    def _dist(self):
        pts = [t.pos for t in self.touches.values()]
        if len(pts) < 2:
            return 0
        (x1, y1), (x2, y2) = pts[0], pts[1]
        return ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5

    def on_touch_down(self, touch):
        if self.stage.collide_point(*touch.pos) and not self._busy(touch.pos):
            if touch.x - self.stage.x < dp(52):
                self._bright_uid = touch.uid
                self._bright_y = touch.y
                self._bright_v = getattr(self.app, "brightness", 0.6)
                return True
            self.touches[touch.uid] = touch
            if len(self.touches) == 2:
                self._pinch0 = self._dist()
                self._scale0 = self.app.scale
                self.app.set_scroll(False)
                return True
            if touch.is_double_tap:
                self.app.toggle_zoom()
                return True
            self._tx, self._ty = touch.x, touch.y
        return super().on_touch_down(touch)

    def on_touch_move(self, touch):
        if touch.uid == self._bright_uid:
            h = max(dp(120), self.stage.height)
            self.app.set_brightness(self._bright_v + (touch.y - self._bright_y) / h)
            return True
        if touch.uid in self.touches and len(self.touches) == 2 and self._pinch0:
            d = self._dist()
            if d > 0 and self._pinch0 > 0:
                self.app.set_scale(self._scale0 * d / self._pinch0)
            return True
        return super().on_touch_move(touch)

    def on_touch_up(self, touch):
        if touch.uid == self._bright_uid:
            self._bright_uid = None
            return True
        pinch = len(self.touches) >= 2
        self.touches.pop(touch.uid, None)
        if len(self.touches) < 2:
            self._pinch0 = None
            self.app.set_scroll(self.app.scale > 1.01)
        if not pinch and self._tx is not None and self.stage.collide_point(*touch.pos):
            dx, dy = touch.x - self._tx, touch.y - self._ty
            self._tx = None
            if abs(dx) > dp(58) and abs(dx) > abs(dy) and self.app.scale <= 1.01:
                self.app.prev_item() if dx > 0 else self.app.next_item()
                return True
            if abs(dx) < dp(10) and abs(dy) < dp(10):
                self.set_chrome(not self.chrome)
                return True
        self._tx = None
        return super().on_touch_up(touch)
