"""不变量注册表：把文档里的红线编译成可执行断言。

规则不写在 md 里等人去读，而是写成 INV-* 对象：
- 每条有唯一编号、原文口径、文档锚点、代码锚点；
- 每条自带一个可执行 check（跑一次就知道这条红线还在不在）；
- `python3 -m governance.invariants` 全跑；CI 与 doc_guard 双重把关。

新增红线的正确姿势：先在这里加 INV，再去改代码，最后在 docs/INVARIANTS.md 登记。
"""
import os
import tempfile


class InvariantViolated(AssertionError):
    pass


class Invariant:
    __slots__ = ("id", "statement", "doc", "code_ref", "check")

    def __init__(self, id, statement, doc, code_ref, check):
        self.id, self.statement, self.doc = id, statement, doc
        self.code_ref, self.check = code_ref, check

    def run(self):
        try:
            self.check()
        except InvariantViolated:
            raise
        except Exception as exc:
            raise InvariantViolated(f"{self.id} 失败：{exc}") from exc
        return True

    def as_dict(self):
        return {"id": self.id, "statement": self.statement, "doc": self.doc, "code_ref": self.code_ref}


REGISTRY = {}


def invariant(id, statement, doc, code_ref):
    def deco(fn):
        REGISTRY[id] = Invariant(id, statement, doc, code_ref, fn)
        return fn
    return deco


def ids():
    return tuple(REGISTRY.keys())


def run_all():
    results = []
    for inv in REGISTRY.values():
        try:
            inv.run()
            results.append({"id": inv.id, "ok": True})
        except InvariantViolated as exc:
            results.append({"id": inv.id, "ok": False, "reason": str(exc)})
    return results


def _tmp():
    return tempfile.mkdtemp(prefix="taiko-inv-")


# ———————————————————————————— 锚定 ————————————————————————————

@invariant("INV-ANCHOR-01",
           "任何执行者第一步必须 boot；无 receipt 不得提交任务",
           "docs/INVARIANTS.md#INV-ANCHOR-01",
           "core/anchor.py::verify")
def _inv_anchor_required():
    from core.runtime import Runtime
    from core.anchor import AnchorMissing
    rt = Runtime(state_dir=_tmp())
    try:
        rt.submit({"id": "t", "action": "echo", "domain": "execution_control"}, op="read")
    except AnchorMissing:
        return
    raise InvariantViolated("未 boot 也提交成功")


@invariant("INV-ANCHOR-02",
           "策略（manifest 或不变量集）变更后，旧 receipt 立即失效",
           "docs/INVARIANTS.md#INV-ANCHOR-02",
           "core/anchor.py::policy_digest")
def _inv_anchor_policy_bind():
    from core import anchor
    sd = _tmp()
    r = anchor.boot(sd)
    bad = dict(r, policy="0" * 64)
    try:
        anchor.verify(bad, sd)
    except anchor.AnchorMissing:
        return
    raise InvariantViolated("policy 不匹配仍放行")


# ———————————————————————————— 五关 ————————————————————————————

@invariant("INV-GATE-05",
           "闸门必须实跑五关：校验→净化→授权→限幅→审计；授权不可在闸门外省略",
           "docs/INVARIANTS.md#INV-GATE-05",
           "governance/gates.py::FiveGates.run")
def _inv_five_gates():
    from core import anchor
    from governance.gates import FiveGates, GateRejected, GATE_ORDER
    assert GATE_ORDER == ("validate", "sanitize", "authorize", "quota", "audit"), GATE_ORDER
    sd = _tmp()
    receipt = anchor.boot(sd)
    g = FiveGates(state_dir=sd, quota=lambda t: True)
    # 授权关真跑：无 receipt 必须拦
    try:
        g.run({"id": "t", "action": "echo"}, 4, op="read", receipt=None)
        raise InvariantViolated("闸门未做授权")
    except GateRejected:
        pass
    # 越权必须拦：A1 域申请 approve（越权保留 PermissionDenied 原类型）
    try:
        g.run({"id": "t", "action": "echo"}, 1, op="approve", receipt=receipt)
        raise InvariantViolated("越权未被授权关拦住")
    except (GateRejected, PermissionError):
        pass


