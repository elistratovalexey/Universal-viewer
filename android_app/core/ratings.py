import json
import os


class Ratings:
    def __init__(self, path):
        self.path = path
        self.data = {}
        try:
            with open(path, "r", encoding="utf-8") as f:
                self.data = json.load(f)
        except Exception:
            self.data = {}

    def get(self, file):
        return int(self.data.get(os.path.abspath(file), 0))

    def set(self, file, value):
        key = os.path.abspath(file)
        if value:
            self.data[key] = int(value)
        else:
            self.data.pop(key, None)
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            with open(self.path, "w", encoding="utf-8") as f:
                json.dump(self.data, f)
        except Exception:
            pass
