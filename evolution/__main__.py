"""进化内核分身命令行：跑一个元进化班次。
用法：python -m evolution seeds.jsonl
seeds.jsonl 每行一个种子：{"seed_id","source","truth","review":{五项评审门布尔}}"""
import json
import sys

from evolution.kernel import EvolutionKernel


def main(argv):
    if len(argv) != 1:
        print(__doc__)
        return 2
    seeds = []
    with open(argv[0], "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                seeds.append(json.loads(line))
    kernel = EvolutionKernel()
    report = kernel.cycle(seeds)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["ledger_ok"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
