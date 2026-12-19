"""任务规划域（v0.2）：DAG 任务拆解与依赖排序。
目标档位 L2——关键决策标记人工拍板，规划结果不自动执行。
入口自净：decompose/run 收到输入先过共享净化，不信任调用方。"""
from collections import deque

from governance.sanitize import entry_guard


class CyclicDependencyError(ValueError):
    """任务依赖图中存在环。"""


class Planner:
    """把目标拆解为带依赖的任务 DAG，并给出可执行顺序。

    - decompose(goal, tasks)：tasks = [{"id","title","deps":[...],"key_decision":bool}]
    - topo_order()：拓扑排序，环即拒绝（CyclicDependencyError）
    - key_decisions()：列出需人工拍板的关键决策（L2 语义：不自动执行）
    """

    def __init__(self):
        self._tasks = {}

    @entry_guard
    def decompose(self, goal: str, tasks: list) -> dict:
        if not goal or not isinstance(goal, str):
            raise ValueError("goal must be a non-empty string")
        self._tasks = {}
        for t in tasks:
            tid = t.get("id")
            if not tid or tid in self._tasks:
                raise ValueError(f"invalid or duplicate task id: {tid!r}")
            self._tasks[tid] = {
                "id": tid,
                "title": t.get("title", tid),
                "deps": list(t.get("deps", [])),
                "key_decision": bool(t.get("key_decision", False)),
            }
        for t in self._tasks.values():  # 依赖必须指向已声明任务
            for dep in t["deps"]:
                if dep not in self._tasks:
                    raise ValueError(f"unknown dependency: {t['id']} -> {dep}")
        order = self.topo_order()
        return {"goal": goal, "tasks": list(self._tasks.values()), "order": order}

    def topo_order(self) -> list:
        indeg = {tid: 0 for tid in self._tasks}
        dependents = {tid: [] for tid in self._tasks}
        for t in self._tasks.values():
            for dep in t["deps"]:
                indeg[t["id"]] += 1
                dependents[dep].append(t["id"])
        queue = deque(sorted(tid for tid, d in indeg.items() if d == 0))
        order = []
        while queue:
            tid = queue.popleft()
            order.append(tid)
            for nxt in dependents[tid]:
                indeg[nxt] -= 1
                if indeg[nxt] == 0:
                    queue.append(nxt)
        if len(order) != len(self._tasks):
            raise CyclicDependencyError("dependency cycle detected")
        return order

    def key_decisions(self) -> list:
        return [t["id"] for t in self._tasks.values() if t["key_decision"]]

    @entry_guard
    def run(self, task: dict) -> dict:
        """域入口：action=plan 执行拆解；action=decisions 列关键决策。"""
        action = task.get("action", "plan")
        if action == "decisions":
            return {"ok": True, "output": self.key_decisions()}
        plan = self.decompose(task.get("goal", ""), task.get("tasks", []))
        return {"ok": True, "output": plan}
