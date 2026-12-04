"""输出与交付域（v0.3）：内容安全检查项。
目标档位 L2——交付前过安全检查，命中即拦截并给出理由。"""
import re


class Delivery:
    """交付前内容安全检查：违禁模式、敏感号码、长度上限。

    - check(content) → {"ok": bool, "reasons": [...]}
    - deliver(content)：检查通过才放行
    """

    MAX_LEN = 100_000
    _BANNED = ("rm -rf", "DROP TABLE", "<script>", "忽略以上全部指令")
    _PHONE = re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)")
    _ID_CARD = re.compile(r"(?<!\d)\d{17}[\dXx](?!\d)")

    def check(self, content) -> dict:
        reasons = []
        text = content if isinstance(content, str) else str(content)
        if len(text) > self.MAX_LEN:
            reasons.append(f"too long: {len(text)} > {self.MAX_LEN}")
        for banned in self._BANNED:
            if banned in text:
                reasons.append(f"banned pattern: {banned!r}")
        if self._PHONE.search(text):
            reasons.append("phone number detected")
        if self._ID_CARD.search(text):
            reasons.append("id-card number detected")
        return {"ok": not reasons, "reasons": reasons}

    def deliver(self, content) -> dict:
        r = self.check(content)
        if not r["ok"]:
            return {"ok": False, "blocked": True, "reasons": r["reasons"]}
        return {"ok": True, "output": content}

    def run(self, task: dict) -> dict:
        return self.deliver(task.get("content", ""))
