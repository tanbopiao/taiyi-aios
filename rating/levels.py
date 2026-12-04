"""自治程度五档（评级主轴）。
等级不是能力多少，是人退到多远：能力域回答「有什么」，自治程度回答「谁在驱动」。"""

LEVELS = {
    1: {"code": "A1", "name": "人工全程", "definition": "人逐步驱动，机器执行；每一步由人发起与确认"},
    2: {"code": "A2", "name": "人工监督", "definition": "机器执行，人确认关键节点（发布、支付、对外动作）"},
    3: {"code": "A3", "name": "异常介入", "definition": "规模化运行，日常无需人参与，异常触发人工介入"},
    4: {"code": "A4", "name": "条件自治", "definition": "治理约束下条件性自治，越界自动拦截"},
    5: {"code": "A5", "name": "自治闭环", "definition": "自治运行＋自治优化，证据链可第三方复核"},
}

MIN_LEVEL, MAX_LEVEL = 1, 5


def level_info(level: int) -> dict:
    if level not in LEVELS:
        raise ValueError(f"unknown level: {level}")
    return LEVELS[level]


def promote(level: int) -> int:
    """每级定义为「上一级全部子项＋新增域达标＋自治档位提升」。"""
    if level >= MAX_LEVEL:
        raise ValueError("already at max level")
    return level + 1
