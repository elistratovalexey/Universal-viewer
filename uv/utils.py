import ctypes
import datetime
import os
import re
import subprocess
import sys
import urllib.parse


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


def kind_full(item):
    t = item.get("type")
    return "cbz" if t == "cbz" else ("img" if t == "img" else "pdf")


def kind_thumb(item):
    t = item.get("type")
    return "thumb_cbz" if t == "cbz" else ("thumb_img" if t == "img" else "thumb_pdf")
