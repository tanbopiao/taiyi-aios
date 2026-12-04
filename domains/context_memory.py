"""上下文记忆：文件持久化的键值记忆，写入受权限闸约束。"""
import json
import os


class MemoryStore:
    def __init__(self, path: str):
        self.path = path
        os.makedirs(os.path.dirname(path), exist_ok=True)
        self._data = {}
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                self._data = json.load(f)

    def read(self, key: str, default=None):
        return self._data.get(key, default)

    def write(self, key: str, value) -> None:
        self._data[key] = value
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump(self._data, f, ensure_ascii=False, indent=1)

    def delete(self, key: str) -> bool:
        if key in self._data:
            del self._data[key]
            with open(self.path, "w", encoding="utf-8") as f:
                json.dump(self._data, f, ensure_ascii=False, indent=1)
            return True
        return False