@invariant("INV-SANITIZE-01",
           "净化必须先归一化再匹配：多空格/制表符/全角等变体一律拦截",
           "docs/INVARIANTS.md#INV-SANITIZE-01",
           "governance/gates.py::_normalize")
def _inv_sanitize_variants():
    from governance.gates import FiveGates, GateRejected
    variants = ["rm -rf /", "rm  -rf /", "rm\t-rf /", "ｒｍ -rf /", "rm -r -f /",
                "DROP  TABLE t", "drop\ttable t", "<script>x</script"]
    for v in variants:
        try:
            FiveGates()._gate_sanitize({"id": "t", "action": v})
        except GateRejected:
            continue
        raise InvariantViolated(f"变体放行：{v!r}")


@invariant("INV-SANITIZE-02",
           "净化不得误伤：正常中文与普通文本必须放行",
           "docs/INVARIANTS.md#INV-SANITIZE-02",
           "governance/gates.py::FiveGates._gate_sanitize")
def _inv_sanitize_precision():
    from governance.gates import FiveGates
    for ok_text in ["今天天气不错", "生成一版海报，主题：太一", "保护表结构，勿删"]:
        FiveGates()._gate_sanitize({"id": "t", "action": ok_text})


# ———————————————————————————— 信封 / 超时 ————————————————————————————

@invariant("INV-ENVELOPE-01",
           "信封完整性失败必须阻断执行，不得只报不拦",
           "docs/INVARIANTS.md#INV-ENVELOPE-01",
           "domains/multi_agent_comms.py::Envelope.run")
def _inv_envelope_fail_closed():
    from domains.multi_agent_comms import Envelope, EnvelopeError
    env = Envelope.make("a", "b", "DATA", {"k": 1})
    env.msg["payload"] = {"k": 2}
    try:
        env.run({"id": "t", "action": "recv"})
    except EnvelopeError:
        return
    raise InvariantViolated("篡改信封仍返回 ok")


@invariant("INV-TIMEOUT-01",
           "超时必须按截止时间返回，不得等执行体跑完再算账",
           "docs/INVARIANTS.md#INV-TIMEOUT-01",
           "domains/execution_control.py::Executor._run_one")
def _inv_timeout_deadline():
    import time
    from domains.execution_control import Executor
    ex = Executor(retries=3, timeout=0.1)

    def slow(task):
        time.sleep(0.5)
        return "done"

    start = time.time()
    r = ex.run({"id": "t", "action": "slow", "handler": slow})
    elapsed = time.time() - start
    assert elapsed < 0.35, f"超时未按截止返回：{elapsed:.2f}s"
    assert not r["ok"], r


# ———————————————————————————— 台账 ————————————————————————————

@invariant("INV-RATING-SCHEMA-01",
           "评级台账必须带复核人/核验人与在役证据；无复核不得晋升；档位只允许 1–5",
           "docs/INVARIANTS.md#INV-RATING-SCHEMA-01",
           "rating/ledger.py::RatingLedger.append")
def _inv_rating_schema():
    from rating.ledger import RatingLedger, LedgerSchemaError
    led = RatingLedger(os.path.join(_tmp(), "r.jsonl"))
    # 无复核人晋升 → 拒
    try:
        led.append("execution_control", 3, 4, "自说自话", event_type="promote")
        raise InvariantViolated("无复核人晋升被放行")
    except LedgerSchemaError:
        pass
    # 非法档位 → 拒
    try:
        led.append("execution_control", 3, 30, "在役 30 天", event_type="promote",
                   reviewer="r1", verifier="r2", in_service=True)
        raise InvariantViolated("档位 30 被放行")
    except LedgerSchemaError:
        pass
    # 同一人既复核又核验 → 拒
    try:
        led.append("execution_control", 3, 4, "在役", event_type="promote",
                   reviewer="same", verifier="same", in_service=True)
        raise InvariantViolated("同人复核被放行")
    except LedgerSchemaError:
        pass


