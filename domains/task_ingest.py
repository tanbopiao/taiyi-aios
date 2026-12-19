"""任务接入：令牌桶限幅的 intake，超限拒绝。
入口自净：run(task) 收到输入先过共享净化，不信任调用方。"""
import time

from governance.sanitize import entry_guard


class Intake:
    def __init__(self, rate_per_sec: float = 10.0, burst: int = 20):
        self.rate = rate_per_sec
        self.tokens = float(burst)
        self.burst = burst
        self.last = time.time()

    def allow(self) -> bool:
        now = time.time()
        self.tokens = min(self.burst, self.tokens + (now - self.last) * self.rate)
        self.last = now
        if self.tokens >= 1:
            self.tokens -= 1
            return True
        return False

    @entry_guard
    def run(self, task: dict) -> dict:
        """统一域入口：先净化再限幅，超限拒绝。"""
        ok = self.allow()
        return {"ok": ok, "output": "accepted" if ok else "rate limited"}
