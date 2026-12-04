"""冒烟测试：内核闭环、权限闸、评级网格、台账链。"""
import json
import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.kernel import TaiyiKernel
from domains import registry
from domains.execution_control import Executor
from domains.task_ingest import Intake
from governance import permissions as perm
from governance.gates import FiveGates, GateRejected
from governance.audit import AuditLog
from rating.ledger import RatingLedger


class TestRating(unittest.TestCase):
    def test_levels(self):
        self.assertEqual(perm.required_level(perm.READ), 1)
        self.assertEqual(perm.required_level(perm.APPROVE), 4)

    def test_grid_wooden_barrel(self):
        m = registry.load()
        self.assertEqual(len(m.data["domains"]), 12)
        self.assertEqual(m.overall(), 1)  # v0.1 全域 L1 起步
        self.assertIn("task_ingest", m.weakest())


class TestPermissions(unittest.TestCase):
    def test_check_blocks_low_level(self):
        with self.assertRaises(perm.PermissionDenied):
            perm.check("task_planning", 1, perm.WRITE)
        perm.check("task_planning", 2, perm.WRITE)  # 达标放行

    def test_sensitive_requires_top(self):
        with self.assertRaises(perm.PermissionDenied):
            perm.check("trust_governance", 3, perm.APPROVE)
        perm.check("trust_governance", 4, perm.APPROVE)


class TestGates(unittest.TestCase):
    def test_validate_rejects_malformed(self):
        gates = FiveGates()
        with self.assertRaises(GateRejected):
            gates.run({"no_id": True}, 1)

    def test_sanitize_rejects_banned(self):
        gates = FiveGates()
        with self.assertRaises(GateRejected):
            gates.run({"id": "t1", "action": "rm -rf /"}, 1)


class TestKernel(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.kernel = TaiyiKernel(state_dir=self.tmp)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_end_to_end_task_read_op(self):
        # L1 档位：读操作放行，全链留审计
        receipt = self.kernel.submit({"id": "t1", "action": "echo", "domain": "execution_control"}, op=perm.READ)
        self.assertTrue(receipt["result"]["ok"])
        self.assertTrue(self.kernel.audit.verify())

    def test_execute_denied_at_l1(self):
        # 能力定权限：L1 档位执行权不开放，越权自动拦截
        with self.assertRaises(perm.PermissionDenied):
            self.kernel.submit({"id": "t3", "action": "run", "domain": "execution_control"}, op=perm.EXECUTE)

    def test_permission_denied_for_write(self):
        with self.assertRaises(perm.PermissionDenied):
            self.kernel.submit({"id": "t2", "action": "write", "domain": "task_planning"}, op=perm.WRITE)


class TestLedger(unittest.TestCase):
    def test_hash_chain(self):
        path = os.path.join(tempfile.mkdtemp(), "r.jsonl")
        led = RatingLedger(path)
        for i in range(3):
            led.append("task_ingest", 1, 1, f"evidence-{i}")
        self.assertTrue(led.verify())
        # 篡改即断链
        entries = led.entries
        entries[1]["new_level"] = 5
        with open(path, "r", encoding="utf-8") as f:
            lines = [json.loads(x) for x in f if x.strip()]
        lines[1]["new_level"] = 5
        with open(path, "w", encoding="utf-8") as f:
            for line in lines:
                f.write(json.dumps(line, ensure_ascii=False) + "\n")
        led2 = RatingLedger(path)
        self.assertFalse(led2.verify())


class TestIntake(unittest.TestCase):
    def test_burst_limit(self):
        intake = Intake(rate_per_sec=0.0, burst=2)
        self.assertTrue(intake.allow())
        self.assertTrue(intake.allow())
        self.assertFalse(intake.allow())


class TestExecutor(unittest.TestCase):
    def test_retry_then_fail(self):
        ex = Executor(retries=2, timeout=5.0)
        calls = {"n": 0}

        def boom(task):
            calls["n"] += 1
            raise RuntimeError("always fails")

        r = ex.run({"id": "t", "action": "x", "handler": boom})
        self.assertFalse(r["ok"])
        self.assertEqual(calls["n"], 2)


if __name__ == "__main__":
    unittest.main()
