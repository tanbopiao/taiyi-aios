#!/usr/bin/env python3
"""太一基座行为回归入口。

① 跑全量代码单测；② 校验 evals/golden/*.json 结构完整。
全绿才允许进入合并过闸（gates/checklist.md）。
"""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GOLDEN = Path(__file__).resolve().parent / "golden"

REQUIRED_KEYS = {"id", "domain", "input", "expect_contains", "expect_not"}
KNOWN_DOMAINS = {
    "task_ingest", "task_planning", "agent_orchestration",
    "resource_scheduling", "execution_control", "context_memory",
    "model_inference", "tools_skills", "multi_agent_comms",
    "output_delivery", "trust_governance", "permission_tiering",
}


def check_golden():
    problems = []
    cases = sorted(GOLDEN.glob("*.json"))
    if not cases:
        print(f"[golden] 警告：{GOLDEN} 下暂无黄金题（目录已就绪）")
        return problems, 0
    seen_ids = set()
    for path in cases:
        try:
            case = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            problems.append(f"{path.name}: JSON 解析失败（{exc}）")
            continue
        missing = REQUIRED_KEYS - set(case)
        if missing:
            problems.append(f"{path.name}: 缺字段 {sorted(missing)}")
        cid = case.get("id", "")
        if cid in seen_ids:
            problems.append(f"{path.name}: 题号重复 {cid}")
        seen_ids.add(cid)
        if case.get("domain") not in KNOWN_DOMAINS:
            problems.append(f"{path.name}: domain 不在 12 能力域内")
    return problems, len(cases)


def main():
    print("== ① 代码单测 ==")
    suite = unittest.defaultTestLoader.discover(str(ROOT / "tests"))
    result = unittest.TextTestRunner(verbosity=1).run(suite)
    tests_ok = result.wasSuccessful()

    print("== ② 黄金题集结构 ==")
    problems, count = check_golden()
    print(f"[golden] 题目数：{count}，结构问题：{len(problems)}")
    for p in problems:
        print(f"  - {p}")

    golden_ok = not problems
    print("== 结果 ==")
    print(f"单测：{'绿' if tests_ok else '红'}；黄金题：{'绿' if golden_ok else '红'}")
    sys.exit(0 if (tests_ok and golden_ok) else 1)


if __name__ == "__main__":
    main()
