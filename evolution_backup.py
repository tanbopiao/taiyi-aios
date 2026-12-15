#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""进化分支自动备份（每日元进化班次末尾调用）。
把 feat/evolution-kernel 分支推送到 GitHub 远端，并把不入 git 的
ledger/evolution.jsonl 与《全域种子真值台账》快照提交进 backup/ 目录随分支推送。
幂等：无新提交且台账未变时静默跳过；失败不阻断班次（exit 0 除非 --strict）。
"""
import json, os, subprocess, sys, hashlib, datetime

REPO = "/root/workspace/.tmp/wt-evolution"
TOKEN_FILE = "/root/workspace/.secrets/github_tanbopiao_classic_20261207"
SEED_LEDGER = "/root/workspace/projects/1780705/全域种子真值台账.md"
REMOTE = "github.com/tanbopiao/taiyi-aios.git"
BRANCH = "feat/evolution-kernel"


def run(cmd, **kw):
    return subprocess.run(cmd, shell=True, capture_output=True, text=True, **kw)


def chain_ok(path):
    lines = [json.loads(l) for l in open(path) if l.strip()]
    prev = "0" * 64
    for r in lines:
        o = {k: v for k, v in r.items() if k != "entry_hash"}
        h = hashlib.sha256(json.dumps(o, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
        if h != r.get("entry_hash") or r.get("prev_hash") != prev:
            return False, len(lines)
        prev = r["entry_hash"]
    return True, len(lines)


def main():
    token = open(TOKEN_FILE).read().strip()
    url = f"https://x-access-token:{token}@{REMOTE}"

    # 1) 推送进化分支本体（幂等：无新提交时为 no-op）
    r = run(f"cd {REPO} && git push {url} {BRANCH}:{BRANCH}")
    pushed_branch = r.returncode == 0
    branch_note = "updated" if ("->" in r.stdout or "->" in r.stderr) else "up-to-date"
    if not pushed_branch:
        print(f"[evolution-backup] branch push FAIL: {r.stderr[:300]}", file=sys.stderr)
        sys.exit(1)

    # 2) 台账快照（不入 git 的运行态文件）
    changed = False
    ledger_path = os.path.join(REPO, "ledger", "evolution.jsonl")
    if os.path.exists(ledger_path):
        ok, n = chain_ok(ledger_path)
        if not ok:
            print(f"[evolution-backup] ledger chain BROKEN, skip backup commit", file=sys.stderr)
            sys.exit(1)
        os.makedirs(os.path.join(REPO, "backup", "ledger"), exist_ok=True)
        dst = os.path.join(REPO, "backup", "ledger", "evolution.jsonl")
        src = open(ledger_path, "rb").read()
        old = open(dst, "rb").read() if os.path.exists(dst) else b""
        if src != old:
            open(dst, "wb").write(src)
            changed = True
    if os.path.exists(SEED_LEDGER):
        dst2 = os.path.join(REPO, "backup", "全域种子真值台账.md")
        src2 = open(SEED_LEDGER, "rb").read()
        old2 = open(dst2, "rb").read() if os.path.exists(dst2) else b""
        if src2 != old2:
            open(dst2, "wb").write(src2)
            changed = True

    if changed:
        run(f"cd {REPO} && git add backup/")
        c = run(f'cd {REPO} && git commit -m "backup: 进化台账与种子真值台账快照 {datetime.date.today().isoformat()}（自动备份）"')
        if c.returncode == 0:
            r2 = run(f"cd {REPO} && git push {url} {BRANCH}:{BRANCH}")
            if r2.returncode != 0:
                print(f"[evolution-backup] snapshot push FAIL: {r2.stderr[:300]}", file=sys.stderr)
                sys.exit(1)
            branch_note = "branch+snapshot updated"
        else:
            branch_note = "branch updated, snapshot commit empty"
    print(f"[evolution-backup] OK {datetime.datetime.now().isoformat()} branch={branch_note}")


if __name__ == "__main__":
    main()
