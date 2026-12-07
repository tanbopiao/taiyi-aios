#!/usr/bin/env python3
"""太一 · AI OS 基座 —— 单文件 CLI 入口。

子命令：
  status      查看 12 域档位与整体评级（木桶口径）
  invariants  跑 13 条结构不变量，输出 total / failed
  gates       五关闸门探针：临时状态目录跑一次良性任务，展示闸门统计
  seeds       种子登记册体检：数量、分布、哈希校验
  self-assess 评级自评（委托 self_assess.py）

用法：
  python3 taiko.py <子命令> [参数]
"""
import argparse
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from domains import registry  # noqa: E402
from governance import permissions as perm  # noqa: E402
from governance.audit import AuditLog  # noqa: E402
from governance.gates import FiveGates, GateRejected  # noqa: E402
from seeds.loader import load_registry  # noqa: E402


# ---------- 通用 ----------

def _manifest_path(args):
    return getattr(args, "manifest", None)


def _ledger_path(name):
    return os.path.join(HERE, "ledger", name)


def _rating_chain_ok(path):
    """校验评级台账 prev_hash 链式完整性；文件不存在视为通过（干净检出）。"""
    if not os.path.exists(path):
        return True, "无评级台账（干净检出），跳过"
    prev = "0" * 64
    n = 0
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            entry = json.loads(line)
            if entry.get("prev_hash") != prev:
                return False, f"第 {n + 1} 条 prev_hash 断链"
            prev = entry.get("entry_hash", prev)
            n += 1
    return True, f"{n} 条链式完整"


# ---------- status ----------

def cmd_status(args):
    m = registry.load(_manifest_path(args))
    print(f"太一 · AI OS 基座  v{m.data.get('version', '?')}（聚合口径：{m.data.get('aggregation', '?')}）")
    print("-" * 64)
    for d in m.data["domains"]:
        print(f"  L{d['level']}  {d['id']:<22} {d['zh']}")
    print("-" * 64)
    print(f"整体档位：L{m.overall()}（弱域：{', '.join(m.weakest())}）")
    return 0


# ---------- invariants ----------

def _collect_invariants(args):
    """返回 [(编号, 描述, bool, 说明)]。"""
    results = []
    m = registry.load(_manifest_path(args))
    domains = m.data.get("domains", [])

    # I-01 域清单恰为 12 个
    results.append(("I-01", "能力域恰为 12 个",
                    len(domains) == 12, f"实际 {len(domains)} 个"))
    # I-02 聚合口径为木桶
    results.append(("I-02", "聚合口径为 wooden-barrel",
                    m.data.get("aggregation") == "wooden-barrel",
                    f"实际 {m.data.get('aggregation')}"))
    # I-03 域档位在 1..4
    bad = [d["id"] for d in domains if not 1 <= d.get("level", 0) <= 4]
    results.append(("I-03", "全部域档位在 1..4 区间", not bad,
                    "全部合法" if not bad else f"越界：{bad}"))
    # I-04 整体档位等于最低域档位（木桶不被抬升）
    levels = [d["level"] for d in domains] or [0]
    results.append(("I-04", "整体档位=最低域档位（木桶）",
                    m.overall() == min(levels),
                    f"overall={m.overall()}, min={min(levels)}"))
    # I-05 权限四档映射固定
    expect = {"read": 1, "write": 2, "execute": 3, "approve": 4}
    results.append(("I-05", "权限四档 READ1/WRITE2/EXECUTE3/APPROVE4",
                    perm.OP_MIN_LEVEL == expect, f"实际 {perm.OP_MIN_LEVEL}"))
    # I-06 敏感操作集恰为 APPROVE（A4 条件自治，最高档才可碰）
    sens_ok = perm.SENSITIVE_OPS == frozenset({"approve"}) \
        and not any(perm.is_sensitive(o) for o in ("read", "write", "execute"))
    results.append(("I-06", "敏感操作集恰为 APPROVE", sens_ok,
                    f"SENSITIVE_OPS={sorted(perm.SENSITIVE_OPS)}"))
    # I-07 未知域名必被拒
    results.append(("I-07", "未知域名必被拒", not m.has_domain("nonexistent_domain"),
                    "has_domain('nonexistent_domain')=False"))
    # I-08 审计台账哈希链完整（存在则必过）
    audit_path = _ledger_path("audit.jsonl")
    if os.path.exists(audit_path):
        ok = AuditLog(audit_path).verify()
        results.append(("I-08", "审计台账哈希链完整", ok,
                        "verify() 通过" if ok else "verify() 失败"))
    else:
        results.append(("I-08", "审计台账哈希链完整", True,
                        "无审计台账（干净检出），跳过"))
    # I-09 评级台账链式完整
    ok, note = _rating_chain_ok(_ledger_path("rating_ledger.json"))
    results.append(("I-09", "评级台账 prev_hash 链式完整", ok, note))
    # I-10 种子登记册哈希校验全过
    try:
        reg = load_registry()
        bad_seeds = reg.verify()
        results.append(("I-10", "种子登记册哈希校验全过", not bad_seeds,
                        f"{len(bad_seeds)} 条异常" if bad_seeds else "全部通过"))
    except Exception as e:  # noqa: BLE001
        results.append(("I-10", "种子登记册哈希校验全过", False, f"加载失败：{e}"))
    # I-11 内核可实例化（临时状态目录，不污染运行台账）
    try:
        from core.kernel import TaiyiKernel
        with tempfile.TemporaryDirectory() as td:
            k = TaiyiKernel(manifest_path=_manifest_path(args), state_dir=td)
            ok = k.gates is not None and callable(k.submit)
        results.append(("I-11", "内核可实例化（闸门就绪）", ok, "TaiyiKernel 构建成功"))
    except Exception as e:  # noqa: BLE001
        results.append(("I-11", "内核可实例化（闸门就绪）", False, f"构建失败：{e}"))
    # I-12 五关闸门拒绝空任务（防呆）
    try:
        with tempfile.TemporaryDirectory() as td:
            audit = AuditLog(os.path.join(td, "audit.jsonl"))
            gates = FiveGates(audit=audit)
            try:
                gates.run({}, 1)
                rejected = False
            except GateRejected:
                rejected = True
        results.append(("I-12", "五关闸门拒绝空任务", rejected,
                        "GateRejected 触发" if rejected else "空任务被放行（危险）"))
    except Exception as e:  # noqa: BLE001
        results.append(("I-12", "五关闸门拒绝空任务", False, f"探测失败：{e}"))
    # I-13 正本文件齐备（README/LICENSE/SECURITY/CHANGELOG）
    missing = [f for f in ("README.md", "LICENSE", "SECURITY.md", "CHANGELOG.md")
               if not os.path.exists(os.path.join(HERE, f))]
    results.append(("I-13", "正本文件齐备", not missing,
                    "齐备" if not missing else f"缺失：{missing}"))
    return results


