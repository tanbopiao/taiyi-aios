import json
import os
import tempfile
import unittest

from hub.store import Hub, HubError


def levels(**kw):
    base = {d: 1 for d in (
        "task_ingest", "task_planning", "agent_orchestration", "resource_scheduling",
        "execution_control", "context_memory", "model_inference", "tools_skills",
        "multi_agent_comms", "output_delivery", "trust_governance", "permission_tiering")}
    base.update(kw)
    return base


class TestHub(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.db = os.path.join(self.tmp, "hub.db")
        self.hub = Hub(self.db)
        self.pol = self.hub.publish("0.3.3")

    def test_boot_fingerprint_matches_hub_publish(self):
        """中枢发的指纹必须与节点 boot 用的 policy_digest 同源，否则永远对不上。"""
        from core import anchor
        self.assertEqual(self.pol["fingerprint"], anchor.policy_digest())

    def test_single_node_green(self):
        self.hub.report("ZR-A", did="DID-A", levels=levels(), root="r1", node_seq=1)
        out = self.hub.check()
        self.assertEqual(out["overall"], "green", out)
        self.assertEqual(out["nodes"][0]["light"], "green")

    def test_two_nodes_same_everything_green(self):
        self.hub.report("ZR-A", levels=levels(), root="a1", node_seq=1)
        self.hub.report("ZR-B", levels=levels(), root="b1", node_seq=1)
        self.assertEqual(self.hub.check()["overall"], "green")

    def test_lagging_policy_version_is_yellow(self):
        self.hub.publish("0.3.4", baseline_levels=levels())
        # 节点还停在 0.3.3 的旧指纹上
        old = [p for p in self.hub.policies() if p["version"] == "0.3.3"][0]
        self.hub.report("ZR-A", policy_version="0.3.3", fingerprint=old["fingerprint"],
                        levels=levels(), root="r1", node_seq=1)
        out = self.hub.check()
        self.assertEqual(out["overall"], "yellow")
        self.assertTrue(any("落后" in r for r in out["nodes"][0]["reasons"]))

    def test_unknown_policy_is_red(self):
        self.hub.report("ZR-A", policy_version="9.9.9", fingerprint="deadbeef",
                        levels=levels(), root="r1", node_seq=1)
        out = self.hub.check()
        self.assertEqual(out["nodes"][0]["light"], "red")
        self.assertIn("从未发布", "".join(out["nodes"][0]["reasons"]))

    def test_anchor_gap_is_red(self):
        self.hub.report("ZR-A", levels=levels(), root="r1", node_seq=1)
        self.hub.report("ZR-A", levels=levels(), root="r2", node_seq=2)
        # 跳过 3，直接报 4
        res = self.hub.report("ZR-A", levels=levels(), root="r4", node_seq=4)
        self.assertTrue(any("断链" in p for p in res["immediate_problems"]))
        out = self.hub.check()
        self.assertEqual(out["overall"], "red")

    def test_seq_rollback_is_red(self):
        self.hub.report("ZR-A", levels=levels(), root="r1", node_seq=1)
        self.hub.report("ZR-A", levels=levels(), root="r2", node_seq=2)
        self.hub.report("ZR-A", levels=levels(), root="r1", node_seq=1)  # 倒退
        self.assertEqual(self.hub.check()["overall"], "red")

    def test_levels_drift_across_nodes_is_yellow(self):
        self.hub.report("ZR-A", levels=levels(execution_control=3), root="a1", node_seq=1)
        self.hub.report("ZR-B", levels=levels(execution_control=1), root="b1", node_seq=1)
        out = self.hub.check()
        self.assertEqual(out["overall"], "yellow", out)
        for n in out["nodes"]:
            self.assertEqual(n["light"], "yellow")
            self.assertTrue(any("木桶" in r for r in n["reasons"]))

    def test_levels_vs_baseline_is_yellow(self):
        hub = Hub(os.path.join(self.tmp, "hub2.db"))
        hub.publish("0.3.3", baseline_levels=levels(execution_control=3))
        hub.report("ZR-A", levels=levels(execution_control=2), root="r1", node_seq=1)
        self.assertEqual(hub.check()["nodes"][0]["light"], "yellow")

    def test_unregistered_extension_is_yellow(self):
        self.hub.report("ZR-A", levels=levels(), root="r1", node_seq=1,
                        extensions=["ext:luoding/portal"])
        out = self.hub.check()
        self.assertEqual(out["nodes"][0]["light"], "yellow")
        self.assertIn("扩展未登记", "".join(out["nodes"][0]["reasons"]))

    def test_registered_extension_is_green(self):
        self.hub.register_extension("ext:luoding/portal", "ZR-A", "0.3.3")
        self.hub.report("ZR-A", levels=levels(), root="r1", node_seq=1,
                        extensions=["ext:luoding/portal"])
        self.assertEqual(self.hub.check()["overall"], "green")

    def test_bad_extension_namespace_rejected(self):
        with self.assertRaises(HubError):
            self.hub.register_extension("luoding", "ZR-A", "0.3.3")

    def test_report_without_root_rejected(self):
        with self.assertRaises(HubError):
            self.hub.report("ZR-A", levels=levels(), root=None, node_seq=1)

    def test_tampered_policy_sig_is_red(self):
        self.hub.report("ZR-A", levels=levels(), root="r1", node_seq=1)
        self.hub.conn.execute("UPDATE policy_versions SET sig='0'*64")
        self.hub.conn.commit()
        self.assertEqual(self.hub.check()["overall"], "red")

    def test_anchor_log_is_append_only(self):
        """中枢只记录、不修复：别人的根写进来不覆盖旧的。"""
        self.hub.report("ZR-A", levels=levels(), root="r1", node_seq=1)
        self.hub.report("ZR-A", levels=levels(), root="r2", node_seq=2)
        rows = self.hub.conn.execute(
            "SELECT root FROM anchor_log WHERE node_id='ZR-A' ORDER BY node_seq").fetchall()
        self.assertEqual([r["root"] for r in rows], ["r1", "r2"])


if __name__ == "__main__":
    unittest.main()
