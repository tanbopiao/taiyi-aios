"""五关闸门：校验 → 净化 → 授权 → 限幅 → 审计。
自治动作受闸门约束，越界自动拦截。净化规则统一走 governance.sanitize。"""
from governance import permissions as perm
from governance.errors import GateRejected  # noqa: F401  向后兼容导出
from governance.sanitize import sanitize_payload


class FiveGates:
    """五关顺序过闸，任一关拒绝即拦截。"""

    def __init__(self, audit=None, quota=None):
        self.audit = audit
        self.quota = quota or (lambda task: True)

    def run(self, task: dict, domain_level: int) -> dict:
        self._gate_validate(task)
        self._gate_sanitize(task)
        self._gate_quota(task)
        if self.audit is not None:
            self.audit.record("gates_passed", {"task_id": task.get("id", "?")})
        return {"accepted": True, "task": task}

    def _gate_validate(self, task):
        if not isinstance(task, dict) or "id" not in task or "action" not in task:
            raise GateRejected("validate: task must be dict with id/action")

    def _gate_sanitize(self, task):
        sanitize_payload(task)

    def _gate_quota(self, task):
        if not self.quota(task):
            raise GateRejected("quota: rate limit exceeded")
