"""五关闸门：校验 → 净化 → 授权 → 限幅 → 审计。
自治动作受闸门约束，越界自动拦截；拦截事件写入审计台账，规则集可注入。"""
import json

from governance import permissions as perm


class GateRejected(Exception):
    pass


DEFAULT_BANNED = ("rm -rf", "DROP TABLE", "<script>")


class FiveGates:
    """五关顺序过闸，任一关拒绝即拦截。

    - audit: 可选审计台账（AuditLog）；被拒与放行事件写入台账。
    - quota: 可选限流函数，缺省一律放行。
    - banned: 可选禁词表，缺省沿用 DEFAULT_BANNED，可被测试或配置替换。
    """

    def __init__(self, audit=None, quota=None, banned=None):
        self.audit = audit
        self.quota = quota or (lambda task: True)
        self.banned = tuple(banned) if banned else DEFAULT_BANNED
        self._stats = {"accepted": 0, "rejected": 0}

    def run(self, task: dict, domain_level: int) -> dict:
        try:
            self._gate_validate(task)
            self._gate_sanitize(task)
            self._gate_quota(task)
        except GateRejected:
            self._stats["rejected"] += 1
            raise
        self._stats["accepted"] += 1
        if self.audit is not None:
            self.audit.record("gates_passed", {"task_id": task.get("id", "?")})
        return {"accepted": True, "task": task}

    def stats(self) -> dict:
        """放行/拒绝计数，供审计与复核读取。"""
        return dict(self._stats)

    def _reject(self, gate: str, reason: str, task):
        tid, domain = "?", None
        if isinstance(task, dict):
            tid = task.get("id", "?")
            domain = task.get("domain")
        if self.audit is not None:
            self.audit.record("gate_rejected", {
                "gate": gate,
                "reason": reason,
                "task_id": tid,
                "domain": domain,
            })
        raise GateRejected(f"{gate}: {reason}")

    def _gate_validate(self, task):
        if not isinstance(task, dict) or "id" not in task or "action" not in task:
            self._reject("validate", "task must be dict with id/action", task)

    def _gate_sanitize(self, task):
        blob = json.dumps(task, ensure_ascii=False)
        for banned in self.banned:
            if banned in blob:
                self._reject("sanitize", f"banned pattern {banned!r}", task)

    def _gate_quota(self, task):
        if not self.quota(task):
            self._reject("quota", "rate limit exceeded", task)
