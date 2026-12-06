"""冒烟测试：内核闭环、权限闸、评级网格、台账链。"""
import json
import os
import shutil
import sys
import tempfile
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.kernel import TaiyiKernel
from domains import registry
from domains.agent_orchestration import AgentDirectory
from domains.execution_control import AnomalyInterventionRequired, Executor
from domains.task_ingest import Intake
from domains.task_planning import CyclicDependencyError, Planner
from domains.multi_agent_comms import Envelope, EnvelopeError, Handshake
from domains.output_delivery import Delivery
from governance import permissions as perm
from governance.gates import FiveGates, GateRejected
from governance.audit import AuditLog
from rating.ledger import RatingLedger
from rating.uptime import InServiceCounter, THRESHOLD_DAYS


class TestRating(unittest.TestCase):
    def test_levels(self):
        self.assertEqual(perm.required_level(perm.READ), 1)
        self.assertEqual(perm.required_level(perm.APPROVE), 4)

    def test_grid_wooden_barrel(self):
        m = registry.load()
        self.assertEqual(len(m.data["domains"]), 12)
        self.assertEqual(m.overall(), 1)  # v0.1 全域 A1 起步
        self.assertIn("task_ingest", m.weakest())

    def test_unregistered_domain_raises_typed_error(self):
        # 直连注册表取未实现域：抛明确类型，且仍兼容 KeyError 捕获
        with self.assertRaises(registry.DomainNotRegistered):
            registry.get("model_inference")
        with self.assertRaises(KeyError):
            registry.get("model_inference")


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
        # A1 档位：读操作放行，全链留审计
        receipt = self.kernel.submit({"id": "t1", "action": "echo", "domain": "execution_control"}, op=perm.READ)
        self.assertTrue(receipt["result"]["ok"])
        self.assertTrue(self.kernel.audit.verify())

    def test_execute_denied_below_a3(self):
        # 能力定权限：A1 档位执行权不开放，越权自动拦截
        with self.assertRaises(perm.PermissionDenied):
            self.kernel.submit({"id": "t3", "action": "run", "domain": "resource_scheduling"}, op=perm.EXECUTE)

    def test_execute_allowed_at_a3(self):
        # v0.3：执行管控升 A3，执行权放行
        receipt = self.kernel.submit({"id": "t4", "action": "run", "domain": "execution_control"}, op=perm.EXECUTE)
        self.assertTrue(receipt["result"]["ok"])

    def test_permission_denied_for_write(self):
        # v0.2：task_planning 升 A2 后写权限放行，改用仍为 A1 的资源调度域验证拦截
        with self.assertRaises(perm.PermissionDenied):
            self.kernel.submit({"id": "t2", "action": "write", "domain": "resource_scheduling"}, op=perm.WRITE)

    def test_unknown_domain_rejected(self):
        # 不接受自报域名：manifest 中不存在的域直接拒绝
        with self.assertRaises(ValueError):
            self.kernel.submit({"id": "t5", "action": "run", "domain": "ghost_domain"}, op=perm.READ)

    def test_facade_domain_not_executable(self):
        # 门面域（task_ingest 只有 allow()）不承接任务执行，权限放行后仍明确拒绝
        with self.assertRaises(ValueError):
            self.kernel.submit({"id": "t6", "action": "echo", "domain": "task_ingest"}, op=perm.READ)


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

class TestPlanner(unittest.TestCase):
    def test_dag_topo_order(self):
        p = Planner()
        plan = p.decompose("发布", [
            {"id": "a", "title": "写稿"},
            {"id": "b", "title": "审稿", "deps": ["a"]},
            {"id": "c", "title": "发布", "deps": ["b"]},
        ])
        self.assertEqual(plan["order"], ["a", "b", "c"])

    def test_cycle_rejected(self):
        p = Planner()
        with self.assertRaises(CyclicDependencyError):
            p.decompose("x", [
                {"id": "a", "deps": ["b"]},
                {"id": "b", "deps": ["a"]},
            ])

    def test_key_decisions_flagged(self):
        p = Planner()
        p.decompose("x", [
            {"id": "a", "key_decision": True},
            {"id": "b"},
        ])
        self.assertEqual(p.key_decisions(), ["a"])

    def test_unknown_dependency(self):
        p = Planner()
        with self.assertRaises(ValueError):
            p.decompose("x", [{"id": "a", "deps": ["ghost"]}])


