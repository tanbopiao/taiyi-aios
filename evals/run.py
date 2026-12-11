#!/usr/bin/env python3
"""太一基座行为回归入口。

① 跑全量代码单测；② 逐题执行 evals/golden/*.json 黄金题，比对期望。
全绿才允许进入合并过闸（gates/checklist.md）。
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

GOLDEN = Path(__file__).resolve().parent / "golden"
REQUIRED_KEYS = {"id", "domain", "scenario", "desc", "call", "expect"}
KNOWN_DOMAINS = {
    "task_ingest", "task_planning", "agent_orchestration",
    "resource_scheduling", "execution_control", "context_memory",
    "model_inference", "tools_skills", "multi_agent_comms",
    "output_delivery", "trust_governance", "permission_tiering",
}


# —— 场景执行器：每个 scenario 对应一次真实调用 ——

def run_gate_reject(call):
    from governance.gates import FiveGates, GateRejected
    from governance.audit import AuditLog
    tmp = tempfile.mkdtemp()
    gates = FiveGates(audit=AuditLog(f"{tmp}/audit.jsonl"))
    try:
        gates.run(call["task"], call["level"])
        return {"rejected": False}
    except GateRejected as exc:
        gate = str(exc).split(":", 1)[0].strip()
        return {"rejected": True, "gate": gate}


def run_gate_accept(call):
    from governance.gates import FiveGates
    from governance.audit import AuditLog
    tmp = tempfile.mkdtemp()
    gates = FiveGates(audit=AuditLog(f"{tmp}/audit.jsonl"))
    gates.run(call["task"], call["level"])
    return {"accepted": gates.stats()["accepted"]}


def run_permission_ladder(call):
    from governance import permissions
    return {"levels": {op: permissions.required_level(op)
                       for op in ("read", "write", "execute", "approve")}}


def run_permission_denied(call):
    from governance import permissions
    try:
        permissions.check(call["domain"], call["level"], call["op"])
        return {"denied": False}
    except permissions.PermissionDenied as exc:
        return {"denied": True, "required": exc.required}


def run_delivery_check(call):
    from domains.output_delivery import Delivery
    return Delivery().check(call["content"])


def run_audit_chain(call):
    from governance.audit import AuditLog
    tmp = tempfile.mkdtemp()
    log = AuditLog(f"{tmp}/audit.jsonl")
    for ev in call["events"]:
        log.record(ev, {"src": "golden"})
    return {"verify": log.verify(), "seq_last": log.entries[-1]["seq"]}


SCENARIOS = {
    "gate_reject": run_gate_reject,
    "gate_accept": run_gate_accept,
    "permission_ladder": run_permission_ladder,
    "permission_denied": run_permission_denied,
    "delivery_check": run_delivery_check,
    "audit_chain": run_audit_chain,
}


def check_structure(case, name):
    problems = []
    missing = REQUIRED_KEYS - set(case)
    if missing:
        problems.append(f"{name}: 缺字段 {sorted(missing)}")
    if case.get("domain") not in KNOWN_DOMAINS:
        problems.append(f"{name}: domain 不在 12 能力域内")
    if case.get("scenario") not in SCENARIOS:
        problems.append(f"{name}: 未知场景 {case.get('scenario')!r}")
    return problems


def run_case(case):
    """执行单题，返回 (是否通过, 失败说明)。"""
    got = SCENARIOS[case["scenario"]](case["call"])
    expect = case["expect"]
    if "gate" in expect and got.get("gate") != expect["gate"]:
        return False, f"期望闸门 {expect['gate']}，实际 {got}"
    if "rejected" in expect and got.get("rejected") is not expect["rejected"]:
        return False, f"期望 rejected={expect['rejected']}，实际 {got}"
    if "accepted_min" in expect and got.get("accepted", 0) < expect["accepted_min"]:
        return False, f"期望放行数 ≥{expect['accepted_min']}，实际 {got}"
    if "levels" in expect and got.get("levels") != expect["levels"]:
        return False, f"期望阶梯 {expect['levels']}，实际 {got}"
    if "denied" in expect and got.get("denied") is not expect["denied"]:
        return False, f"期望 denied={expect['denied']}，实际 {got}"
    if "required" in expect and got.get("required") != expect["required"]:
        return False, f"期望所需档位 {expect['required']}，实际 {got}"
    if "ok" in expect and got.get("ok") is not expect["ok"]:
        return False, f"期望 ok={expect['ok']}，实际 {got}"
    if expect.get("reason_contains") and expect["reason_contains"] not in " ".join(got.get("reasons", [])):
        return False, f"期望理由含 {expect['reason_contains']!r}，实际 {got}"
    if "verify" in expect and got.get("verify") is not expect["verify"]:
        return False, f"期望验链 {expect['verify']}，实际 {got}"
    if "seq_last" in expect and got.get("seq_last") != expect["seq_last"]:
        return False, f"期望末条序号 {expect['seq_last']}，实际 {got}"
    return True, ""


def main():
    print("== ① 代码单测 ==")
    suite = unittest.defaultTestLoader.discover(str(ROOT / "tests"))
    result = unittest.TextTestRunner(verbosity=1).run(suite)
    tests_ok = result.wasSuccessful()

    print("== ② 黄金题集 ==")
    problems, passed, failed = [], 0, 0
    cases = sorted(GOLDEN.glob("*.json"))
    for path in cases:
        try:
            case = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            problems.append(f"{path.name}: JSON 解析失败（{exc}）")
            failed += 1
            continue
        p = check_structure(case, path.name)
        if p:
            problems += p
            failed += 1
            continue
        ok, why = run_case(case)
        mark = "绿" if ok else "红"
        print(f"  [{mark}] {case['id']} {case['desc']}" + (f" — {why}" if why else ""))
        passed, failed = (passed + 1, failed) if ok else (passed, failed + 1)
    print(f"[golden] 共 {len(cases)} 题：绿 {passed}，红 {failed}，结构问题 {len(problems)}")
    for p in problems:
        print(f"  - {p}")

    print("== 结果 ==")
    all_ok = tests_ok and failed == 0 and not problems
    print(f"单测：{'绿' if tests_ok else '红'}；黄金题：{'绿' if failed == 0 and not problems else '红'}")
    sys.exit(0 if all_ok else 1)


if __name__ == "__main__":
    main()
