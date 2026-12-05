"""外部锚定：把三本账的 Merkle 根逐次钉到账外，堵死“整账重写再重算链”的洗白路径。

- roots(state_dir)：按每行一个叶子算三本账的 Merkle 根，再合成总根；
- anchor_roots(state_dir)：把总根追加进 anchor_roots.jsonl（自身也是链式哈希）；
- verify_anchors(state_dir)：重算当前根，与最后一次锚定的根比对，不一致即报。

远端上报：设置 TAIYI_ANCHOR_ENDPOINT / TAIYI_ANCHOR_TOKEN 时 POST {key,value}；
未设置则仅本地留痕并标注 local-only —— 不假装已经上链。
"""
import hashlib
import json
import os
import time
import urllib.request

LEDGER_FILES = ("audit.jsonl", "rating_ledger.json", "ratings.jsonl", "evolution.jsonl")
GENESIS = "0" * 64
ANCHOR_FILE = "anchor_roots.jsonl"


def _leaf(line: str) -> str:
    return hashlib.sha256(line.strip().encode("utf-8")).hexdigest()


def _merkle(leaves) -> str:
    if not leaves:
        return GENESIS
    level = list(leaves)
    while len(level) > 1:
        if len(level) % 2:
            level.append(level[-1])
        level = [hashlib.sha256((level[i] + level[i + 1]).encode("utf-8")).hexdigest()
                 for i in range(0, len(level), 2)]
    return level[0]


def roots(state_dir: str) -> dict:
    out = {}
    for name in LEDGER_FILES:
        path = os.path.join(state_dir, name)
        lines = []
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                lines = [ln for ln in f if ln.strip()]
        out[name] = _merkle([_leaf(ln) for ln in lines])
        out[name + "#n"] = len(lines)
    out["root"] = hashlib.sha256(json.dumps(
        {k: out[k] for k in LEDGER_FILES}, sort_keys=True).encode("utf-8")).hexdigest()
    return out


def _post(entry: dict) -> str:
    endpoint = os.environ.get("TAIYI_ANCHOR_ENDPOINT")
    token = os.environ.get("TAIYI_ANCHOR_TOKEN")
    if not (endpoint and token):
        return "local-only"
    body = json.dumps({"key": "TAIYI.ANCHOR.MERKLE", "value": entry["root"]}).encode("utf-8")
    req = urllib.request.Request(endpoint, data=body, method="POST",
                                 headers={"Content-Type": "application/json",
                                          "X-Capture-Token": token})
    try:
        with urllib.request.urlopen(req, timeout=8) as resp:
            return f"remote:{resp.status}"
    except Exception as exc:  # 通道故障不伪装成功
        return f"remote-failed:{type(exc).__name__}"


def anchor_roots(state_dir: str, post: bool = True) -> dict:
    path = os.path.join(state_dir, ANCHOR_FILE)
    entries = []
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            entries = [json.loads(ln) for ln in f if ln.strip()]
    r = roots(state_dir)
    entry = {
        "seq": len(entries) + 1,
        "ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "root": r["root"],
        "roots": {k: r[k] for k in LEDGER_FILES},
        "prev": entries[-1]["root"] if entries else GENESIS,
    }
    entry["remote"] = _post(entry) if post else "local-only"
    raw = json.dumps({k: entry[k] for k in ("seq", "ts", "root", "roots", "prev")},
                     ensure_ascii=False, sort_keys=True).encode("utf-8")
    entry["entry_hash"] = hashlib.sha256(raw).hexdigest()
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    return entry


def verify_anchors(state_dir: str) -> dict:
    path = os.path.join(state_dir, ANCHOR_FILE)
    reasons = []
    if not os.path.exists(path):
        return {"ok": False, "reasons": ["未做过外部锚定（先跑 anchor_roots）"]}
    with open(path, "r", encoding="utf-8") as f:
        entries = [json.loads(ln) for ln in f if ln.strip()]
    prev = GENESIS
    for e in entries:
        if e["prev"] != prev:
            reasons.append(f"锚定链断裂：seq={e['seq']}")
        raw = json.dumps({k: e[k] for k in ("seq", "ts", "root", "roots", "prev")},
                         ensure_ascii=False, sort_keys=True).encode("utf-8")
        if hashlib.sha256(raw).hexdigest() != e.get("entry_hash"):
            reasons.append(f"锚定条目被改：seq={e['seq']}")
        prev = e["root"]
    cur = roots(state_dir)
    last = entries[-1]
    for name in LEDGER_FILES:
        if cur[name] != last["roots"][name]:
            reasons.append(f"{name} 与锚定根不符（账本被改写）")
    return {"ok": not reasons, "reasons": reasons, "anchored_at": last["ts"],
            "seq": last["seq"], "current_root": cur["root"]}


if __name__ == "__main__":
    import sys
    sd = sys.argv[1] if len(sys.argv) > 1 else "./ledger"
    print(json.dumps(anchor_roots(sd), ensure_ascii=False, indent=1))
