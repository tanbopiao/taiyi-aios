#!/usr/bin/env python3
"""太一基座唯一命令行入口。

    python3 taiko.py boot        # 签发会话锚定凭证（不锚定什么都干不了）
    python3 taiko.py run ...     # boot + 过一次五关 + 执行 + 审计
    python3 taiko.py invariants  # 跑全部红线断言（CI 也跑这个）
    python3 taiko.py anchor      # 三本账 Merkle 根写入外部锚定台账
    python3 taiko.py verify      # 评级链 + 外部锚定一致性校验
    python3 taiko.py hub check   # 中枢三灯：同指纹 / 同根连续 / 同档位

约定：任何 AI / 脚本 / 子进程要动这套基座，第一步都是 boot。
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="taiko")
    ap.add_argument("--state", default=os.path.join(HERE, "ledger"), help="状态目录")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_boot = sub.add_parser("boot", help="签发会话锚定凭证")
    p_boot.add_argument("--actor", default="cli")

    p_run = sub.add_parser("run", help="锚定后提交任务")
    p_run.add_argument("--domain", default="execution_control")
    p_run.add_argument("--action", required=True)
    p_run.add_argument("--op", default="read", choices=["read", "write", "execute", "approve"])
    p_run.add_argument("--actor", default="cli")
    p_run.add_argument("--id", default="cli-task")

    sub.add_parser("invariants", help="跑红线断言")
    sub.add_parser("anchor", help="写外部锚定")
    sub.add_parser("verify", help="校验账本与锚定")

    p_hub = sub.add_parser("hub", help="联邦中枢：发版 / 收报 / 裁三灯")
    p_hub.add_argument("--db", default=os.path.join(HERE, "hub", "hub.db"))
    hub_sub = p_hub.add_subparsers(dest="hub_cmd", required=True)

    h_pub = hub_sub.add_parser("publish", help="发布规则版本（只有一个发版人）")
    h_pub.add_argument("--version", required=True)
    h_pub.add_argument("--publisher", default="hub-central")
    h_pub.add_argument("--baseline", default=None, help='JSON，如 {"execution_control":3}')

    h_rep = hub_sub.add_parser("report", help="节点上报档位与锚定根")
    h_rep.add_argument("--node", required=True)
    h_rep.add_argument("--did", default="")
    h_rep.add_argument("--version", default=None)
    h_rep.add_argument("--fingerprint", default=None)
    h_rep.add_argument("--levels", default=None, help="JSON 档位")
    h_rep.add_argument("--root", required=True)
    h_rep.add_argument("--seq", type=int, required=True)
    h_rep.add_argument("--prev-root", default="")
    h_rep.add_argument("--ext", action="append", default=[])

    h_ext = hub_sub.add_parser("ext-add", help="登记扩展命名空间")
    h_ext.add_argument("--ns", required=True)
    h_ext.add_argument("--node", required=True)
    h_ext.add_argument("--requires", required=True)

    hub_sub.add_parser("check", help="裁三灯")
    hub_sub.add_parser("policies", help="列出已发布规则版本")

    args = ap.parse_args(argv)

    if args.cmd == "invariants":
        from governance.invariants import run_all
        results = run_all()
        bad = [r for r in results if not r["ok"]]
        print(json.dumps({"total": len(results), "failed": bad}, ensure_ascii=False, indent=1))
        return 1 if bad else 0

    if args.cmd == "boot":
        from core.anchor import boot
        print(json.dumps(boot(args.state, actor=args.actor), ensure_ascii=False, indent=1))
        return 0

    if args.cmd == "run":
        from core.runtime import Runtime
        rt = Runtime(state_dir=args.state, actor=args.actor)
        receipt = rt.boot()
        out = rt.submit({"id": args.id, "action": args.action, "domain": args.domain}, op=args.op)
        print(json.dumps({"receipt_nonce": receipt["nonce"], "result": out},
                         ensure_ascii=False, indent=1))
        return 0

    if args.cmd == "anchor":
        from ledger.anchor import anchor_roots
        print(json.dumps(anchor_roots(args.state), ensure_ascii=False, indent=1))
        return 0

    if args.cmd == "verify":
        from ledger.anchor import verify_anchors
        from rating.ledger import RatingLedger
        res = verify_anchors(args.state)
        rating_path = os.path.join(args.state, "rating_ledger.json")
        chain_ok = RatingLedger(rating_path).verify() if os.path.exists(rating_path) else True
        print(json.dumps({"anchor": res, "rating_chain": chain_ok}, ensure_ascii=False, indent=1))
        return 0 if (res["ok"] and chain_ok) else 1

    if args.cmd == "hub":
        from hub.store import Hub, HubError
        h = Hub(args.db)
        try:
            if args.hub_cmd == "publish":
                base = json.loads(args.baseline) if args.baseline else None
                print(json.dumps(h.publish(args.version, baseline_levels=base,
                                           publisher=args.publisher),
                                 ensure_ascii=False, indent=1))
                return 0
            if args.hub_cmd == "report":
                out = h.report(args.node, did=args.did, policy_version=args.version,
                               fingerprint=args.fingerprint,
                               levels=json.loads(args.levels) if args.levels else {},
                               root=args.root, node_seq=args.seq,
                               prev_root=args.prev_root, extensions=args.ext)
                print(json.dumps(out, ensure_ascii=False, indent=1))
                return 0 if not out["immediate_problems"] else 1
            if args.hub_cmd == "ext-add":
                print(json.dumps(h.register_extension(args.ns, args.node, args.requires),
                                 ensure_ascii=False, indent=1))
                return 0
            if args.hub_cmd == "policies":
                print(json.dumps(h.policies(), ensure_ascii=False, indent=1))
                return 0
            out = h.check()
            print(json.dumps(out, ensure_ascii=False, indent=1))
            # 退出码分流：0 绿 / 1 黄（只许影子跑）/ 2 红（熔断只读）
            return {"green": 0, "yellow": 1, "red": 2}[out["overall"]]
        except HubError as e:
            print(json.dumps({"error": str(e)}, ensure_ascii=False))
            return 2

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
