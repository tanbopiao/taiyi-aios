"""种子加载器：读取 registry.json，做 schema、域映射与哈希复核。

种子是经交叉核验后沉淀进基座的稳定陈述：
- fact：实体 / 谱系 / 权限等事实；
- rule：必须遵守的口径与红线。

纯标准库，零第三方依赖；与 domains/manifest.json 的域编号对齐，不接受自报域。
"""
import hashlib
import json
import os

from domains import registry as manifest_registry

DEFAULT_REGISTRY = os.path.join(os.path.dirname(__file__), "registry.json")
DEFAULT_BATCH_DIR = os.path.join(os.path.dirname(__file__), "batches")

KINDS = frozenset({"fact", "rule"})
CONFIDENCE = frozenset({"high", "medium", "low"})
REQUIRED_FIELDS = ("seed_id", "domain", "kind", "title", "statement",
                   "confidence", "status", "evidence", "source")


class SeedError(ValueError):
    """种子登记不合规：字段缺失、域无效、种类/置信度越界或哈希不匹配。"""


def _hash_payload(entry: dict) -> dict:
    return {k: entry[k] for k in (
        "seed_id", "domain", "kind", "title", "statement",
        "confidence", "source")}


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
            stored = e.get("statement_hash")
            if not stored:
                problems.append(f"{sid}: 缺 statement_hash")
            elif stored != entry_hash(e):
                problems.append(f"{sid}: 哈希不匹配")
        return problems


def load_batch_files(batch_dir: str = None) -> list:
    """读取 batches/*.json 的独立批次文件，按文件名排序返回。

    独立批次让新增种子只动一个小文件，不必重写整份 registry.json；
    合并时以 batch_id 去重，registry.json 内的批次优先。
    """
    d = batch_dir or DEFAULT_BATCH_DIR
    if not os.path.isdir(d):
        return []
    out = []
    for name in sorted(os.listdir(d)):
        if not name.endswith(".json"):
            continue
        with open(os.path.join(d, name), "r", encoding="utf-8") as f:
            batch = json.load(f)
        if isinstance(batch, dict) and "batch_id" in batch and "entries" in batch:
            out.append(batch)
    return out


def load_registry(path: str = None, batch_dir: str = None) -> SeedRegistry:
    path = path or DEFAULT_REGISTRY
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    known = {b.get("batch_id") for b in data.get("batches", [])}
    for batch in load_batch_files(batch_dir):
        if batch["batch_id"] not in known:
            data.setdefault("batches", []).append(batch)
            known.add(batch["batch_id"])
    reg = SeedRegistry(data)
    problems = reg.verify()
    if problems:
        raise SeedError("; ".join(problems))
    return reg
