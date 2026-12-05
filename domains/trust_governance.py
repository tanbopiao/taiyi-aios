"""可信与治理：五关闸门的能力域封装（实现在 governance.gates）。"""
from governance.gates import FiveGates


class GovernanceFacade:
    def __init__(self, audit=None):
        self.audit = audit
        self.gates = FiveGates(audit=audit)

    def vet(self, task: dict, domain_level: int) -> dict:
        return self.gates.run(task, domain_level)

    def stats(self) -> dict:
        """闸门放行/拒绝计数。"""
        return self.gates.stats()

    def records(self) -> list:
        """审计台账条目快照，供复核回放；无审计句柄时返回空表。"""
        return list(self.audit.entries) if self.audit is not None else []
