import os
import re

from kivy.metrics import dp
from kivy.utils import platform

from uvk.config import ACCENT, TEXT


def natkey(s):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", s)]


def vtuple(v):
    nums = re.findall(r"\d+", v or "")
    t = tuple(int(x) for x in nums[:3])
    return t + (0,) * (3 - len(t))


def human(n):
    for unit in ("Б", "КБ", "МБ", "ГБ"):
        if n < 1024 or unit == "ГБ":
            return "{:.0f} {}".format(n, unit)
        n /= 1024.0


def styled(btn, color=ACCENT, size=15):
    btn.background_normal = ""
    btn.background_down = ""
    btn.background_color = color
    btn.color = TEXT
    btn.font_size = dp(size)
    return btn


def ui_thread(fn):
    if platform == "android":
        from android.runnable import run_on_ui_thread
        return run_on_ui_thread(fn)
    return fn


@ui_thread
def keep_screen(on):
    if platform != "android":
        return
    from jnius import autoclass
    activity = autoclass("org.kivy.android.PythonActivity").mActivity
    lp = autoclass("android.view.WindowManager$LayoutParams")
    win = activity.getWindow()
    if on:
        win.addFlags(lp.FLAG_KEEP_SCREEN_ON)
    else:
        win.clearFlags(lp.FLAG_KEEP_SCREEN_ON)


@ui_thread
def immersive(on):
    if platform != "android":
        return
    from jnius import autoclass
    activity = autoclass("org.kivy.android.PythonActivity").mActivity
    view = autoclass("android.view.View")
    decor = activity.getWindow().getDecorView()
    if on:
        flags = (view.SYSTEM_UI_FLAG_IMMERSIVE_STICKY | view.SYSTEM_UI_FLAG_FULLSCREEN |
                 view.SYSTEM_UI_FLAG_HIDE_NAVIGATION | view.SYSTEM_UI_FLAG_LAYOUT_STABLE |
                 view.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION | view.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN)
    else:
        flags = view.SYSTEM_UI_FLAG_VISIBLE
    decor.setSystemUiVisibility(flags)


@ui_thread
def copy_text(text):
    if platform != "android":
        return
    from jnius import autoclass, cast
    activity = autoclass("org.kivy.android.PythonActivity").mActivity
    context = autoclass("android.content.Context")
    clip = autoclass("android.content.ClipData")
    cm = cast("android.content.ClipboardManager",
              activity.getSystemService(context.CLIPBOARD_SERVICE))
    cm.setPrimaryClip(clip.newPlainText("Universal Viewer", text))


def open_url(url):
    if platform == "android":
        from jnius import autoclass
        intent = autoclass("android.content.Intent")
        uri = autoclass("android.net.Uri")
        activity = autoclass("org.kivy.android.PythonActivity").mActivity
        activity.startActivity(intent(intent.ACTION_VIEW, uri.parse(url)))
    else:
        import webbrowser
        webbrowser.open(url)


def has_all_files():
    if platform != "android":
        return True
    from jnius import autoclass
    build = autoclass("android.os.Build$VERSION")
    if build.SDK_INT < 30:
        return True
    return autoclass("android.os.Environment").isExternalStorageManager()


def request_all_files():
    if platform != "android":
        return
    from jnius import autoclass
    activity = autoclass("org.kivy.android.PythonActivity").mActivity
    intent = autoclass("android.content.Intent")
    settings = autoclass("android.provider.Settings")
    uri = autoclass("android.net.Uri")
    it = intent(settings.ACTION_MANAGE_APP_ALL_FILES_ACCESS_PERMISSION)
    it.setData(uri.parse("package:" + activity.getPackageName()))
    activity.startActivity(it)


def check_legacy_permission():
    if platform != "android":
        return True
    from android.permissions import Permission, check_permission, request_permissions
    if not check_permission(Permission.READ_EXTERNAL_STORAGE):
        request_permissions([Permission.READ_EXTERNAL_STORAGE])
        return False
    return True
