#!/usr/bin/env python3
"""一次性迁移：把 seeds/registry.json 的哈希口径从 v1 升到 v2。

v1 只哈希 7 字段（status/evidence 裸露在外）；v2 把二者纳入哈希并打 hash_schema 标记。
迁移只重算 statement_hash 与补字段，不改任何 statement/status/evidence 原文。

用法：python3 tools/migrate_seed_hash.py [path]
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from seeds.loader import entry_hash  # noqa: E402


def migrate(path: str) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    changed = 0
    for batch in data.get("batches", []):
        for e in batch["entries"]:
            e["hash_schema"] = "v2"
            new = entry_hash(e)
            if e.get("statement_hash") != new:
                e["statement_hash"] = new
                changed += 1
    data["hash_schema"] = "v2"
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
        f.write("\n")
    return {"entries": sum(len(b["entries"]) for b in data.get("batches", [])),
            "rehashed": changed}


if __name__ == "__main__":
    p = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "seeds", "registry.json")
    print(json.dumps(migrate(p), ensure_ascii=False))
