"""联邦中枢最小实现：一张库、四张表、三个动作。

职责边界（有意做窄）：
- 管：发规则版本、收锚定根、裁三灯、登记扩展命名空间
- 不管：节点本地业务、节点证据内容、账本自动合并

四张表：
- policy_versions  规则版本（一个发版人，其余跟随）
- nodes            节点登记（档位、作用范围、最后心跳）
- anchor_log       锚定根（只追加，不覆盖）
- extensions       扩展命名空间（个性只能加，不能改共性）

三灯：
- 绿：指纹相同 + 根连续 + 档位一致
- 黄：档位不一致 / 扩展未登记 → 只许影子跑，对外按最低档
- 红：指纹不符 / 根断裂 → 熔断只读

用法：
    hub = Hub("hub/hub.db")
    hub.publish("0.3.3", publisher="hub-central")
    hub.report(node_id="ZR-A", did="DID-A", levels={...}, root="...", node_seq=1)
    hub.check()
"""
import hashlib
import hmac
import json
import os
import sqlite3
import time

HUB_KEY_ENV = "TAIYI_HUB_KEY"
KEY_FILE = "hub.key"
SCHEMA_VERSION = 1

DDL = """
CREATE TABLE IF NOT EXISTS policy_versions (
  version       TEXT PRIMARY KEY,
  fingerprint   TEXT NOT NULL,
  manifest_sha  TEXT NOT NULL,
  invariants_sha TEXT NOT NULL,
  baseline_levels TEXT NOT NULL DEFAULT '{}',
  sig           TEXT NOT NULL,
  publisher     TEXT NOT NULL,
  published_at  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS nodes (
  node_id       TEXT PRIMARY KEY,
  did           TEXT NOT NULL DEFAULT '',
  policy_version TEXT NOT NULL DEFAULT '',
  fingerprint   TEXT NOT NULL DEFAULT '',
  levels        TEXT NOT NULL DEFAULT '{}',
  scope         TEXT NOT NULL DEFAULT 'local-node',
  last_seen     TEXT NOT NULL DEFAULT '',
  last_seq      INTEGER NOT NULL DEFAULT 0,
  last_root     TEXT NOT NULL DEFAULT '',
  extensions    TEXT NOT NULL DEFAULT '[]'
);
CREATE TABLE IF NOT EXISTS anchor_log (
  id            INTEGER PRIMARY KEY AUTOINCREMENT,
  node_id       TEXT NOT NULL,
  node_seq      INTEGER NOT NULL,
  root          TEXT NOT NULL,
  prev_root     TEXT NOT NULL DEFAULT '',
  ts            TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS extensions (
  ns            TEXT PRIMARY KEY,
  node_id       TEXT NOT NULL,
  requires_policy TEXT NOT NULL,
  registered_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_anchor_node ON anchor_log(node_id, node_seq);
"""


def _now():
    return time.strftime("%Y-%m-%dT%H:%M:%S%z")


def _sha_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


class HubError(Exception):
    pass


