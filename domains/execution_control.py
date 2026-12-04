"""执行管控：重试 + 超时的任务执行器。"""
import time


class Executor:
    def __init__(self, retries: int = 2, timeout: float = 5.0):
        self.retries = retries
        self.timeout = timeout

    def run(self, task: dict) -> dict:
        handler = task.get("handler")
        if not callable(handler):
            return {"ok": True, "output": f"accepted: {task['action']}"}
        last = None
        for attempt in range(1, self.retries + 1):
            try:
                start = time.time()
                out = handler(task)
                if time.time() - start > self.timeout:
                    raise TimeoutError("handler exceeded timeout")
                return {"ok": True, "output": out, "attempts": attempt}
            except Exception as exc:  # 异常触发介入路径
                last = exc
        return {"ok": False, "error": str(last), "attempts": self.retries}
