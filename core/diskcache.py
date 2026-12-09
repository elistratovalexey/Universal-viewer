"""Кэш отрендеренных страниц на диске."""
import hashlib
import os


class DiskCache:
    def __init__(self, root, max_mb=256):
        self.root = root
        self.max = max_mb * 1024 * 1024
        os.makedirs(root, exist_ok=True)
        self._writes = 0

    def key(self, *parts):
        return hashlib.sha1("|".join(str(p) for p in parts).encode("utf-8")).hexdigest()

    def path(self, k):
        return os.path.join(self.root, k[:2], k + ".bin")

    def get(self, k):
        p = self.path(k)
        try:
            with open(p, "rb") as f:
                os.utime(p, None)
                return f.read()
        except Exception:
            return None

    def put(self, k, data):
        p = self.path(k)
        try:
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "wb") as f:
                f.write(data)
        except Exception:
            return
        self._writes += 1
        if self._writes % 60 == 0:
            self.prune()

    def prune(self):
        files = []
        for dirpath, _dirs, names in os.walk(self.root):
            for n in names:
                fp = os.path.join(dirpath, n)
                try:
                    st = os.stat(fp)
                    files.append((st.st_atime, st.st_size, fp))
                except Exception:
                    pass
        total = sum(f[1] for f in files)
        if total <= self.max:
            return
        for _at, size, fp in sorted(files):
            try:
                os.remove(fp)
                total -= size
            except Exception:
                pass
            if total <= self.max:
                break