class TestAgentDirectory(unittest.TestCase):
    def test_register_discover_route(self):
        d = AgentDirectory()
        d.register("alpha", ["writer"])
        d.register("beta", ["writer", "reviewer"])
        self.assertEqual(d.discover("reviewer"), ["beta"])
        r = d.route({"role": "writer", "action": "draft"})
        self.assertEqual(r["agent"], "alpha")  # 同角色按 id 序取首
        self.assertTrue(r["ok"])

    def test_route_no_match(self):
        d = AgentDirectory()
        d.register("alpha", ["writer"])
        r = d.route({"role": "ghost"})
        self.assertFalse(r["ok"])

    def test_duplicate_rejected(self):
        d = AgentDirectory()
        d.register("alpha", ["writer"])
        with self.assertRaises(ValueError):
            d.register("alpha", ["reviewer"])


class TestUptimeCounter(unittest.TestCase):
    def _counter(self, tmp, days_back):
        path = os.path.join(tmp, "uptime.json")
        c = InServiceCounter(path)
        now = time.time()
        for i in range(days_back, 0, -1):
            c.heartbeat(ts=now - i * 86400)
        c.heartbeat(ts=now)
        return c

    def test_consecutive_days(self):
        c = self._counter(tempfile.mkdtemp(), 5)
        self.assertEqual(c.consecutive_days(), 6)

    def test_gap_breaks_streak(self):
        tmp = tempfile.mkdtemp()
        path = os.path.join(tmp, "uptime.json")
        c = InServiceCounter(path)
        now = time.time()
        for i in (10, 9, 8, 0):  # 中间断档
            c.heartbeat(ts=now - i * 86400)
        self.assertEqual(c.consecutive_days(), 1)

    def test_settle_below_threshold(self):
        c = self._counter(tempfile.mkdtemp(), 3)
        led = RatingLedger(os.path.join(tempfile.mkdtemp(), "r.jsonl"))
        self.assertFalse(c.settle(led)["settled"])

    def test_settle_at_threshold(self):
        c = self._counter(tempfile.mkdtemp(), THRESHOLD_DAYS)
        led = RatingLedger(os.path.join(tempfile.mkdtemp(), "r.jsonl"))
        r = c.settle(led)
        self.assertTrue(r["settled"])
        self.assertTrue(led.verify())
        self.assertFalse(c.settle(led)["settled"])  # 同阈值不重复结算

class TestExecutorV03(unittest.TestCase):
    def test_batch_isolated_failures(self):
        ex = Executor()
        tasks = [{"id": "a", "action": "x"},
                 {"id": "b", "action": "y", "handler": lambda t: (_ for _ in ()).throw(RuntimeError("boom"))},
                 {"id": "c", "action": "z"}]
        r = ex.run_batch(tasks)
        self.assertTrue(r["ok"])
        self.assertFalse(r["results"][1]["ok"])
        self.assertTrue(r["results"][0]["ok"])

    def test_anomaly_intervention_and_reset(self):
        ex = Executor()
        for i in range(3):  # 连续失败触发熔断
            ex.run({"id": str(i), "action": "x", "handler": lambda t: (_ for _ in ()).throw(RuntimeError("down"))})
        self.assertIsNotNone(ex.intervention)
        with self.assertRaises(AnomalyInterventionRequired):
            ex.run({"id": "n", "action": "x"})
        closed = ex.intervene("operator-1")
        self.assertEqual(closed["closed"]["resolved_by"], "operator-1")
        self.assertIsNone(ex.intervention)
        self.assertTrue(ex.run({"id": "ok", "action": "x"})["ok"])


class TestEnvelopeHandshake(unittest.TestCase):
    def test_envelope_integrity(self):
        env = Envelope.make("a", "b", "DATA", {"k": 1})
        self.assertTrue(env.verify())
        env.msg["payload"] = {"k": 2}  # 篡改
        self.assertFalse(env.verify())

    def test_envelope_requires_fields(self):
        with self.assertRaises(EnvelopeError):
            Envelope.make("", "b", "DATA", {})

    def test_handshake_flow(self):
        h = Handshake()
        h.open("s1", "peer-x", ["planning"])
        self.assertEqual(h.session("s1")["state"], "hello_sent")
        r = h.accept("s1", ["review"])
        self.assertEqual(r["state"], "established")
        self.assertEqual(h.session("s1")["peer_caps"], ["review"])


class TestDelivery(unittest.TestCase):
    def test_clean_content_passes(self):
        d = Delivery()
        self.assertTrue(d.deliver("今天天气不错")["ok"])

    def test_phone_blocked(self):
        d = Delivery()
        r = d.deliver("联系我 13812345678")
        self.assertFalse(r["ok"])
        self.assertIn("phone number detected", r["reasons"])

    def test_banned_blocked(self):
        d = Delivery()
        r = d.deliver("先执行 rm -rf /")
        self.assertFalse(r["ok"])


if __name__ == "__main__":
    unittest.main()
