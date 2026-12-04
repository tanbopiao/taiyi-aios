"""四层权限闸：读 / 写 / 执行 / 审批。
能力定权限：能力档位达不到，高层权限不开放；
敏感操作（审批、对外发布、删除类）要求最高档并强制审计。"""

READ, WRITE, EXECUTE, APPROVE = "read", "write", "execute", "approve"
OP_MIN_LEVEL = {READ: 1, WRITE: 2, EXECUTE: 3, APPROVE: 4}
SENSITIVE_OPS = frozenset({APPROVE})
MAX_LEVEL = 4  # 敏感操作要求最高档（L4 条件自治）


class PermissionDenied(PermissionError):
    def __init__(self, domain: str, op: str, domain_level: int, required: int):
        self.domain, self.op, self.domain_level, self.required = domain, op, domain_level, required
        super().__init__(f"[{domain}] level {domain_level} < required {required} for op '{op}'")


def required_level(op: str) -> int:
    if op not in OP_MIN_LEVEL:
        raise ValueError(f"unknown op: {op}")
    return OP_MIN_LEVEL[op]


def is_sensitive(op: str) -> bool:
    return op in SENSITIVE_OPS


def check(domain_id: str, domain_level: int, op: str) -> None:
    """档位不够即拦截，越权零容忍。"""
    need = required_level(op)
    if domain_level < need:
        raise PermissionDenied(domain_id, op, domain_level, need)
    if is_sensitive(op) and domain_level < MAX_LEVEL:
        raise PermissionDenied(domain_id, op, domain_level, MAX_LEVEL)
