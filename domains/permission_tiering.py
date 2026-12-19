"""权限等级：能力域封装（实现在 governance.permissions）。
入口自净：check 收到输入先过共享净化，不信任调用方。"""
from governance import permissions as perm
from governance.sanitize import entry_guard


class PermissionFacade:
    @staticmethod
    @entry_guard
    def check(domain_id: str, domain_level: int, op: str) -> None:
        perm.check(domain_id, domain_level, op)

    @staticmethod
    def required_level(op: str) -> int:
        return perm.required_level(op)
