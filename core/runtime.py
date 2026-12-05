"""密封运行时：太一基座唯一对外执行入口。

对外只暴露两个动作：
    rt = Runtime(state_dir=...);  rt.boot("actor");  rt.submit(task, op)

为什么这样才叫“有约束力”：
- 闸门 / 权限 / 锚定 / 审计 全在 Runtime 内部，一次跑完；
- 调用方拿不到可自由拼装的执行路径；
- 不 boot 就没有 receipt，submit 直接 AnchorMissing，绕不过去，也忘不掉。

危险原语（exec / 文件写 / 出站）不在本模块导出，域实现由 registry 内部路由。
"""
import os
import warnings

from core import anchor
from domains import registry
from governance import permissions as perm
from governance.audit import AuditLog
from governance.gates import FiveGates


class Runtime:
    def __init__(self, manifest_path: str = None, state_dir: str = None, actor: str = "runtime"):
        self.manifest = registry.load(manifest_path)
        self.state_dir = state_dir or os.path.join(os.path.dirname(__file__), "..", "ledger")
        os.makedirs(self.state_dir, exist_ok=True)
        self.manifest_path = manifest_path
        self.actor = actor
        self.audit = AuditLog(os.path.join(self.state_dir, "audit.jsonl"))
        self.gates = FiveGates(audit=self.audit, state_dir=self.state_dir,
                              manifest_path=manifest_path)
        self.receipt = None
        registry.wire_defaults(self.state_dir)

    # —— 锚定 ——
    def boot(self, actor: str = None) -> dict:
        self.actor = actor or self.actor
        self.receipt = anchor.boot(self.state_dir, self.manifest_path, self.actor)
        return self.receipt

    # —— 唯一执行入口 ——
    def submit(self, task: dict, op: str = perm.EXECUTE) -> dict:
        if self.receipt is None:
            raise anchor.AnchorMissing("no boot receipt: run boot() before submit()")
        domain_id = task.get("domain", "execution_control")
        if not self.manifest.has_domain(domain_id):
            raise ValueError(f"unknown domain: {domain_id}")
        level = self.manifest.level_of(domain_id)
        # 五关（校验/净化/授权/限幅/审计）一次跑完；授权关内含锚定校验
        self.gates.run(task, level, op=op, receipt=self.receipt)
        impl = registry.get(domain_id)
        if not hasattr(impl, "run"):
            raise ValueError(f"domain {domain_id} does not accept task execution")
        result = impl.run(task)
        self.audit.record("task_done", {"task_id": task.get("id"), "ok": result.get("ok"),
                                        "op": op, "actor": self.actor})
        return {"task_id": task["id"], "domain": domain_id, "op": op, "result": result}


def open_runtime(state_dir: str = None, actor: str = "runtime") -> Runtime:
    """便捷入口：创建并立即 boot。生产环境请显式调用 boot 以便留痕。"""
    rt = Runtime(state_dir=state_dir, actor=actor)
    rt.boot()
    return rt


class TaiyiKernel(Runtime):
    """旧入口保留为别名，行为与 Runtime 一致（不再有绕过路径）。"""

    def __init__(self, manifest_path: str = None, state_dir: str = None):
        warnings.warn("TaiyiKernel 已并入 Runtime，请直接使用 core.runtime.Runtime",
                      DeprecationWarning, stacklevel=2)
        super().__init__(manifest_path=manifest_path, state_dir=state_dir)
