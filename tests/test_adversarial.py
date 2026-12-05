"""反向用例套：每个用例复现一次评审里“曾经漏掉”的真实写法。

规则：新发现的绕过手法，必须先在这里加一条用例，再改实现。
这些用例只证明一件事——漏了会红。
"""
import json
import os
import shutil
import sys
import tempfile
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core import anchor
from core.runtime import Runtime
from domains.execution_control import Executor
from domains.multi_agent_comms import Envelope, EnvelopeError
from governance.gates import GATE_ORDER, FiveGates, GateRejected
from rating.ledger import LedgerSchemaError, RatingLedger, _entry_hash
from rating.uptime import InServiceCounter, eligible_level
from seeds.loader import SeedRegistry, entry_hash


class TestAnchor(unittest.TestCase):
    def test_no_boot_no_submit(self):
        rt = Runtime(state_dir=tempfile.mkdtemp())
        with self.assertRaises(anchor.AnchorMissing):
            rt.submit({"id": "t", "action": "echo", "domain": "execution_control"}, op="read")

    def test_boot_then_submit(self):
        sd = tempfile.mkdtemp()
        rt = Runtime(state_dir=sd)
        rt.boot("unit")
        r = rt.submit({"id": "t", "action": "echo", "domain": "execution_control"}, op="read")
        self.assertTrue(r["result"]["ok"])
        self.assertTrue(rt.audit.verify())

    def test_forged_receipt_rejected(self):
        sd = tempfile.mkdtemp()
        rt = Runtime(state_dir=sd)
        rt.boot("unit")
        rt.receipt["nonce"] = "deadbeef"  # 改字段不改签名
        with self.assertRaises(GateRejected):
            rt.submit({"id": "t", "action": "echo", "domain": "execution_control"}, op="read")

    def test_policy_drift_revokes_receipt(self):
        from unittest import mock
        sd = tempfile.mkdtemp()
        rt = Runtime(state_dir=sd)
        rt.boot("unit")
        with mock.patch.object(anchor, "policy_digest", return_value="f" * 64):
            with self.assertRaises(GateRejected):
                rt.submit({"id": "t", "action": "echo", "domain": "execution_control"}, op="read")


class TestGates(unittest.TestCase):
    def test_five_gate_order(self):
        self.assertEqual(GATE_ORDER, ("validate", "sanitize", "authorize", "quota", "audit"))

    def test_standalone_gates_do_not_skip_permission(self):
        """直接 new 一个 FiveGates 也必须过授权关（旧版这里可以绕过权限）。"""
        sd = tempfile.mkdtemp()
        g = FiveGates(state_dir=sd)
        with self.assertRaises((GateRejected, PermissionError)):
            g.run({"id": "t", "action": "echo", "domain": "task_ingest"}, 1, op="execute")

    def test_sanitize_normalization(self):
        variants = ["rm -rf /", "rm  -rf /", "rm\t-rf /", "ｒｍ -rf /", "rm -r -f /",
                    "rm -f -r /", "DROP  TABLE t", "drop\ttable t", "<script>x"]
        for v in variants:
            with self.assertRaises(GateRejected, msg=v):
                FiveGates()._gate_sanitize({"id": "t", "action": v})

    def test_sanitize_keeps_normal_text(self):
        for text in ["今天天气不错", "报告第八节：未开源清单", "请保护表结构，不要删库"]:
            FiveGates()._gate_sanitize({"id": "t", "action": text})

    def test_audit_records_all_five(self):
        sd = tempfile.mkdtemp()
        rt = Runtime(state_dir=sd)
        rt.boot("unit")
        rt.submit({"id": "t", "action": "echo", "domain": "execution_control"}, op="read")
        ev = [e for e in rt.audit.entries if e["event"] == "gates_passed"][-1]
        self.assertEqual(ev["detail"]["gates"], list(GATE_ORDER))


class TestEnvelopeTimeout(unittest.TestCase):
    def test_tampered_envelope_blocks(self):
        env = Envelope.make("a", "b", "DATA", {"k": 1})
        env.msg["payload"] = {"k": 2}
        with self.assertRaises(EnvelopeError):
            env.run({"id": "t", "action": "recv"})

    def test_timeout_returns_at_deadline(self):
        ex = Executor(retries=3, timeout=0.1)

        def slow(task):
            time.sleep(0.5)
            return "done"

        start = time.time()
        r = ex.run({"id": "t", "action": "slow", "handler": slow})
        self.assertLess(time.time() - start, 0.35, "超时没有按截止时间返回")
        self.assertFalse(r["ok"])


