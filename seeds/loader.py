"""种子加载器：读取 registry.json，做 schema、域映射与哈希复核。

哈希口径 v2（INV-SEED-HASH-01）：
旧版只哈希 7 个字段，status 与 evidence 不在保护范围内——把 verified 改成
unverified、删掉证据定位，哈希都不变。v0.3 起二者纳入哈希，并要求 hash_schema="v2"；
旧条目由 tools/migrate_seed_hash.py 一次性重算迁移。

状态机（只认这四个）：
    unverified → candidate → reviewed → verified[-日期]
verified 必须带非空 evidence 与 source.report，否则视为自报，校验不通过。
"""
import hashlib
import json
import os
import re

from domains import registry as manifest_registry

DEFAULT_REGISTRY = os.path.join(os.path.dirname(__file__), "registry.json")

KINDS = frozenset({"fact", "rule"})
CONFIDENCE = frozenset({"high", "medium", "low"})
REQUIRED_FIELDS = ("seed_id", "domain", "kind", "title", "statement",
                   "confidence", "status", "evidence", "source", "hash_schema")
STATUS_RE = re.compile(
    r"^(unverified|candidate|reviewed|verified(-\d{4}-\d{2}-\d{2})?"
    r"|pending-inservice(-\d{4}-\d{2}-\d{2})?)$")
HASH_KEYS = ("seed_id", "domain", "kind", "title", "statement",
             "confidence", "source", "status", "evidence")


class SeedError(ValueError):
    """种子登记不合规：字段缺失、域无效、种类/置信度越界或哈希不匹配。"""


def _hash_payload(entry: dict) -> dict:
    return {k: entry.get(k) for k in HASH_KEYS}


def entry_hash(entry: dict) -> str:
    raw = json.dumps(_hash_payload(entry), ensure_ascii=False,
                     sort_keys=True).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


class SeedRegistry:
    def __init__(self, data: dict, manifest=None):
        self.data = data
        self.manifest = manifest or manifest_registry.load()
        self.entries = [e for b in data.get("batches", []) for e in b["entries"]]

    def by_domain(self, domain: str) -> list:
        return [e for e in self.entries if e["domain"] == domain]

    def by_kind(self, kind: str) -> list:
        return [e for e in self.entries if e["kind"] == kind]

    def verify(self) -> list:
        """返回问题清单；空列表即全部通过。"""
        problems = []
        seen_ids = set()
        for e in self.entries:
            sid = e.get("seed_id", "<missing>")
            for field in REQUIRED_FIELDS:
                if field not in e or e[field] in (None, ""):
                    problems.append(f"{sid}: 缺字段 {field}")
            if sid in seen_ids:
                problems.append(f"{sid}: seed_id 重复")
            seen_ids.add(sid)
            if e.get("kind") not in KINDS:
                problems.append(f"{sid}: kind 越界 {e.get('kind')!r}")
            if e.get("confidence") not in CONFIDENCE:
                problems.append(f"{sid}: confidence 越界 {e.get('confidence')!r}")
            if not self.manifest.has_domain(e.get("domain", "")):
                problems.append(f"{sid}: 域未登记 {e.get('domain')!r}")
            if e.get("hash_schema") != "v2":
                problems.append(f"{sid}: hash_schema 必须是 v2（旧口径不保护 status/evidence）")
            status = e.get("status", "")
            if not STATUS_RE.match(str(status)):
                problems.append(f"{sid}: status 越界 {status!r}")
            elif str(status).startswith("verified"):
                if len(str(e.get("evidence", "")).strip()) < 2:
                    problems.append(f"{sid}: verified 但 evidence 为空/过短（自报核验）")
                src = e.get("source") or {}
                if not src.get("report"):
                    problems.append(f"{sid}: verified 但缺 source.report（无从溯源）")
            stored = e.get("statement_hash")
            if not stored:
                problems.append(f"{sid}: 缺 statement_hash")
            elif stored != entry_hash(e):
                problems.append(f"{sid}: 哈希不匹配")
        return problems


def load_registry(path: str = None) -> SeedRegistry:
    path = path or DEFAULT_REGISTRY
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    reg = SeedRegistry(data)
    problems = reg.verify()
    if problems:
        raise SeedError("; ".join(problems))
    return reg
