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
from uvk.helpers import styled


class StartScreen(Screen):
    def __init__(self, app, **kw):
        super().__init__(**kw)
        self.app = app
        root = BoxLayout(orientation="vertical", padding=dp(24), spacing=dp(12))
        root.add_widget(Label(text="Universal Viewer", font_size=dp(28), bold=True,
                              color=TEXT, size_hint_y=None, height=dp(50)))
        root.add_widget(Label(text="Изображения и PDF · вся папка", font_size=dp(13),
                              color=MUTED, size_hint_y=None, height=dp(24)))
        b = styled(Button(text="Открыть папку", size_hint_y=None, height=dp(54)))
        b.bind(on_release=lambda *a: app.open_folder())
        root.add_widget(b)
        self.recent_box = BoxLayout(orientation="vertical", spacing=dp(6), size_hint_y=None)
        self.recent_box.bind(minimum_height=self.recent_box.setter("height"))
        root.add_widget(self.recent_box)
        root.add_widget(Label(
            text="Свайп — листание · двойной тап — зум\n"
                 "Щипок — плавный зум · тап — скрыть панели\n"
                 "Стрелки по бокам · лента миниатюр снизу",
            font_size=dp(12), color=MUTED, halign="center"))
        self.add_widget(root)

    def refresh(self):
        self.recent_box.clear_widgets()
        for path in self.app.store.recent()[:4]:
            b = styled(Button(text="↺ " + os.path.basename(path.rstrip("/")),
                              size_hint_y=None, height=dp(46)), color=SURFACE, size=13)
            b.bind(on_release=lambda _b, p=path: self.app.open_recent(p))
            self.recent_box.add_widget(b)


class ViewScreen(Screen):
    def __init__(self, app, **kw):
        super().__init__(**kw)
        self.app = app
        self.touches = {}
        self._pinch0 = None
        self._scale0 = 1.0
        self._tx = self._ty = None
        self.chrome = True

        root = BoxLayout(orientation="vertical")

        self.top = BoxLayout(size_hint_y=None, height=dp(48), padding=dp(5), spacing=dp(5))
        for text, cb, w in (("Папка", app.open_folder, 82), ("🔍", app.search_dialog, 52),
                            ("⚙", app.settings_dialog, 52), ("⟳", app.check_updates_manual, 52)):
            b = styled(Button(text=text, size_hint_x=None, width=dp(w)), color=SURFACE, size=13)
            b.bind(on_release=lambda _b, c=cb: c())
            self.top.add_widget(b)
        self.title = Label(text="", color=TEXT, font_size=dp(12),
                           shorten=True, shorten_from="right")
        self.top.add_widget(self.title)

        self.stage = FloatLayout()
        self.scroll = ScrollView(do_scroll_x=False, do_scroll_y=False,
                                 size_hint=(1, 1), pos_hint={"x": 0, "y": 0})
        self.image = KivyImage(fit_mode="contain", size_hint=(None, None))
        self.scroll.add_widget(self.image)
        self.stage.add_widget(self.scroll)

        self.b_prev = styled(Button(text="‹", size_hint=(None, None), size=(dp(46), dp(92)),
                                    pos_hint={"x": 0.02, "center_y": 0.5}), color=ARROW_BG, size=32)
        self.b_next = styled(Button(text="›", size_hint=(None, None), size=(dp(46), dp(92)),
                                    pos_hint={"right": 0.98, "center_y": 0.5}), color=ARROW_BG, size=32)
        self.b_prev.bind(on_release=lambda *a: app.prev_item())
        self.b_next.bind(on_release=lambda *a: app.next_item())
        self.stage.add_widget(self.b_prev)
        self.stage.add_widget(self.b_next)

        self.strip_scroll = ScrollView(size_hint_y=None, height=dp(96),
                                       do_scroll_y=False, bar_width=dp(3))
        self.strip = BoxLayout(orientation="horizontal", size_hint_x=None,
                               spacing=dp(4), padding=dp(4))
        self.strip.bind(minimum_width=self.strip.setter("width"))
        self.strip_scroll.add_widget(self.strip)

        self.bottom = BoxLayout(size_hint_y=None, height=dp(54), padding=dp(5), spacing=dp(5))
        bp = styled(Button(text="Назад"), color=SURFACE)
        bp.bind(on_release=lambda *a: app.prev_item())
        bn = styled(Button(text="Вперёд"), color=ACCENT)
        bn.bind(on_release=lambda *a: app.next_item())
        bz = styled(Button(text="Зум", size_hint_x=None, width=dp(70)), color=SURFACE)
        bz.bind(on_release=lambda *a: app.toggle_zoom())
        bi = styled(Button(text="ℹ", size_hint_x=None, width=dp(52)), color=SURFACE)
        bi.bind(on_release=lambda *a: app.info_dialog())
        self.counter = Label(text="0 / 0", color=CYAN, size_hint_x=None, width=dp(96))
        for w in (bp, self.counter, bn, bz, bi):
            self.bottom.add_widget(w)

        root.add_widget(self.top)
        root.add_widget(self.stage)
        root.add_widget(self.strip_scroll)
        root.add_widget(self.bottom)
        self.add_widget(root)

        self.scroll.bind(size=lambda *a: app.sync_image_size())
        self.image.bind(texture_size=lambda *a: app.sync_image_size())

    def set_chrome(self, visible):
        self.chrome = visible
        self.top.height = dp(48) if visible else 0
        self.top.opacity = 1 if visible else 0
        self.top.disabled = not visible
        self.bottom.height = dp(54) if visible else 0
        self.bottom.opacity = 1 if visible else 0
        self.bottom.disabled = not visible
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
        if touch.uid in self.touches and len(self.touches) == 2 and self._pinch0:
            d = self._dist()
            if d > 0 and self._pinch0 > 0:
                self.app.set_scale(self._scale0 * d / self._pinch0)
            return True
        return super().on_touch_move(touch)

    def on_touch_up(self, touch):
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
