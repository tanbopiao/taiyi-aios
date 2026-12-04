"""进化内核分身：太一基座的自进化循环。
种子投喂制：全域真值 → 评审门预检 → 转译为种子 → 投喂进化 → 台账留痕。
上层无论如何进化，都跳不出 ROM 基因预设框架（ROM DNA 级内核种子已入主干：docs/seeds/SEED-ROM-DNA-CORE.md）。"""
import os

from evolution.ledger import EvolutionLedger
from governance.gates import FiveGates, GateRejected
from governance import permissions as perm

# 五项评审门（与 docs 评审门清单一致）：主干合并前逐项过检
REVIEW_GATES = (
    "spec_compliance",   # 规范符合性
    "naming",            # 命名口径
    "engineering",       # 工程质量
    "semantic_alignment",# 语义层对齐
    "review_record",     # 评审记录入档
)


class SeedBlocked(Exception):
    """种子未过评审门预检，拦截不投喂。"""


class EvolutionKernel:
    """进化内核分身：采集 → 预检 → 转译 → 投喂 → 记账。"""

    def __init__(self, state_dir: str = None):
        state_dir = state_dir or os.path.join(os.path.dirname(__file__), "..", "ledger")
        os.makedirs(state_dir, exist_ok=True)
        self.ledger = EvolutionLedger(os.path.join(state_dir, "evolution.jsonl"))
        self.gates = FiveGates()
        self._fed_ids = set(e["seed_id"] for e in self.ledger.entries)

    def review(self, seed: dict) -> dict:
        """评审门预检：五项缺一即拦截。"""
        missing = [g for g in REVIEW_GATES if not seed.get("review", {}).get(g)]
        if missing:
            raise SeedBlocked(f"review gates not passed: {missing}")
        # 复用五关闸门做行为面校验（校验/净化/限幅），闸门拒绝同样视为拦截
        try:
            self.gates.run({"id": seed["seed_id"], "action": "evolve", "payload": seed}, 1)
        except GateRejected as exc:
            raise SeedBlocked(f"gates rejected: {exc}")
        return {"accepted": True, "seed_id": seed["seed_id"]}

    def transpile(self, seed: dict) -> dict:
        """转译为进化记录：确定性摘要，不携带后天数据。"""
        return {
            "seed_id": seed["seed_id"],
            "source": seed.get("source", ""),
            "truth": seed.get("truth", ""),
            "review": dict(seed.get("review", {})),
        }

    def feed(self, seed: dict) -> dict:
        """投喂：过评审门后写入进化台账；重复投喂幂等拒绝。"""
        if seed["seed_id"] in self._fed_ids:
            return {"fed": False, "reason": "duplicate", "seed_id": seed["seed_id"]}
        self.review(seed)
        record = self.transpile(seed)
        entry = self.ledger.append(record)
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
        return report
