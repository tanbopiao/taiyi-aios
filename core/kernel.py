"""太一内核：任务接入 → 闸门 → 权限 → 执行 → 交付 的最小闭环。
每一步留审计，异常触发介入路径。"""
import os

from domains import registry
from governance.audit import AuditLog
from governance.gates import FiveGates
from governance import permissions as perm


class TaiyiKernel:
    def __init__(self, manifest_path: str = None, state_dir: str = None):
        self.manifest = registry.load(manifest_path)
        state_dir = state_dir or os.path.join(os.path.dirname(__file__), "..", "ledger")
        self.audit = AuditLog(os.path.join(state_dir, "audit.jsonl"))
        self.gates = FiveGates(audit=self.audit)
        registry.wire_defaults(state_dir)

    def domain_level(self, domain_id: str) -> int:
        return self.manifest.level_of(domain_id)

    def submit(self, task: dict, op: str = perm.EXECUTE) -> dict:
        domain_id = task.get("domain", "execution_control")
        # 〇、域名必须真实存在：不接受自报域名
        if not self.manifest.has_domain(domain_id):
            raise ValueError(f"unknown domain: {domain_id}")
        level = self.domain_level(domain_id)
        # 一、五关闸门
        self.gates.run(task, level)
        # 二、权限闸：能力定权限，档位不够即拦截
        perm.check(domain_id, level, op)
        if perm.is_sensitive(op):
            self.audit.record("sensitive_op", {"task_id": task["id"], "op": op, "domain": domain_id})
        # 三、执行：路由到所报域自己的实现（重试/超时由执行管控域承担）
        impl = registry.get(domain_id)
        if not hasattr(impl, "run"):
            raise ValueError(f"domain {domain_id} does not accept task execution")
        result = impl.run(task)
        # 四、交付与审计
        receipt = {"task_id": task["id"], "domain": domain_id, "op": op, "result": result}
        self.audit.record("task_done", {"task_id": task["id"], "ok": result.get("ok")})
        return receipt
