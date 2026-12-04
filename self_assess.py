#!/usr/bin/env python3
"""评级自评 CLI：打印 12 域网格与整体档位；--record 写入评级台账。
用法: python3 self_assess.py [--record]"""
import argparse
import os

from domains import registry
from rating.levels import level_info
from rating.ledger import RatingLedger

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--record", action="store_true", help="把当前档位快照写入评级台账")
    ap.add_argument("--manifest", default=None)
    args = ap.parse_args()

    m = registry.load(args.manifest)
    print(f"太一 · AI操作系统基座  评级网格（聚合口径：木桶）")
    print("-" * 64)
    for d in m.data["domains"]:
        info = level_info(d["level"])
        print(f"{d['zh']:<6} {info['code']} {info['name']:<4} | {d['evidence']}")
    print("-" * 64)
    overall = m.overall()
    info = level_info(overall)
    print(f"整体档位：{info['code']} {info['name']}（弱域：{', '.join(m.weakest())}）")

    if args.record:
        path = os.path.join(HERE, "ledger", "ratings.jsonl")
        ledger = RatingLedger(path)
        for d in m.data["domains"]:
            ledger.append(domain=d["id"], old_level=d["level"], new_level=d["level"],
                          evidence=f"snapshot: {d['evidence']}")
        print(f"台账已记录 {len(m.data['domains'])} 条 → {path}（链式校验：{'通过' if ledger.verify() else '失败'}）")


if __name__ == "__main__":
    main()
