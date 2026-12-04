"""可信与治理：五关闸门的能力域封装（实现在 governance.gates）。"""
from governance.gates import FiveGates


class GovernanceFacade:
    def __init__(self, audit=None):
        self.gates = FiveGates(audit=audit)

    def vet(self, task: dict, domain_level: int) -> dict:
        return self.gates.run(task, domain_level)
