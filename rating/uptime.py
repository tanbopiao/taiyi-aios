"""在役证据计数器（v0.2）：连续运行天数记录，达阈值自动写入评级台账。
阈值口径与《评级规范》一致：连续 30 天在役。"""
import json
import os
import time

from rating.ledger import RatingLedger

THRESHOLD_DAYS = 30
DOMAIN = "in_service_counter"


def _day(ts: float) -> str:
    return time.strftime("%Y-%m-%d", time.localtime(ts))


class InServiceCounter:
    """按天记录心跳，计算连续在役天数；达 30 天把证据写入评级台账。

    - heartbeat()：记录一次心跳（同一天幂等）
    - consecutive_days()：从最近一次心跳往回数的连续天数
    - settle(ledger)：达阈值且未结算时，向台账追加证据条目
    """

    def __init__(self, path: str):
        self.path = path
        os.makedirs(os.path.dirname(path), exist_ok=True)
        self.days = []
        self.settled_threshold = 0
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            self.days = data.get("days", [])
            self.settled_threshold = data.get("settled_threshold", 0)

    def _save(self) -> None:
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump({"days": self.days, "settled_threshold": self.settled_threshold},
                      f, ensure_ascii=False)

    def heartbeat(self, ts: float = None) -> dict:
        day = _day(ts if ts is not None else time.time())
        if not self.days or self.days[-1] != day:
            self.days.append(day)
            self._save()
        return {"day": day, "consecutive_days": self.consecutive_days()}

    def consecutive_days(self) -> int:
        if not self.days:
            return 0
        count = 1
        base = time.mktime(time.strptime(self.days[-1], "%Y-%m-%d"))
        for day in reversed(self.days[:-1]):
            base -= 86400
            if _day(base) == day:
                count += 1
            else:
                break
        return count

    def settle(self, ledger: RatingLedger) -> dict:
        days = self.consecutive_days()
        if days < THRESHOLD_DAYS or self.settled_threshold >= days:
            return {"settled": False, "consecutive_days": days}
        entry = ledger.append(
            domain=DOMAIN, old_level=self.settled_threshold, new_level=days,
            evidence=f"in-service: {days} consecutive days (threshold {THRESHOLD_DAYS})")
        self.settled_threshold = days
        self._save()
        return {"settled": True, "entry": entry}