class TestRating(unittest.TestCase):
    def test_promote_requires_two_reviewers(self):
        led = RatingLedger(os.path.join(tempfile.mkdtemp(), "r.jsonl"))
        with self.assertRaises(LedgerSchemaError):
            led.append("execution_control", 3, 4, "自说自话", event_type="promote")

    def test_same_reviewer_rejected(self):
        led = RatingLedger(os.path.join(tempfile.mkdtemp(), "r.jsonl"))
        with self.assertRaises(LedgerSchemaError):
            led.append("execution_control", 3, 4, "在役", event_type="promote",
                       reviewer="same", verifier="same", in_service=True)

    def test_level_30_rejected(self):
        led = RatingLedger(os.path.join(tempfile.mkdtemp(), "r.jsonl"))
        with self.assertRaises(LedgerSchemaError):
            led.append("execution_control", 3, 30, "在役 30 天", event_type="promote",
                       reviewer="a", verifier="b", in_service=True)

    def test_unregistered_domain_rejected(self):
        led = RatingLedger(os.path.join(tempfile.mkdtemp(), "r.jsonl"))
        with self.assertRaises(LedgerSchemaError):
            led.append("in_service_counter", 1, 3, "在役", event_type="promote",
                       reviewer="a", verifier="b", in_service=True)

    def test_v2_downgrade_attack_detected_by_anchor(self):
        """整文件删掉 v2 字段、按旧口径重算哈希：台账内部自洽（这是它的极限），
        但外部锚定的根必然对不上 → 由锚定兜底。"""
        sd = tempfile.mkdtemp()
        path = os.path.join(sd, "rating_ledger.json")
        led = RatingLedger(path)
        led.append("task_ingest", 1, 1, "snapshot", event_type="snapshot")
        led.append("task_ingest", 1, 1, "snapshot", event_type="snapshot")

        from ledger.anchor import anchor_roots, verify_anchors
        anchor_roots(sd)          # 攻击前先钉一次
        self.assertTrue(verify_anchors(sd)["ok"])

        with open(path, "r", encoding="utf-8") as f:
            lines = [json.loads(x) for x in f if x.strip()]
        # 伪造：删 v2 字段 + 用旧口径重算本行与下一行
        for i, e in enumerate(lines):
            for k in ("event_type", "reviewer", "verifier", "in_service", "schema"):
                e.pop(k, None)
            if i == 0:
                e["entry_hash"] = _entry_hash(e)
            else:
                e["prev_hash"] = lines[0]["entry_hash"]
                e["entry_hash"] = _entry_hash(e)
        with open(path, "w", encoding="utf-8") as f:
            for e in lines:
                f.write(json.dumps(e, ensure_ascii=False) + "\n")

        self.assertFalse(verify_anchors(sd)["ok"], "整账降格重算未被锚定发现")

    def test_uptime_maps_to_level_not_days(self):
        self.assertEqual([eligible_level(d) for d in (0, 29, 30, 60, 90)], [0, 0, 3, 4, 5])
        sd = tempfile.mkdtemp()
        c = InServiceCounter(os.path.join(sd, "up.json"))
        now = time.time()
        for i in range(35, 0, -1):
            c.heartbeat(ts=now - i * 86400)
        led = RatingLedger(os.path.join(sd, "r.jsonl"))
        r = c.settle(led, old_level=2, reviewer="rev-A", verifier="ver-B")
        self.assertTrue(r["settled"])
        self.assertEqual(r["entry"]["new_level"], 3)   # 不是 35
        self.assertEqual(r["entry"]["domain"], "execution_control")


class TestSeedIntegrity(unittest.TestCase):
    def _registry(self):
        path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                            "seeds", "registry.json")
        with open(path, "r", encoding="utf-8") as f:
            return SeedRegistry(json.load(f))

    def test_status_tamper_breaks_verify(self):
        reg = self._registry()
        e = reg.entries[0]
        e["status"] = "unverified"
        probs = reg.verify()
        self.assertTrue(any("哈希不匹配" in p for p in probs), probs)

    def test_evidence_removal_breaks_verify(self):
        reg = self._registry()
        reg.entries[0]["evidence"] = ""
        probs = reg.verify()
        self.assertTrue(any("哈希不匹配" in p or "evidence" in p for p in probs), probs)

    def test_status_in_hash(self):
        e = {"seed_id": "S", "domain": "model_inference", "kind": "fact", "title": "t",
             "statement": "s", "confidence": "high", "source": {"repo": "r", "report": "p"},
             "status": "verified", "evidence": "报告二节", "hash_schema": "v2"}
        self.assertNotEqual(entry_hash(e), entry_hash(dict(e, status="unverified")))


class TestExternalAnchor(unittest.TestCase):
    def test_rewrite_detected(self):
        from ledger.anchor import anchor_roots, verify_anchors
        sd = tempfile.mkdtemp()
        RatingLedger(os.path.join(sd, "rating_ledger.json")).append(
            "task_ingest", 1, 1, "snapshot")
        anchor_roots(sd)
        self.assertTrue(verify_anchors(sd)["ok"])
        with open(os.path.join(sd, "rating_ledger.json"), "a", encoding="utf-8") as f:
            f.write(json.dumps({"seq": 2, "ts": "x", "domain": "task_ingest",
                                "old_level": 1, "new_level": 1, "evidence": "伪造",
                                "prev_hash": "0" * 64, "entry_hash": "f" * 64,
                                "event_type": "snapshot", "reviewer": "", "verifier": "",
                                "in_service": False, "schema": "v2"}, ensure_ascii=False) + "\n")
        self.assertFalse(verify_anchors(sd)["ok"])


class TestDocGuard(unittest.TestCase):
    def test_docs_and_code_in_sync(self):
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(
            os.path.abspath(__file__))), "tools"))
        import doc_guard
        self.assertEqual(doc_guard.check(), [])


if __name__ == "__main__":
    unittest.main()
