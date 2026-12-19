"""智能体编排域（v0.2）：注册发现 + 角色路由。
目标档位 L2——编排决策可审计，路由不越权限档位。
入口自净：register/route/discover/run 收到输入先过共享净化，不信任调用方。"""

from governance.sanitize import entry_guard


class AgentDirectory:
    """智能体注册表：按角色注册、发现与路由。

    - register(agent_id, roles, handler)：roles 为角色列表，handler 可选
    - discover(role)：按角色发现，返回智能体 id 列表
    - route(task)：按 task["role"] 路由到匹配智能体；无匹配即拒绝
    """

    def __init__(self):
        self._agents = {}

    @entry_guard
    def register(self, agent_id: str, roles: list, handler=None) -> dict:
        if not agent_id or agent_id in self._agents:
            raise ValueError(f"invalid or duplicate agent id: {agent_id!r}")
        roles = [r for r in (roles or []) if r]
        if not roles:
            raise ValueError(f"agent {agent_id} needs at least one role")
        self._agents[agent_id] = {"id": agent_id, "roles": list(roles), "handler": handler}
        return self._agents[agent_id]

    @entry_guard
    def discover(self, role: str) -> list:
        return [a["id"] for a in self._agents.values() if role in a["roles"]]

    @entry_guard
    def route(self, task: dict) -> dict:
        role = task.get("role")
        if not role:
            return {"ok": False, "error": "task has no role"}
        candidates = self.discover(role)
        if not candidates:
            return {"ok": False, "error": f"no agent registered for role: {role}"}
        agent_id = sorted(candidates)[0]  # 确定性路由：同角色按 id 序取首
        agent = self._agents[agent_id]
        out = agent["handler"](task) if callable(agent["handler"]) else f"routed: {task.get('action','')}"
        return {"ok": True, "agent": agent_id, "role": role, "output": out}

    @entry_guard
    def run(self, task: dict) -> dict:
        action = task.get("action", "route")
        if action == "discover":
            return {"ok": True, "output": self.discover(task.get("role", ""))}
        return self.route(task)
