import json
import os


class Store:
    def __init__(self, directory):
        self.dir = directory
        os.makedirs(directory, exist_ok=True)
        self.path = os.path.join(directory, "settings.json")
        self.data = {}
        self.load()

    def load(self):
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                self.data = json.load(f)
        except Exception:
            self.data = {}

    def save(self):
        try:
            with open(self.path, "w", encoding="utf-8") as f:
                json.dump(self.data, f)
        except Exception:
            pass

    def get(self, key, default=None):
        return self.data.get(key, default)

    def set(self, key, value):
        self.data[key] = value
        self.save()

    def push_recent(self, folder):
        rec = self.data.get("recent", [])
        if folder in rec:
            rec.remove(folder)
        rec.insert(0, folder)
        self.data["recent"] = rec[:6]
        self.save()

    def recent(self):
        return [p for p in self.data.get("recent", []) if os.path.isdir(p)]

    def set_pos(self, folder, name):
        self.data.setdefault("pos", {})[folder] = name
        self.save()

    def get_pos(self, folder):
        return self.data.get("pos", {}).get(folder, "")
