"""审计日志：append-only JSONL，链式哈希。敏感操作强制审计。"""
import hashlib
import json
import os
import time

GENESIS = "0" * 64


class AuditLog:
    def __init__(self, path: str):
        self.path = path
        os.makedirs(os.path.dirname(path), exist_ok=True)
        self.entries = []
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                self.entries = [json.loads(line) for line in f if line.strip()]

    def record(self, event: str, detail: dict) -> dict:
        prev_hash = self.entries[-1]["entry_hash"] if self.entries else GENESIS
        entry = {
            "seq": len(self.entries) + 1,
            "ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            "event": event,
            "detail": detail,
            "prev_hash": prev_hash,
        }
        raw = json.dumps(entry, ensure_ascii=False, sort_keys=True).encode("utf-8")
        entry["entry_hash"] = hashlib.sha256(raw).hexdigest()
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
        self.entries.append(entry)
        return entry

    def verify(self) -> bool:
        prev = GENESIS
        for e in self.entries:
            raw = json.dumps({k: e[k] for k in ("seq", "ts", "event", "detail", "prev_hash")},
                             ensure_ascii=False, sort_keys=True).encode("utf-8")
            if e["prev_hash"] != prev or e["entry_hash"] != hashlib.sha256(raw).hexdigest():
                return False
            prev = e["entry_hash"]
        return True
