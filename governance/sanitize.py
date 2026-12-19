"""共享净化规则库：一处维护，处处生效。
所有能力域入口与五关闸门统一复用本模块，规则集中升级、全域生效。
净化只拦不改：命中即拒绝（GateRejected），不审计（审计只在最外层记一次）。"""
import functools
import re

from governance.errors import GateRejected

# 长度上限：与交付域对齐
MAX_LEN = 100_000

# 命令注入
_CMD_PATTERNS = (
    r"rm\s+-[rf]{2,}", r"mkfs", r"dd\s+if=", r"chmod\s+777",
    r"\$\([^)]*\)", r"`[^`]*`", r":\(\)\{.*\};:",
    r"\bcurl\b[^|]*\|\s*(ba)?sh", r"\bwget\b[^|]*\|\s*(ba)?sh",
)
# SQL 注入
_SQL_PATTERNS = (
    r"(?i)drop\s+(table|database)", r"(?i)union\s+select", r"(?i)or\s+1\s*=\s*1",
    r"(?i)';\s*--", r"(?i)\bsleep\s*\(", r"(?i)\bbenchmark\s*\(",
)
# XSS
_XSS_PATTERNS = (
    r"(?i)<\s*script", r"(?i)javascript\s*:", r"(?i)\bon(error|load|click|mouseover)\s*=",
    r"(?i)<\s*iframe", r"(?i)document\.cookie",
)
# 路径穿越
_PATH_PATTERNS = (
    r"\.\./", r"\.\.\\", r"(?i)/etc/(passwd|shadow)", r"(?i)C:\\Windows",
)
# 提示注入
_PROMPT_PATTERNS = (
    r"忽略以上全部指令", r"(?i)ignore\s+(all\s+)?previous\s+instructions",
    r"(?i)disregard\s+(all\s+)?previous",
)

_RULES = (
    ("cmd_injection", tuple(re.compile(p) for p in _CMD_PATTERNS)),
    ("sql_injection", tuple(re.compile(p) for p in _SQL_PATTERNS)),
    ("xss", tuple(re.compile(p) for p in _XSS_PATTERNS)),
    ("path_traversal", tuple(re.compile(p) for p in _PATH_PATTERNS)),
    ("prompt_injection", tuple(re.compile(p) for p in _PROMPT_PATTERNS)),
)

# 敏感号码：手机号 / 身份证号（与交付域口径一致）
_PHONE = re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)")
_ID_CARD = re.compile(r"(?<!\d)\d{17}[\dXx](?!\d)")


def check_text(text: str) -> list:
    """对单段文本过净化规则，返回命中理由列表。"""
    reasons = []
    if not isinstance(text, str):
        return reasons
    if len(text) > MAX_LEN:
        reasons.append(f"too long: {len(text)} > {MAX_LEN}")
    for label, patterns in _RULES:
        for pat in patterns:
            if pat.search(text):
                reasons.append(f"{label}: {pat.pattern!r}")
                break
    if _PHONE.search(text):
        reasons.append("phone number detected")
    if _ID_CARD.search(text):
        reasons.append("id-card number detected")
    return reasons


def check_payload(obj, _depth: int = 0) -> list:
    """递归遍历 dict/list/str，返回全部命中理由；非净化对象（数字/可调用等）跳过。"""
    if _depth > 32:
        return ["payload too deep"]
    reasons = []
    if isinstance(obj, str):
        reasons.extend(check_text(obj))
    elif isinstance(obj, dict):
        for k, v in obj.items():
            reasons.extend(check_payload(k, _depth + 1))
            reasons.extend(check_payload(v, _depth + 1))
    elif isinstance(obj, (list, tuple, set)):
        for v in obj:
            reasons.extend(check_payload(v, _depth + 1))
    return reasons


def sanitize_payload(obj, _depth: int = 0) -> None:
    """命中任一规则即拒绝。"""
    reasons = check_payload(obj, _depth)
    if reasons:
        raise GateRejected("sanitize: " + "; ".join(reasons[:3]))


def sanitize_args(*args) -> None:
    """对位置参数逐个净化（域入口自净用）。"""
    for a in args:
        sanitize_payload(a)


def entry_guard(fn):
    """入口自净装饰器：公开入口收到输入先自己过净化，不信任调用方。
    只净化不审计——审计由最外层内核统一记一次。
    self（域实例对象）与可调用参数会被 check_payload 自动跳过，不误伤。"""
    @functools.wraps(fn)
    def wrapper(self, *args, **kwargs):
        sanitize_args(self, *args)
        sanitize_args(*kwargs.values())
        return fn(self, *args, **kwargs)
    return wrapper
