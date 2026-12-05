"""评级台账：append-only，SHA-256 链式哈希，篡改即断链。

schema v2（INV-RATING-SCHEMA-01）：
- event_type：snapshot（状态快照，old==new）/ promote（档位晋升，old!=new）；
- reviewer / verifier：复核人与核验人，晋升时必填且不得为同一人；
- in_service：是否有在役证据（结构化布尔，不再写在 evidence 字符串里）；
- 档位只允许 1–5；v0.3 旧条目（无 schema 字段）仍按旧口径验链，但一旦出现 v2，
  后续条目不得退回旧口径，避免“删字段重算哈希”的洗白路径。
"""
import hashlib
import json
import os
import time

GENESIS = "0" * 64
MIN_LEVEL, MAX_LEVEL = 1, 5
EVENT_TYPES = ("snapshot", "promote")

_LEGACY_KEYS = ("seq", "ts", "domain", "old_level", "new_level", "evidence", "prev_hash")
_V2_KEYS = _LEGACY_KEYS + ("event_type", "reviewer", "verifier", "in_service", "schema")


class LedgerSchemaError(ValueError):
    """台账条目不合法：档位越界、晋升缺复核、字段缺失等。"""


def _payload(entry: dict) -> dict:
    keys = _V2_KEYS if entry.get("schema") == "v2" else _LEGACY_KEYS
    return {k: entry.get(k) for k in keys}


def _entry_hash(entry: dict) -> str:
    raw = json.dumps(_payload(entry), ensure_ascii=False, sort_keys=True).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


class RatingLedger:
    def __init__(self, path: str):
        self.path = path
        os.makedirs(os.path.dirname(path), exist_ok=True)
        self.entries = []
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                self.entries = [json.loads(line) for line in f if line.strip()]

    def append(self, domain: str, old_level: int, new_level: int, evidence: str,
               event_type: str = "snapshot", reviewer: str = "", verifier: str = "",
               in_service: bool = False) -> dict:
        self._validate(domain, old_level, new_level, event_type, reviewer, verifier, in_service)
        entry = {
            "seq": len(self.entries) + 1,
            "ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            "domain": domain,
            "old_level": old_level,
            "new_level": new_level,
            "evidence": evidence,
            "prev_hash": self.entries[-1]["entry_hash"] if self.entries else GENESIS,
            "event_type": event_type,
            "reviewer": reviewer,
            "verifier": verifier,
            "in_service": bool(in_service),
            "schema": "v2",
        }
        entry["entry_hash"] = _entry_hash(entry)
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
        self.entries.append(entry)
        return entry

    @staticmethod
    def _validate(domain, old_level, new_level, event_type, reviewer, verifier, in_service):
        if not domain or domain == "in_service_counter":
            raise LedgerSchemaError(f"domain 必须是已登记的能力域：{domain!r}")
        if event_type not in EVENT_TYPES:
            raise LedgerSchemaError(f"event_type 越界：{event_type!r}")
        for lv, name in ((old_level, "old_level"), (new_level, "new_level")):
            if not isinstance(lv, int) or not (MIN_LEVEL <= lv <= MAX_LEVEL):
                raise LedgerSchemaError(f"{name} 必须是 1–5 的档位：{lv!r}")
        if event_type == "promote":
            if old_level == new_level:
                raise LedgerSchemaError("promote 必须体现档位变化（old != new）")
            if not reviewer or not verifier:
                raise LedgerSchemaError("promote 必须写明复核人与核验人")
            if reviewer == verifier:
                raise LedgerSchemaError("复核人与核验人不得为同一人")
            if not in_service:
                raise LedgerSchemaError("promote 必须带在役证据（in_service=True）")

    def verify(self) -> bool:
        prev = GENESIS
        seen_v2 = False
        last_seq = 0
        for e in self.entries:
            if e.get("prev_hash") != prev:
                return False
            if e.get("entry_hash") != _entry_hash(e):
                return False
            # 不允许“删掉 v2 字段退回旧口径”来洗白，也不允许 seq 倒退
            if e.get("schema") == "v2":
                seen_v2 = True
            elif seen_v2:
                return False
            if not isinstance(e.get("seq"), int) or e["seq"] <= last_seq:
                return False
            last_seq = e["seq"]
            prev = e["entry_hash"]
        return True

    def level_of(self, domain: str, default: int = None):
        for e in reversed(self.entries):
            if e["domain"] == domain and e.get("event_type") != "snapshot":
                return e["new_level"]
        return default
