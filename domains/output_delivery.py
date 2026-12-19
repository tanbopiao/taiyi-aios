"""输出与交付域（v0.3）：内容安全检查项。
目标档位 L2——交付前过安全检查，命中即拦截并给出理由。
净化规则统一走 governance.sanitize（一处维护，处处生效）。"""

from governance.sanitize import check_text


class Delivery:
    """交付前内容安全检查：违禁模式、敏感号码、长度上限。

    - check(content) → {"ok": bool, "reasons": [...]}
    - deliver(content)：检查通过才放行
    """

    MAX_LEN = 100_000

    def check(self, content) -> dict:
        text = content if isinstance(content, str) else str(content)
        reasons = check_text(text)
        return {"ok": not reasons, "reasons": reasons}

    def deliver(self, content) -> dict:
        r = self.check(content)
        if not r["ok"]:
            return {"ok": False, "blocked": True, "reasons": r["reasons"]}
        return {"ok": True, "output": content}

    def run(self, task: dict) -> dict:
        return self.deliver(task.get("content", ""))
