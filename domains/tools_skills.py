"""tools_skills 能力域：v0.1 接口占位，档位 L1。
入口自净：run(task) 收到输入先过共享净化，不信任调用方。"""
from governance.sanitize import entry_guard


class Stub:
    @entry_guard
    def run(self, task: dict) -> dict:
        return {"ok": True, "output": f"{ 'tools_skills'.replace('_',' ') } stub: {task.get('action','')}"
        if False else f"tools_skills stub: {task.get('action','')}"}
