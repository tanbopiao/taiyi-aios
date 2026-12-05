"""可信与治理域逐域测试：闸门拦截留痕、规则可注入、配额计数、审计链可验、向后兼容。"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from governance.audit import AuditLog
from governance.gates import FiveGates, GateRejected, DEFAULT_BANNED
from domains.trust_governance import GovernanceFacade


class TestGateRejectAudit(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.audit = AuditLog(os.path.join(self.tmp, "audit.jsonl"))

    def test_sanitize_reject_is_recorded(self):
        gates = FiveGates(audit=self.audit)
        with self.assertRaises(GateRejected):
            gates.run({"id": "t1", "action": "rm -rf /"}, 1)
        rejects = [e for e in self.audit.entries if e["event"] == "gate_rejected"]
        self.assertEqual(len(rejects), 1)
        self.assertEqual(rejects[0]["detail"]["gate"], "sanitize")
        self.assertEqual(rejects[0]["detail"]["task_id"], "t1")

    def test_validate_reject_is_recorded(self):
        gates = FiveGates(audit=self.audit)
        with self.assertRaises(GateRejected):
            gates.run({"no_id": True}, 1)
        rejects = [e for e in self.audit.entries if e["event"] == "gate_rejected"]
        self.assertEqual(len(rejects), 1)
        self.assertEqual(rejects[0]["detail"]["gate"], "validate")

    def test_banned_rules_injectable(self):
        custom = ["forbidden-keyword"]
        gates = FiveGates(audit=self.audit, banned=custom)
        with self.assertRaises(GateRejected):
            gates.run({"id": "t2", "action": "handle forbidden-keyword"}, 1)
        # 缺省表仍保留原有三条
        self.assertEqual(DEFAULT_BANNED, ("rm -rf", "DROP TABLE", "<script>"))

    def test_quota_stats_count(self):
        gates = FiveGates(audit=self.audit, quota=lambda t: t.get("action") != "limited")
        gates.run({"id": "ok", "action": "run"}, 1)
        with self.assertRaises(GateRejected):
            gates.run({"id": "no", "action": "limited"}, 1)
        stats = gates.stats()
        self.assertEqual(stats["accepted"], 1)
        self.assertEqual(stats["rejected"], 1)

    def test_audit_chain_still_verifies(self):
        gates = FiveGates(audit=self.audit)
        gates.run({"id": "ok", "action": "run"}, 1)
        with self.assertRaises(GateRejected):
            gates.run({"id": "no", "action": "rm -rf /"}, 1)
        self.assertTrue(self.audit.verify())

    def test_backward_compatible_without_audit(self):
        gates = FiveGates()  # 无 audit、无 quota、无 banned
        result = gates.run({"id": "ok", "action": "run"}, 1)
        self.assertTrue(result["accepted"])
        with self.assertRaises(GateRejected):  # 缺省禁词仍生效
            gates.run({"id": "no", "action": "DROP TABLE x"}, 1)
        self.assertEqual(gates.stats()["rejected"], 1)


class TestGovernanceFacade(unittest.TestCase):
    def test_facade_exposes_stats_and_records(self):
        tmp = tempfile.mkdtemp()
        audit = AuditLog(os.path.join(tmp, "audit.jsonl"))
        facade = GovernanceFacade(audit=audit)
        facade.vet({"id": "f1", "action": "run"}, 1)
        with self.assertRaises(GateRejected):
            facade.vet({"id": "f2", "action": "<script>"}, 1)
        self.assertEqual(facade.stats()["accepted"], 1)
        self.assertEqual(facade.stats()["rejected"], 1)
        events = [r["event"] for r in facade.records()]
        self.assertIn("gates_passed", events)
        self.assertIn("gate_rejected", events)

    def test_facade_without_audit_returns_empty_records(self):
        facade = GovernanceFacade()
        facade.vet({"id": "f3", "action": "run"}, 1)
        self.assertEqual(facade.records(), [])


if __name__ == "__main__":
    unittest.main()