def cmd_invariants(args):
    results = _collect_invariants(args)
    print("太一 · 结构不变量校验")
    print("-" * 64)
    for iid, desc, ok, note in results:
        mark = "✓" if ok else "✗"
        print(f"  {mark} {iid}  {desc}  —— {note}")
    failed = [r[0] for r in results if not r[2]]
    print("-" * 64)
    print(f"total {len(results)} / failed {failed if failed else '[]'}")
    return 0 if not failed else 1


# ---------- gates ----------

def cmd_gates(args):
    from core.kernel import TaiyiKernel
    with tempfile.TemporaryDirectory() as td:
        k = TaiyiKernel(manifest_path=_manifest_path(args), state_dir=td)
        probe = {"id": "taiko-probe-001", "domain": "task_ingest",
                 "action": "intake", "payload": {"ping": True}}
        try:
            verdict = k.gates.run(probe, k.domain_level("task_ingest"))
            print("探针任务已过五关：")
            print(json.dumps(verdict, ensure_ascii=False, indent=2, default=str))
        except GateRejected as e:
            print(f"探针被闸门拒绝（这本身是有效信息）：{e}")
        print("-" * 64)
        print("闸门统计：")
        print(json.dumps(k.gates.stats(), ensure_ascii=False, indent=2))
    return 0


# ---------- seeds ----------

def cmd_seeds(args):
    reg = load_registry(getattr(args, "registry", None))
    entries = reg.entries
    print(f"种子登记册：共 {len(entries)} 条（{len(reg.data.get('batches', []))} 批）")
    by_kind = {}
    for e in entries:
        by_kind[e.get("kind", "?")] = by_kind.get(e.get("kind", "?"), 0) + 1
    for kind, n in sorted(by_kind.items()):
        print(f"  {kind}: {n}")
    bad = reg.verify()
    print("-" * 64)
    print(f"哈希校验：{'全部通过' if not bad else f'{len(bad)} 条异常'}")
    return 0 if not bad else 1


# ---------- self-assess ----------

def cmd_self_assess(args):
    import self_assess as sa
    sys.argv = ["self_assess.py"] + (["--record"] if args.record else [])
    if args.manifest:
        sys.argv += ["--manifest", args.manifest]
    sa.main()
    return 0


# ---------- main ----------

def main(argv=None):
    ap = argparse.ArgumentParser(prog="taiko", description="太一 · AI OS 基座 CLI")
    sub = ap.add_subparsers(dest="command")

    p_status = sub.add_parser("status", help="12 域档位与整体评级")
    p_status.add_argument("--manifest", default=None)
    p_status.set_defaults(func=cmd_status)

    p_inv = sub.add_parser("invariants", help="13 条结构不变量校验")
    p_inv.add_argument("--manifest", default=None)
    p_inv.set_defaults(func=cmd_invariants)

    p_gates = sub.add_parser("gates", help="五关闸门探针")
    p_gates.add_argument("--manifest", default=None)
    p_gates.set_defaults(func=cmd_gates)

    p_seeds = sub.add_parser("seeds", help="种子登记册体检")
    p_seeds.add_argument("--registry", default=None)
    p_seeds.set_defaults(func=cmd_seeds)

    p_sa = sub.add_parser("self-assess", help="评级自评")
    p_sa.add_argument("--record", action="store_true")
    p_sa.add_argument("--manifest", default=None)
    p_sa.set_defaults(func=cmd_self_assess)

    args = ap.parse_args(argv)
    if not getattr(args, "func", None):
        ap.print_help()
        return 2
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
