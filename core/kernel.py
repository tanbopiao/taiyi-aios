"""兼容层：太一内核已并入 core.runtime 的密封入口。

保留本模块只为不打断既有 import；实际执行只有一条路——Runtime.submit，
且必须先 boot 拿到 anchor receipt。旧写法不再存在“闸门外单独调权限”的旁路。
"""
from core.runtime import Runtime, TaiyiKernel, open_runtime  # noqa: F401

__all__ = ["Runtime", "TaiyiKernel", "open_runtime"]
