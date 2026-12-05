#!/usr/bin/env python3
"""文档漂移闸：核对 docs/INVARIANTS.md 与 governance/invariants.py 的双向一致。

只查四件事，任一条不满足即非零退出：
1. 表里每个 INV 在代码里存在；
2. 代码里每个 INV 在表里登记；
3. 表里的 code_ref（file::symbol）真实存在且可导入；
4. 口径原文一致（防止表里写一套、代码里写另一套）。

这就是“把克制从文档搬进代码”的机械化闭口——文档不再是承诺，而是编译输入。
"""
import importlib
import os
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)

ROW = re.compile(r"^\|\s*(INV-[A-Z0-9\-]+)\s*\|\s*(.+?)\s*\|\s*([\w./]+\.py::[\w.]+)\s*\|\s*$")


def parse_table(path: str) -> dict:
    rows = {}
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            m = ROW.match(line.strip())
            if m:
                rows[m.group(1)] = {"statement": m.group(2), "code_ref": m.group(3)}
    return rows


def _resolve(code_ref: str) -> bool:
    path, _, symbol = code_ref.partition("::")
    mod = path[:-3].replace("/", ".")
    try:
        obj = importlib.import_module(mod)
    except Exception:
        return False
    target = obj
    for part in symbol.split("."):
        if not hasattr(target, part):
            return False
        target = getattr(target, part)
    return True


def check() -> list:
    from governance.invariants import REGISTRY
    table = parse_table(os.path.join(HERE, "docs", "INVARIANTS.md"))
    problems = []
    for inv_id, row in table.items():
        if inv_id not in REGISTRY:
            problems.append(f"{inv_id}: 表里有，代码里没有断言")
            continue
        inv = REGISTRY[inv_id]
        if inv.code_ref != row["code_ref"]:
            problems.append(f"{inv_id}: 代码锚点不一致（表 {row['code_ref']} / 代码 {inv.code_ref}）")
        if inv.statement.strip() != row["statement"].strip():
            problems.append(f"{inv_id}: 口径原文不一致")
        if not _resolve(row["code_ref"]):
            problems.append(f"{inv_id}: 代码锚点不存在 {row['code_ref']}")
    for inv_id in REGISTRY:
        if inv_id not in table:
            problems.append(f"{inv_id}: 代码里有，表里未登记")
    return problems


if __name__ == "__main__":
    problems = check()
    if problems:
        print("文档漂移闸：不通过")
        for p in problems:
            print(" -", p)
        raise SystemExit(1)
    print(f"文档漂移闸：通过（{len(parse_table(os.path.join(HERE, 'docs', 'INVARIANTS.md')))} 条不变量双向一致）")
