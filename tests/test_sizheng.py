# -*- coding: utf-8 -*-
"""太一基座内的司证算子测试：对齐 core.py 实际接口。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core.sizheng import register_finding, record_run, verdict


def test_register_rejects_missing_sink():
    r = register_finding(sink="", chain=["a->b"], severity="high")
    assert r["ok"] is False
    assert "拒收" in r["error"]


def test_run_issues_credential_only_with_evidence():
    r = register_finding(sink="sink", chain=["a", "b"], severity="high")
    assert r["ok"] is True
    fid = r["finding_id"]
    ok = record_run(fid, "python poc.py", 0, "PoC 输出非空")
    assert ok["ok"] is True and ok["token"].startswith("P-")
    bad = record_run(fid, "python poc.py", 1, "")
    assert bad["ok"] is False


def test_verdict_states():
    r = register_finding(sink="sink", chain=["a"], severity="low")
    fid = r["finding_id"]
    v = verdict(fid)
    assert v["state"] == "未验证，不得上报"
    record_run(fid, "cmd", 0, "evidence")
    v2 = verdict(fid)
    assert v2["state"] == "已证实"
