GITHUB_REPO = "elistratovalexey/Universal-viewer"
API_URL = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"
TAGS_URL = f"https://api.github.com/repos/{GITHUB_REPO}/tags"
RELEASES_URL = f"https://github.com/{GITHUB_REPO}/releases"

IMG_EXTS = {".jpg", ".jpeg", ".jfif", ".jpe", ".png", ".bmp", ".gif", ".webp",
            ".tif", ".tiff", ".ico", ".tga", ".psd", ".ppm", ".pgm", ".pbm",
            ".avif", ".heic", ".heif", ".svg", ".svgz"}
ANIM_EXTS = {".gif", ".webp"}
BACKGROUNDS = {"Тёмный": "#121319", "Графит": "#22252c",
               "Сепия": "#2b2519", "Светлый": "#e8e4dc"}
STRIP_MAX = 600

ORG = "elistratovalexey"
APP = "UniversalViewer"
