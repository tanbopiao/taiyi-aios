"""进化内核分身：太一基座的自进化循环。

种子投喂制：全域真值 → 评审门预检（凭证据）→ 转译为种子 → 投喂进化 → 台账留痕。

v0.4 修正（INV-EVO-EVIDENCE-01 / INV-EVO-TRACE-01）：
- 评审门不再认「自报 true」。每门必须交一份可机验证据：
      {"uri": "docs/...md", "sha256": "...", "issuer": "评审人", "ts": "2026-12-04"}
  运行时校验文件存在且哈希一致；缺证据即拦，不投喂。
- 被拦截的种子必须落台账（event=blocked），不再只活在内存报告里。
"""
import hashlib
import os

from core import anchor
from evolution.ledger import EvolutionLedger
from governance.gates import FiveGates, GateRejected
from governance import permissions as perm

REVIEW_GATES = (
    "spec_compliance",   # 规范符合性
    "naming",            # 命名口径
    "engineering",       # 工程质量
    "semantic_alignment",# 语义层对齐
    "review_record",     # 评审记录入档
)

EVIDENCE_KEYS = ("uri", "sha256", "issuer", "ts")


class SeedBlocked(Exception):
    """种子未过评审门预检，拦截不投喂。"""


def _file_sha(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


class EvolutionKernel:
    """进化内核分身：采集 → 预检 → 转译 → 投喂 → 记账。"""

    def __init__(self, state_dir: str = None, evidence_root: str = None):
        state_dir = state_dir or os.path.join(os.path.dirname(__file__), "..", "ledger")
        os.makedirs(state_dir, exist_ok=True)
        self.state_dir = state_dir
        self.evidence_root = evidence_root or os.path.join(
            os.path.dirname(__file__), "..")
        self.ledger = EvolutionLedger(os.path.join(state_dir, "evolution.jsonl"))
        self.receipt = anchor.boot(state_dir, actor="evolution-kernel")
        self.gates = FiveGates(state_dir=state_dir)
        self._fed_ids = {e["seed_id"] for e in self.ledger.entries
                         if e["record"].get("event") != "blocked"}

    # —— 评审门 ——
    def _check_evidence(self, gate: str, ev) -> str:
        """返回问题描述；空串表示通过。"""
        if not isinstance(ev, dict):
            return f"{gate}: 自报 true 不算过门，须交证据对象 {EVIDENCE_KEYS}"
        missing = [k for k in EVIDENCE_KEYS if not ev.get(k)]
        if missing:
            return f"{gate}: 证据缺字段 {missing}"
        if not ev["uri"].lower().endswith((".md", ".json", ".txt", ".py")):
            return f"{gate}: 证据须为仓内可读文件 {ev['uri']!r}"
        path = os.path.normpath(os.path.join(self.evidence_root, ev["uri"]))
        if not os.path.exists(path):
            return f"{gate}: 证据文件不存在 {ev['uri']!r}"
        if _file_sha(path) != ev["sha256"]:
            return f"{gate}: 证据哈希不符（文件被改动或凭据造假）{ev['uri']!r}"
        return ""

    def review(self, seed: dict) -> dict:
        """评审门预检：五门都要证据，缺一即拦。"""
        problems = [self._check_evidence(g, seed.get("review", {}).get(g))
                    for g in REVIEW_GATES]
        problems = [p for p in problems if p]
        if problems:
            raise SeedBlocked("review gates not passed: " + "; ".join(problems))
        try:
            self.gates.run({"id": seed["seed_id"], "action": "evolve", "payload": seed},
                           1, op=perm.READ, receipt=self.receipt)
        except GateRejected as exc:
            raise SeedBlocked(f"gates rejected: {exc}")
        return {"accepted": True, "seed_id": seed["seed_id"]}

    def transpile(self, seed: dict) -> dict:
        """转译为进化记录：确定性摘要，不携带后天数据。"""
        return {
            "event": "fed",
            "seed_id": seed["seed_id"],
            "source": seed.get("source", ""),
            "truth": seed.get("truth", ""),
            "review": {g: {k: seed["review"][g].get(k) for k in EVIDENCE_KEYS}
                       for g in REVIEW_GATES},
        }

    def _trace_blocked(self, seed: dict, reason: str) -> None:
        self.ledger.append({"event": "blocked", "seed_id": seed.get("seed_id", "?"),
                            "reason": reason})

    def feed(self, seed: dict) -> dict:
        """投喂：过评审门后写入进化台账；重复投喂幂等拒绝。"""
        if seed.get("seed_id") in self._fed_ids:
            return {"fed": False, "reason": "duplicate", "seed_id": seed.get("seed_id")}
        try:
            self.review(seed)
        except SeedBlocked as exc:
            self._trace_blocked(seed, str(exc))
            raise
        entry = self.ledger.append(self.transpile(seed))
        self._fed_ids.add(seed["seed_id"])
        return {"fed": True, "seq": entry["seq"], "seed_id": seed["seed_id"]}

    def cycle(self, seeds: list) -> dict:
        """一个元进化班次：批量投喂，输出班次报告。"""
        report = {"fed": [], "blocked": [], "duplicate": []}
        for seed in seeds:
            try:
                result = self.feed(seed)
            except SeedBlocked as exc:
                report["blocked"].append({"seed_id": seed.get("seed_id", "?"), "reason": str(exc)})
                continue
            (report["fed"] if result["fed"] else report["duplicate"]).append(result["seed_id"])
        report["ledger_ok"] = self.ledger.verify()
        report["blocked_traced"] = sum(1 for e in self.ledger.entries
                                       if e["record"].get("event") == "blocked")
        return report
