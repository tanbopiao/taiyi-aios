"""执行管控域（v0.3）：重试/超时 + 批量执行 + 异常介入路径。
目标档位 L3——自治执行，异常触发介入：失败率过阈即熔断，人工复位后恢复。
入口自净：run/run_batch 收到输入先过共享净化，不信任调用方。"""
import time

from governance.sanitize import entry_guard


class AnomalyInterventionRequired(RuntimeError):
    """失败率过阈，自动执行熔断，等待人工介入。"""


class Executor:
    """重试 + 超时的任务执行器，v0.3 增加规模化与异常介入。

    - run(task)：单任务执行（重试/超时）
    - run_batch(tasks)：批量执行，逐任务隔离异常
    - 失败率监控：最近窗口内失败率 ≥ 阈值即熔断（intervention_required）
    - intervene(resolved_by)：人工介入复位，恢复自动执行
    """

    WINDOW = 10          # 失败率统计窗口
    FAIL_RATE = 0.5      # 熔断阈值

    def __init__(self, retries: int = 2, timeout: float = 5.0):
        self.retries = retries
        self.timeout = timeout
        self._results = []            # 最近 WINDOW 条 True/False
        self.intervention = None      # None=正常；dict=熔断中

    # —— 内部：单任务重试执行 ——
    def _run_one(self, task: dict) -> dict:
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

    def _observe(self, ok: bool) -> None:
        self._results.append(ok)
        self._results = self._results[-self.WINDOW:]
        if len(self._results) >= 3 and not self.intervention:
            fails = sum(1 for r in self._results if not r)
            if fails / len(self._results) >= self.FAIL_RATE:
                self.intervention = {
                    "reason": f"fail rate {fails}/{len(self._results)} >= {self.FAIL_RATE}",
                    "opened_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
                    "resolved_by": None,
                }

    def _guard(self) -> None:
        if self.intervention:
            raise AnomalyInterventionRequired(self.intervention["reason"])

    # —— 对外 ——
    @entry_guard
    def run(self, task: dict) -> dict:
        self._guard()
        r = self._run_one(task)
        self._observe(bool(r.get("ok")))
        return r

    @entry_guard
    def run_batch(self, tasks: list) -> dict:
        """规模化运行：逐任务执行，单任务异常不拖垮整批。"""
        self._guard()
        results = []
        for t in tasks:
            r = self._run_one(t)
            self._observe(bool(r.get("ok")))
            results.append(r)
            if self.intervention:  # 批中熔断即停，剩余任务不自动执行
                break
        return {"ok": True, "results": results,
                "intervention": self.intervention}

    def intervene(self, resolved_by: str) -> dict:
        """人工介入复位：记录处置人，恢复自动执行。"""
        if not self.intervention:
            return {"ok": False, "error": "no intervention pending"}
        self.intervention["resolved_by"] = resolved_by
        closed = dict(self.intervention)
        self.intervention = None
        self._results = []
        return {"ok": True, "closed": closed}