class Hub:
    def __init__(self, db_path):
        self.path = db_path
        parent = os.path.dirname(os.path.abspath(db_path))
        os.makedirs(parent, exist_ok=True)
        self.conn = sqlite3.connect(db_path)
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(DDL)
        self.conn.execute(
            "CREATE TABLE IF NOT EXISTS meta (k TEXT PRIMARY KEY, v TEXT NOT NULL)")
        self.conn.execute(
            "INSERT OR IGNORE INTO meta(k, v) VALUES ('schema', ?)", (str(SCHEMA_VERSION),))
        self.conn.commit()

    # ---------- 密钥与签名 ----------
    def _key(self):
        env = os.environ.get(HUB_KEY_ENV)
        if env:
            return env.encode("utf-8")
        path = os.path.join(os.path.dirname(os.path.abspath(self.path)), KEY_FILE)
        if os.path.exists(path):
            with open(path, "rb") as f:
                return f.read()
        key = os.urandom(32)
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as f:
            f.write(key)
        return key

    def _sign(self, payload: str) -> str:
        return hmac.new(self._key(), payload.encode("utf-8"), hashlib.sha256).hexdigest()

    def _verify_sig(self, payload: str, sig: str) -> bool:
        return hmac.compare_digest(self._sign(payload), sig or "")

    # ---------- 动作一：发版 ----------
    def publish(self, version, manifest_path=None, invariants_sha=None,
                baseline_levels=None, publisher="hub-central"):
        """发布一个规则版本。指纹与节点 boot 用的 policy_digest 同源。"""
        from core import anchor as anchor_mod
        mpath = manifest_path or os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "domains", "manifest.json")
        fingerprint = anchor_mod.policy_digest(mpath)
        manifest_sha = _sha_file(mpath)
        inv_sha = invariants_sha or anchor_mod._invariants_digest()
        baseline = json.dumps(baseline_levels or {}, ensure_ascii=False, sort_keys=True)
        sig = self._sign(fingerprint)
        self.conn.execute(
            "INSERT OR REPLACE INTO policy_versions"
            "(version, fingerprint, manifest_sha, invariants_sha, baseline_levels, sig, publisher, published_at)"
            " VALUES (?,?,?,?,?,?,?,?)",
            (version, fingerprint, manifest_sha, inv_sha, baseline, sig, publisher, _now()))
        self.conn.commit()
        return {"version": version, "fingerprint": fingerprint, "sig": sig,
                "publisher": publisher, "manifest_sha": manifest_sha}

    def policies(self):
        rows = self.conn.execute("SELECT * FROM policy_versions ORDER BY rowid").fetchall()
        return [dict(r) for r in rows]

    def latest_policy(self):
        row = self.conn.execute(
            "SELECT * FROM policy_versions ORDER BY rowid DESC LIMIT 1").fetchone()
        return dict(row) if row else None

    # ---------- 动作二：收报 ----------
    def report(self, node_id, did="", policy_version=None, fingerprint=None,
               levels=None, root=None, node_seq=None, prev_root="",
               extensions=None, scope="local-node"):
        """节点上报：档位 + 锚定根 + 扩展。只记录，不改写节点证据。"""
        if root is None or node_seq is None:
            raise HubError("report 必须带 root 与 node_seq（没有根的报数不算数）")
        pol = self.latest_policy()
        version = policy_version or (pol["version"] if pol else "")
        fp = fingerprint or (pol["fingerprint"] if pol else "")
        problems = []

        # 根必须能接上（gap 或倒退还都是断链）
        row = self.conn.execute("SELECT * FROM nodes WHERE node_id=?", (node_id,)).fetchone()
        last_seq = row["last_seq"] if row else 0
        last_root = row["last_root"] if row else ""
        if last_seq and int(node_seq) != int(last_seq) + 1:
            problems.append(f"锚定根断链：上次数 {last_seq}，本次 {node_seq}")
        if prev_root and last_root and prev_root != last_root:
            problems.append("prev_root 与中枢记录的上一根不一致")
        if int(node_seq) < 1:
            problems.append("node_seq 必须 >= 1")

        lv = json.dumps(levels or {}, ensure_ascii=False, sort_keys=True)
        ex = json.dumps(sorted(extensions or []), ensure_ascii=False)
        self.conn.execute(
            "INSERT INTO nodes(node_id, did, policy_version, fingerprint, levels, scope,"
            " last_seen, last_seq, last_root, extensions) VALUES (?,?,?,?,?,?,?,?,?,?)"
            " ON CONFLICT(node_id) DO UPDATE SET did=excluded.did,"
            " policy_version=excluded.policy_version, fingerprint=excluded.fingerprint,"
            " levels=excluded.levels, scope=excluded.scope, last_seen=excluded.last_seen,"
            " last_seq=excluded.last_seq, last_root=excluded.last_root,"
            " extensions=excluded.extensions",
            (node_id, did, version, fp, lv, scope, _now(), int(node_seq), root, ex))
        self.conn.execute(
            "INSERT INTO anchor_log(node_id, node_seq, root, prev_root, ts) VALUES (?,?,?,?,?)",
            (node_id, int(node_seq), root, prev_root or last_root, _now()))
        self.conn.commit()
        return {"node_id": node_id, "seq": int(node_seq), "root": root,
                "recorded": True, "immediate_problems": problems}

    def register_extension(self, ns, node_id, requires_policy):
        """扩展命名空间登记。个性只能加，不能改共性。"""
        if not ns.startswith("ext:") or "/" not in ns:
            raise HubError("扩展命名空间必须形如 ext:<节点>/<名称>")
        self.conn.execute(
            "INSERT OR REPLACE INTO extensions(ns, node_id, requires_policy, registered_at)"
            " VALUES (?,?,?,?)", (ns, node_id, requires_policy, _now()))
        self.conn.commit()
        return {"ns": ns, "node_id": node_id, "requires_policy": requires_policy}

    # ---------- 动作三：裁三灯 ----------
    def check(self):
        pols = {p["version"]: p for p in self.policies()}
        latest = self.latest_policy()
        nodes = [dict(r) for r in self.conn.execute("SELECT * FROM nodes ORDER BY node_id")]
        ext_rows = [dict(r) for r in self.conn.execute("SELECT * FROM extensions")]
        known_ext = {e["ns"] for e in ext_rows}

        results = []
        for n in nodes:
            reasons = []
            level = "green"

            def worse(to):
                nonlocal level
                order = {"green": 0, "yellow": 1, "red": 2}
                if order[to] > order[level]:
                    level = to

            pol = pols.get(n["policy_version"])
            if not pol:
                worse("red"); reasons.append(f"规则版本 {n['policy_version']!r} 中枢从未发布")
            else:
                if not self._verify_sig(pol["fingerprint"], pol["sig"]):
                    worse("red"); reasons.append("中枢规则版本签名校验失败")
                if n["fingerprint"] != pol["fingerprint"]:
                    worse("red"); reasons.append("节点指纹与中枢发布的不一致（本地私法）")
                elif latest and n["policy_version"] != latest["version"]:
                    worse("yellow"); reasons.append(
                        f"规则版本落后：{n['policy_version']}，中枢最新 {latest['version']}（需跟随发版）")

            rows = self.conn.execute(
                "SELECT node_seq, root FROM anchor_log WHERE node_id=? ORDER BY node_seq",
                (n["node_id"],)).fetchall()
            seqs = [r["node_seq"] for r in rows]
            if not seqs:
                worse("red"); reasons.append("没有任何锚定根")
            else:
                expect = list(range(seqs[0], seqs[0] + len(seqs)))
                if seqs != expect:
                    worse("red"); reasons.append(f"锚定根不连续：{seqs}")

            try:
                lv = json.loads(n["levels"] or "{}")
            except Exception:
                lv = {}
            if pol and pol["baseline_levels"] not in ("", "{}"):
                base = json.loads(pol["baseline_levels"])
                if lv and base and lv != base:
                    worse("yellow"); reasons.append("档位与中枢基线不一致（对外按低档）")

            for ns in json.loads(n["extensions"] or "[]"):
                if ns not in known_ext:
                    worse("yellow"); reasons.append(f"扩展未登记：{ns}")

            results.append({"node_id": n["node_id"], "did": n["did"],
                            "policy_version": n["policy_version"], "scope": n["scope"],
                            "levels": lv, "last_seq": n["last_seq"],
                            "light": level, "reasons": reasons})

        # 跨节点档位不一致 → 涉及节点一律黄灯（联邦木桶）
        groups = {}
        for r in results:
            if r["light"] == "green" and r["levels"]:
                groups.setdefault(json.dumps(r["levels"], sort_keys=True), []).append(r["node_id"])
        if len(groups) > 1:
            for r in results:
                if r["light"] == "green" and r["levels"]:
                    r["light"] = "yellow"
                    r["reasons"].append("与其它节点档位不一致（联邦木桶，对外取最低）")

        summary = {"green": 0, "yellow": 0, "red": 0}
        for r in results:
            summary[r["light"]] += 1
        overall = "red" if summary["red"] else ("yellow" if summary["yellow"] else "green")
        return {"overall": overall, "summary": summary, "nodes": results,
                "policies": [p["version"] for p in self.policies()]}
