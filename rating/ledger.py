"""评级台账：append-only，SHA-256 链式哈希，篡改即断链。
对外提交、参编材料与客户演示的档位与数据，一律从本台账出。"""
import hashlib
import json
import os
import time

GENESIS = "0" * 64


def _entry_hash(entry: dict) -> str:
    payload = {k: entry[k] for k in ("seq", "ts", "domain", "old_level", "new_level", "evidence", "prev_hash")}
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


class RatingLedger:
    def __init__(self, path: str):
        self.path = path
        os.makedirs(os.path.dirname(path), exist_ok=True)
        self.entries = []
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                self.entries = [json.loads(line) for line in f if line.strip()]

    def append(self, domain: str, old_level: int, new_level: int, evidence: str) -> dict:
        prev_hash = self.entries[-1]["entry_hash"] if self.entries else GENESIS
        entry = {
            "seq": len(self.entries) + 1,
            "ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            "domain": domain,
            "old_level": old_level,
            "new_level": new_level,
            "evidence": evidence,
            "prev_hash": prev_hash,
        }
        entry["entry_hash"] = _entry_hash(entry)
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
        self.entries.append(entry)
        return entry

    def verify(self) -> bool:
        prev = GENESIS
        for e in self.entries:
            if e["prev_hash"] != prev or e["entry_hash"] != _entry_hash(e):
                return False
            prev = e["entry_hash"]
        return True
