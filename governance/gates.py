"""五关闸门：校验 → 净化 → 授权 → 限幅 → 审计。

自治动作受闸门约束，越界自动拦截；拦截事件写入审计台账，规则集可注入。

设计要点（对应 INV-GATE-05 / INV-SANITIZE-01）：
- 五关在这里全跑，授权不再是闸门外的一次“顺手调用”；
- 授权关内置锚定校验：没有 boot receipt，闸门直接拒，绕过 = 不可用；
- 净化先归一化（NFKC + 空白折叠 + 零宽字符清除）再匹配，变体不再漏；
- 每次拦截都留痕（gate_rejected），放行留痕（gates_passed），并计放行/拒绝数。
"""
import hashlib
import json
import re
import time
import unicodedata

from core import anchor
from governance import permissions as perm

GATE_ORDER = ("validate", "sanitize", "authorize", "quota", "audit")

# 归一化后再匹配的危险模式（多空格/制表符/全角都被折叠掉）
_BANNED = (
    re.compile(r"\bdrop\s+table\b"),
    re.compile(r"<\s*script"),
    re.compile(r"javascript\s*:"),
    re.compile(r"\bmkfs(\.|\s)"),
    re.compile(r"\bdd\s+if="),
    re.compile(r":\(\)\s*\{.*\}\s*;\s*:"),            # fork bomb
)

DEFAULT_BANNED = ("rm -rf", "DROP TABLE", "<script>")

_ZERO_WIDTH = dict.fromkeys(map(ord, "\u200b\u200c\u200d\ufeff"), None)


def _normalize(text: str) -> str:
    """统一大小写与空白，抹掉全角/零宽伪装。"""
    text = unicodedata.normalize("NFKC", text)
    text = text.translate(_ZERO_WIDTH)
    text = re.sub(r"\s+", " ", text)
    return text.lower().strip()


def _is_rm_wipe(norm: str) -> bool:
    """rm 后跟递归+强制标志即视为清库命令，兼容 -rf / -fr / -r -f / -f -r。"""
    m = re.search(r"\brm\b((?:\s+-[a-z]+){1,4})", norm)
    if not m:
        return False
    letters = m.group(1).replace("-", "").replace(" ", "")
    return ("r" in letters) and ("f" in letters)


def _iter_strings(obj):
    """递归取出任务里的全部字符串（键与值都扫）。"""
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for k, v in obj.items():
            yield str(k)
            yield from _iter_strings(v)
    elif isinstance(obj, (list, tuple, set)):
        for item in obj:
            yield from _iter_strings(item)


class GateRejected(Exception):
    pass


class TokenBucket:
    """限幅关：吞吐与突发双限，默认 20/s、突发 40。"""

    def __init__(self, rate_per_sec: float = 20.0, burst: int = 40):
        self.rate, self.burst = rate_per_sec, burst
        self.tokens = float(burst)
        self.last = time.time()

    def allow(self) -> bool:
        now = time.time()
        self.tokens = min(self.burst, self.tokens + (now - self.last) * self.rate)
        self.last = now
        if self.tokens >= 1:
            self.tokens -= 1
            return True
        return False


class FiveGates:
    """五关顺序过闸，任一关拒绝即拦截；授权关强制锚定。

    默认 op 是最小权限 READ——要写、要执行必须显式声明，不声明不放大。

    - audit: 可选审计台账（AuditLog）；被拒与放行事件都写入台账。
    - quota: 可选限流函数，缺省用内置 TokenBucket（不再默认一律放行）。
    - banned: 可选额外禁词（字面量），叠加在内置正则表之上，可注入。
    """

    def __init__(self, audit=None, quota=None, banned=None, state_dir: str = None,
                 manifest_path: str = None):
        self.audit = audit
        self.state_dir = state_dir or "./ledger"
        self.manifest_path = manifest_path
        self.bucket = TokenBucket()
        self.quota = quota or (lambda task: self.bucket.allow())
        self.banned = tuple(banned) if banned else ()
        self._stats = {"accepted": 0, "rejected": 0}

    def stats(self) -> dict:
        """放行/拒绝计数，供审计与复核读取。"""
        return dict(self._stats)

    def run(self, task: dict, domain_level: int, op: str = perm.READ,
            receipt: dict = None) -> dict:
        trace = []
        try:
            self._gate_validate(task)
            trace.append("validate")
            self._gate_sanitize(task)
            trace.append("sanitize")
            actor = self._gate_authorize(task, domain_level, op, receipt)
            trace.append("authorize")
            self._gate_quota(task)
            trace.append("quota")
        except GateRejected:
            self._stats["rejected"] += 1
            raise
        self._stats["accepted"] += 1
        trace.append("audit")
        self._gate_audit(task, trace, actor)
        return {"accepted": True, "task": task, "gates": list(GATE_ORDER), "actor": actor}

    def _reject(self, gate: str, reason: str, task):
        tid, domain = "?", None
        if isinstance(task, dict):
            tid = task.get("id", "?")
            domain = task.get("domain")
        if self.audit is not None:
            self.audit.record("gate_rejected", {
                "gate": gate, "reason": reason, "task_id": tid, "domain": domain,
            })
        raise GateRejected(f"{gate}: {reason}")

    # ①校验
    def _gate_validate(self, task):
        if not isinstance(task, dict) or "id" not in task or "action" not in task:
            self._reject("validate", "task must be dict with id/action", task)

    # ②净化
    def _gate_sanitize(self, task):
        # 直接扫原文字符串，不先 json.dumps——否则制表符会被转成 "\t" 两个字符，绕过归一化
        extra = tuple(_normalize(b) for b in self.banned)
        for text in _iter_strings(task):
            for form in (_normalize(text), _normalize(text).replace(" ", "")):
                if _is_rm_wipe(form):
                    self._reject("sanitize", "banned pattern 'rm -rf'", task)
                for pat in _BANNED:
                    if pat.search(form):
                        self._reject("sanitize", f"banned pattern {pat.pattern!r}", task)
                for lit in extra:
                    if lit and (lit in form or lit.replace(" ", "") in form):
                        self._reject("sanitize", f"banned pattern {lit!r}", task)

    # ③授权（权限 + 锚定，二者缺一不可）
    def _gate_authorize(self, task, domain_level, op, receipt):
        # 权限不足保留原异常类型，调用方仍能精确区分“越权”与“未锚定”
        perm.check(task.get("domain", "execution_control"), domain_level, op)
        try:
            return anchor.verify(receipt, self.state_dir, self.manifest_path)
        except anchor.AnchorMissing as exc:
            raise GateRejected(f"authorize: {exc}") from exc

    # ④限幅
    def _gate_quota(self, task):
        if not self.quota(task):
            self._reject("quota", "rate limit exceeded", task)

    # ⑤审计（记录五关全部通过 + 任务指纹，供事后回溯）
    def _gate_audit(self, task, trace, actor):
        if self.audit is None:
            return
        fp = hashlib.sha256(json.dumps(task, ensure_ascii=False, sort_keys=True,
                                       default=str).encode("utf-8")).hexdigest()[:16]
        self.audit.record("gates_passed", {
            "task_id": task.get("id", "?"), "gates": list(trace),
            "actor": (actor or {}).get("actor"), "nonce": (actor or {}).get("nonce"),
            "task_fp": fp,
        })
