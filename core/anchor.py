"""会话锚定：让「忘记读文档」表现为「提交不了任务」，而不是「悄悄跑偏」。

boot() 生成 anchor receipt（内核哈希 + 不变量集哈希 + 策略版本 + 一次性 nonce + 签名）。
之后每一次任务提交都必须携带该 receipt；没有 receipt 一律拒绝。

密钥来源：环境变量 TAIYI_ANCHOR_KEY；未设置时自动生成 <state>/anchor.key（权限 0600）。
签名只防「忘记」与「跨会话冒充」，不防能读本机密钥的有心人——那是外部锚定与复核的事。
"""
import hashlib
import hmac
import json
import os
import secrets
import time

ENV_KEY = "TAIYI_ANCHOR_KEY"
POLICY_VERSION = "1.0.0"
TTL = 12 * 3600  # 会话 receipt 有效期（秒）


class AnchorError(Exception):
    pass


class AnchorMissing(AnchorError):
    """未锚定：没有 boot receipt 或 receipt 无效。"""


def _sha(path: str) -> str:
    if not os.path.exists(path):
        return "0" * 64
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _invariants_digest() -> str:
    from governance.invariants import ids
    return hashlib.sha256("|".join(sorted(ids())).encode("utf-8")).hexdigest()


def policy_digest(manifest_path: str = None) -> str:
    """策略指纹：manifest + 不变量集。二者任一变动，旧 receipt 立即失效。"""
    from domains import registry
    mpath = manifest_path or os.path.join(os.path.dirname(__file__), "..", "domains", "manifest.json")
    return hashlib.sha256((_sha(mpath) + _invariants_digest() + POLICY_VERSION).encode("utf-8")).hexdigest()


def _key(state_dir: str) -> bytes:
    env = os.environ.get(ENV_KEY)
    if env:
        return env.encode("utf-8")
    path = os.path.join(state_dir, "anchor.key")
    if os.path.exists(path):
        with open(path, "rb") as f:
            return f.read()
    os.makedirs(state_dir, exist_ok=True)
    key = secrets.token_bytes(32)
    with open(path, "wb") as f:
        f.write(key)
    os.chmod(path, 0o600)
    return key


def _sign(key: bytes, payload: dict) -> str:
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")
    return hmac.new(key, raw, hashlib.sha256).hexdigest()


def boot(state_dir: str, manifest_path: str = None, actor: str = "unknown") -> dict:
    """签发会话锚定凭证。任何执行者（含 AI、含子进程）第一步都必须是它。"""
    payload = {
        "p": "anchor-receipt/1",
        "policy": policy_digest(manifest_path),
        "nonce": secrets.token_hex(16),
        "ts": int(time.time()),
        "actor": actor,
    }
    key = _key(state_dir)
    receipt = dict(payload)
    receipt["sig"] = _sign(key, payload)
    # 留痕：boot 本身也是一次可审计事件
    log = os.path.join(state_dir, "boot_log.jsonl")
    with open(log, "a", encoding="utf-8") as f:
        f.write(json.dumps({"ts": payload["ts"], "actor": actor,
                            "policy": payload["policy"], "nonce": payload["nonce"]},
                           ensure_ascii=False) + "\n")
    return receipt


def verify(receipt: dict, state_dir: str, manifest_path: str = None) -> dict:
    """校验 receipt；不通过抛 AnchorMissing。返回值仅用于审计留痕。"""
    if not isinstance(receipt, dict) or receipt.get("p") != "anchor-receipt/1":
        raise AnchorMissing("no boot receipt: run `taiko boot` first")
    payload = {k: receipt.get(k) for k in ("p", "policy", "nonce", "ts", "actor")}
    key = _key(state_dir)
    if not hmac.compare_digest(receipt.get("sig", ""), _sign(key, payload)):
        raise AnchorMissing("anchor receipt signature invalid")
    if int(receipt.get("ts", 0)) + TTL < int(time.time()):
        raise AnchorMissing("anchor receipt expired: re-boot required")
    if receipt.get("policy") != policy_digest(manifest_path):
        raise AnchorMissing("policy changed since boot: re-boot required")
    return {"actor": receipt.get("actor"), "nonce": receipt.get("nonce")}
