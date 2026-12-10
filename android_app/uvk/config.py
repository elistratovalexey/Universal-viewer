APP_VERSION = "0.0.0"

GITHUB_REPO = "elistratovalexey/Universal-viewer"
API_URL = "https://api.github.com/repos/{}/releases/latest".format(GITHUB_REPO)
TAGS_URL = "https://api.github.com/repos/{}/tags".format(GITHUB_REPO)
RELEASES_URL = "https://github.com/{}/releases".format(GITHUB_REPO)

IMG_EXTS = {".jpg", ".jpeg", ".jfif", ".jpe", ".png", ".bmp", ".gif", ".webp",
            ".tif", ".tiff", ".ico", ".tga", ".psd", ".ppm", ".avif", ".heic", ".heif"}
SORTS = ["Имя", "Дата", "Размер"]

BG = (0.070, 0.075, 0.098, 1)
SURFACE = (0.106, 0.118, 0.157, 1)
ACCENT = (0.184, 0.435, 0.867, 1)
CYAN = (0.133, 0.827, 0.933, 1)
TEXT = (0.914, 0.906, 0.886, 1)
MUTED = (0.651, 0.678, 0.769, 1)
ARROW_BG = (0.110, 0.125, 0.173, 0.72)

ZOOM_MAX = 6.0
FULL_MAX_W = 2400
THUMB_W = 150
CACHE_MAX = 8
STRIP_MAX = 400

HQ_MAX_W = 4096
GALLERY_REQ = 1001
