"""在役计数器接线测试：CLI 录心跳、幂等、达阈值自动结算入评级台账。"""
import json
import os
import sys
import tempfile
import time
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from evolution import inservice
from rating.ledger import RatingLedger
from rating.uptime import THRESHOLD_DAYS


class TestInServiceWiring(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.state = os.path.join(self.tmp, "in_service.json")
        self.ledger_path = os.path.join(self.tmp, "rating_ledger.json")

    def _run(self):
        out = inservice.main(["--state", self.state, "--ledger", self.ledger_path])
        self.assertEqual(out, 0)
        with open(self.state, "r", encoding="utf-8") as f:
            state = json.load(f)
        entries = []
        if os.path.exists(self.ledger_path):
            with open(self.ledger_path, "r", encoding="utf-8") as f:
                entries = [json.loads(line) for line in f if line.strip()]
        return state, entries

    def test_first_run_records_today_and_marks_in_service(self):
        state, entries = self._run()
        self.assertEqual(state["days"], [time.strftime("%Y-%m-%d")])
        self.assertEqual(state["settled_threshold"], 0)
        self.assertEqual(entries, [])

    def test_same_day_run_is_idempotent(self):
        self._run()
        state, entries = self._run()
        self.assertEqual(len(state["days"]), 1)
        self.assertEqual(entries, [])

    def test_threshold_reached_settles_into_ledger(self):
        days = [time.strftime("%Y-%m-%d", time.localtime(time.time() - 86400 * (THRESHOLD_DAYS - 1 - i)))
                for i in range(THRESHOLD_DAYS - 1)]
        with open(self.state, "w", encoding="utf-8") as f:
            json.dump({"days": days, "settled_threshold": 0}, f)
        state, entries = self._run()
        self.assertEqual(state["settled_threshold"], THRESHOLD_DAYS)
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0]["domain"], "in_service_counter")
        self.assertIn(f"in-service: {THRESHOLD_DAYS} consecutive days", entries[0]["evidence"])
        ledger = RatingLedger(self.ledger_path)
        self.assertTrue(ledger.verify())

    def test_settle_does_not_repeat_after_threshold(self):
        days = [time.strftime("%Y-%m-%d", time.localtime(time.time() - 86400 * (THRESHOLD_DAYS - 1 - i)))
                for i in range(THRESHOLD_DAYS)]
        with open(self.state, "w", encoding="utf-8") as f:
            json.dump({"days": days, "settled_threshold": THRESHOLD_DAYS}, f)
        state, entries = self._run()
        self.assertEqual(entries, [])


if __name__ == "__main__":
    unittest.main()
