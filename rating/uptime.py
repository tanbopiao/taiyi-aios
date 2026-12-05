"""在役证据计数器（v0.3）：连续运行天数 → 档位资格，达阈值才可提交晋升。

修正（INV-UPTIME-01 / INV-RATING-SCHEMA-01）：
- 旧版把“天数”当档位写进台账（new_level=30，档位轴只有 1–5），是错的；
- 旧版用自报域名 in_service_counter 写档位，违反 manifest 单一事实来源；
- 现在只做三件事：记心跳、算连续天数、按固定表换算 1–5 档资格。
  真正写台账由 settle() 以 promote 事件提交，必须带复核人与核验人。
"""
import json
import os
import time

from rating.ledger import RatingLedger

THRESHOLD_DAYS = 30
TARGET_DOMAIN = "execution_control"

# 在役天数 → 可申报档位（0 表示还不够格）。口径写死在代码里，不接受调用方传档位。
LEVEL_TABLE = ((90, 5), (60, 4), (30, 3))


def eligible_level(days: int) -> int:
    """连续在役天数换算档位资格；不足 30 天返回 0。"""
    for need, level in LEVEL_TABLE:
        if days >= need:
            return level
    return 0


def _day(ts: float) -> str:
    return time.strftime("%Y-%m-%d", time.localtime(ts))


class InServiceCounter:
    """按天记录心跳，计算连续在役天数；达阈值且复核齐全才写晋升条目。

    - heartbeat()：记录一次心跳（同一天幂等）
    - consecutive_days()：从最近一次心跳往回数的连续天数
    - settle(ledger, old_level, reviewer, verifier)：达阈值且高于当前档位时提交晋升
    """

    def __init__(self, path: str):
        self.path = path
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        self.days = []
        self.settled_level = 0
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            self.days = data.get("days", [])
            self.settled_level = data.get("settled_level", data.get("settled_threshold", 0))

    def _save(self) -> None:
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump({"days": self.days, "settled_level": self.settled_level},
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

    def settle(self, ledger: RatingLedger, old_level: int, reviewer: str = "",
               verifier: str = "", domain: str = TARGET_DOMAIN) -> dict:
        days = self.consecutive_days()
        level = eligible_level(days)
        if level == 0:
            return {"settled": False, "consecutive_days": days, "reason": "below threshold"}
        if level <= max(self.settled_level, old_level):
            return {"settled": False, "consecutive_days": days, "reason": "no level gain"}
        entry = ledger.append(
            domain=domain, old_level=old_level, new_level=level,
            evidence=f"in-service: {days} consecutive days (threshold {THRESHOLD_DAYS})",
            event_type="promote", reviewer=reviewer, verifier=verifier, in_service=True)
        self.settled_level = level
        self._save()
        return {"settled": True, "consecutive_days": days, "level": level, "entry": entry}
