"""权限等级：能力域封装（实现在 governance.permissions）。"""
from governance import permissions as perm


class PermissionFacade:
    @staticmethod
    def check(domain_id: str, domain_level: int, op: str) -> None:
        perm.check(domain_id, domain_level, op)

    @staticmethod
    def required_level(op: str) -> int:
        return perm.required_level(op)
