"""model inference 能力域：v0.1 接口占位，档位 L1。"""


class Stub:
    def run(self, task: dict) -> dict:
        return {"ok": True, "output": f"{ 'model_inference'.replace('_',' ') } stub: {task.get('action','')}"}
