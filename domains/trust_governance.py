"""可信与治理：五关闸门的能力域封装（实现在 governance.gates）。"""
from governance.gates import FiveGates


from governance import permissions as perm


class GovernanceFacade:
    """闸门门面。锚定仍是硬条件：没 boot 拿 receipt，vet 一律被拒。"""

    def __init__(self, audit=None, state_dir: str = None):
        self.audit = audit
        self.state_dir = state_dir
        self.gates = FiveGates(audit=audit, state_dir=state_dir)

    def vet(self, task: dict, domain_level: int, op: str = perm.READ,
            receipt: dict = None) -> dict:
        return self.gates.run(task, domain_level, op=op, receipt=receipt)

    def stats(self) -> dict:
        """闸门放行/拒绝计数。"""
        return self.gates.stats()

    def records(self) -> list:
        """审计台账条目快照，供复核回放；无审计句柄时返回空表。"""
        return list(self.audit.entries) if self.audit is not None else []
