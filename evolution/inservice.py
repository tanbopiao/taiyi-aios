"""在役计数器接线：把每日心跳接入在役计数器，达阈值自动结算入评级台账。
用法: python -m evolution.inservice [--state PATH] [--ledger PATH]
在役/未在役判定由本命令自动给出并留痕，不再依赖人工口径（评审门清单 R4 整改）。"""
import argparse
import json
import os
import sys

from rating.ledger import RatingLedger
from rating.uptime import InServiceCounter, THRESHOLD_DAYS

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main(argv=None):
    ap = argparse.ArgumentParser(description="在役计数器接线：录当天心跳并结算")
    ap.add_argument("--state", default=os.path.join(HERE, "ledger", "in_service.json"))
    ap.add_argument("--ledger", default=os.path.join(HERE, "ledger", "rating_ledger.json"))
    args = ap.parse_args(argv)

    counter = InServiceCounter(args.state)
    beat = counter.heartbeat()
    settled = counter.settle(RatingLedger(args.ledger))
    status = {
        "day": beat["day"],
        "consecutive_days": beat["consecutive_days"],
        "threshold_days": THRESHOLD_DAYS,
        "in_service": beat["consecutive_days"] > 0,
        "threshold_met": beat["consecutive_days"] >= THRESHOLD_DAYS,
        "settled": settled["settled"],
    }
    print(json.dumps(status, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
