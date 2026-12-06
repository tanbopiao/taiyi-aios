"""能力域注册表：12 域的唯一事实来源，档位与证据以 manifest 为准。"""
import json
import os

DEFAULT_MANIFEST = os.path.join(os.path.dirname(__file__), "manifest.json")


class Manifest:
    def __init__(self, data: dict):
        self.data = data
        self._by_id = {d["id"]: d for d in data["domains"]}

    def level_of(self, domain_id: str) -> int:
        return self._by_id[domain_id]["level"]

    def has_domain(self, domain_id: str) -> bool:
        return domain_id in self._by_id

    def overall(self) -> int:
        return min(d["level"] for d in self.data["domains"])

    def weakest(self) -> list:
        floor = self.overall()
        return [d["id"] for d in self.data["domains"] if d["level"] == floor]


def load(path: str = None) -> Manifest:
    path = path or DEFAULT_MANIFEST
    with open(path, "r", encoding="utf-8") as f:
        return Manifest(json.load(f))


_IMPL = {}


class DomainNotRegistered(KeyError):
    """请求了注册表中尚未实现的能力域。

    继承 KeyError 以兼容既有 ``except KeyError`` 捕获；新代码应优先捕获本类型。
    """


def register(domain_id: str, impl):
    _IMPL[domain_id] = impl


def get(domain_id: str):
    if domain_id not in _IMPL:
        raise DomainNotRegistered(f"domain not implemented: {domain_id}")
    return _IMPL[domain_id]


def wire_defaults(state_dir: str = None) -> None:
    """把已实现的能力域接进注册表（v0.3 内置实现）。"""
    import os
    from domains.execution_control import Executor
    from domains.task_ingest import Intake
    from domains.task_planning import Planner
    from domains.agent_orchestration import AgentDirectory
    from domains.multi_agent_comms import Handshake
    from domains.output_delivery import Delivery
    from domains.context_memory import MemoryStore
    from domains.trust_governance import GovernanceFacade
    from domains.permission_tiering import PermissionFacade

    state_dir = state_dir or os.path.join(os.path.dirname(__file__), "..", "ledger")
    register("execution_control", Executor())
    register("task_ingest", Intake())
    register("task_planning", Planner())
    register("agent_orchestration", AgentDirectory())
    register("multi_agent_comms", Handshake())
    register("output_delivery", Delivery())
    register("context_memory", MemoryStore(os.path.join(state_dir, "memory.json")))
    register("trust_governance", GovernanceFacade())
    register("permission_tiering", PermissionFacade())
