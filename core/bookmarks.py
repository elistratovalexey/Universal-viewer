import json
import os


class Bookmarks:
    def __init__(self, path):
        self.path = path
        self.data = {}
        try:
            with open(path, "r", encoding="utf-8") as f:
                self.data = json.load(f)
        except Exception:
            self.data = {}

    def _save(self):
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            with open(self.path, "w", encoding="utf-8") as f:
                json.dump(self.data, f)
        except Exception:
            pass

    def has(self, folder, name):
        return name in self.data.get(folder, [])

    def toggle(self, folder, name):
        lst = self.data.setdefault(folder, [])
        if name in lst:
            lst.remove(name)
            on = False
        else:
            lst.append(name)
            on = True
        self._save()
        return on

    def items(self, folder):
        return list(self.data.get(folder, []))