@invariant("INV-UPTIME-01",
           "在役天数只映射到 1–5 档，且不得向未登记域名写档位",
           "docs/INVARIANTS.md#INV-UPTIME-01",
           "rating/uptime.py::InServiceCounter.settle")
def _inv_uptime_level():
    from domains import registry
    from rating.uptime import InServiceCounter, eligible_level
    for days, lv in ((0, 0), (29, 0), (30, 3), (60, 4), (90, 5)):
        assert eligible_level(days) == lv, (days, eligible_level(days))
    m = registry.load()
    assert m.has_domain("execution_control")
    assert not m.has_domain("in_service_counter")


@invariant("INV-SEED-HASH-01",
           "种子的核验状态与证据必须纳入哈希：改 status/evidence 必须断链",
           "docs/INVARIANTS.md#INV-SEED-HASH-01",
           "seeds/loader.py::_hash_payload")
def _inv_seed_hash_covers_status():
    from seeds.loader import entry_hash
    e = {"seed_id": "S", "domain": "model_inference", "kind": "fact", "title": "t",
         "statement": "s", "confidence": "high", "source": {"repo": "r", "report": "p"},
         "status": "verified-2026-12-04", "evidence": "报告二节", "hash_schema": "v2"}
    h1 = entry_hash(e)
    e2 = dict(e, status="unverified")
    e3 = dict(e, evidence="（来源已删除）")
    assert h1 != entry_hash(e2) and h1 != entry_hash(e3), "status/evidence 未纳入哈希"


@invariant("INV-EVO-EVIDENCE-01",
           "五项评审门必须凭可机验证据通过，自报 true 一律拦截",
           "docs/INVARIANTS.md#INV-EVO-EVIDENCE-01",
           "evolution/kernel.py::EvolutionKernel.review")
def _inv_evo_gates_need_evidence():
    from evolution.kernel import EvolutionKernel, SeedBlocked
    k = EvolutionKernel(state_dir=_tmp())
    fake = {"seed_id": "SEED-FAKE-001", "source": "无来源", "truth": "无证据的断言",
            "review": {g: True for g in (
                "spec_compliance", "naming", "engineering", "semantic_alignment", "review_record")}}
    try:
        k.feed(fake)
        raise InvariantViolated("零证据种子投喂成功")
    except SeedBlocked:
        pass


@invariant("INV-EVO-TRACE-01",
           "被拦截的种子必须落台账，不得只留在内存报告里",
           "docs/INVARIANTS.md#INV-EVO-TRACE-01",
           "evolution/kernel.py::EvolutionKernel.cycle")
def _inv_evo_blocked_traced():
    from evolution.kernel import EvolutionKernel
    k = EvolutionKernel(state_dir=_tmp())
    k.cycle([{"seed_id": "SEED-BAD-001", "truth": "x", "review": {}}])
    blocked = [e for e in k.ledger.entries if e["record"].get("event") == "blocked"]
    assert blocked, "拦截未落台账"


# ———————————————————————————— 外部锚定 ————————————————————————————

@invariant("INV-DAG-ANCHOR-01",
           "三本账的 Merkle 根必须逐日落外部锚，整账重写必须与锚对不上",
           "docs/INVARIANTS.md#INV-DAG-ANCHOR-01",
           "ledger/anchor.py::anchor_roots")
def _inv_external_anchor():
    from ledger.anchor import anchor_roots, verify_anchors
    sd = _tmp()
    r1 = anchor_roots(sd)
    assert r1["root"] != "0" * 64
    assert verify_anchors(sd)["ok"]
    # 篡改后必须对不上
    import json
    path = os.path.join(sd, "audit.jsonl")
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps({"seq": 99, "ts": "x", "event": "forge", "detail": {},
                            "prev_hash": "0" * 64, "entry_hash": "f" * 64}, ensure_ascii=False) + "\n")
    assert not verify_anchors(sd)["ok"], "整账被改后锚仍通过"
    _ = r1


if __name__ == "__main__":
    import json
    print(json.dumps(run_all(), ensure_ascii=False, indent=1))
