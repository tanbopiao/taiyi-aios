"""进化内核分身冒烟测试：评审门拦截、幂等投喂、台账链核验。"""
import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from evolution.kernel import EvolutionKernel, SeedBlocked
from evolution.ledger import EvolutionLedger

PASS = {g: True for g in (
    "spec_compliance", "naming", "engineering", "semantic_alignment", "review_record")}


def _kernel():
    return EvolutionKernel(state_dir=tempfile.mkdtemp())


def _seed(sid="SEED-TEST-1"):
    return {"seed_id": sid, "source": "全域真值", "truth": "示例真值", "review": dict(PASS)}


class TestEvolution(unittest.TestCase):
    def setUp(self):
        self.k = _kernel()

    def test_feed_and_ledger(self):
        r = self.k.feed(_seed())
        self.assertTrue(r["fed"])
        self.assertTrue(self.k.ledger.verify())

    def test_gate_blocks(self):
        bad = _seed()
        bad["review"]["naming"] = False
        with self.assertRaises(SeedBlocked):
            self.k.feed(bad)
        self.assertEqual(self.k.ledger.entries, [])

    def test_gate_blocks_banned_pattern(self):
        bad = _seed("SEED-TEST-2")
        bad["truth"] = "rm -rf /"
        with self.assertRaises(SeedBlocked):
            self.k.feed(bad)

    def test_duplicate_idempotent(self):
        self.k.feed(_seed())
        r = self.k.feed(_seed())
        self.assertFalse(r["fed"])
        self.assertEqual(r["reason"], "duplicate")
        self.assertEqual(len(self.k.ledger.entries), 1)

    def test_cycle_report(self):
        report = self.k.cycle([_seed("S1"), _seed("S1"), _seed("S2")])
        self.assertEqual(report["fed"], ["S1", "S2"])
        self.assertEqual(report["duplicate"], ["S1"])
        self.assertTrue(report["ledger_ok"])

    def test_ledger_tamper_detection(self):
        path = os.path.join(tempfile.mkdtemp(), "evo.jsonl")
        led = EvolutionLedger(path)
        led.append({"seed_id": "A", "source": "", "truth": "", "review": {}})
        led.append({"seed_id": "B", "source": "", "truth": "", "review": {}})
        self.assertTrue(led.verify())
        led.entries[0]["record"]["truth"] = "被篡改"
        self.assertFalse(led.verify())


if __name__ == "__main__":
    unittest.main()
