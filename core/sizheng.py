"""司证核心算子：PoC 实证验证。铭文：实证为凭，无证不立。"""
from __future__ import annotations
from typing import Any, Dict, List
import time
import hashlib

# 台账：发现、执行记录、裁决均只增不改（裁断有痕）。
_FINDINGS: Dict[str, Dict[str, Any]] = {}
_RUNS: Dict[str, List[Dict[str, Any]]] = {}
_VERDICTS: Dict[str, List[Dict[str, Any]]] = {}
_SEQ = {"n": 0}


def _next_id(prefix: str) -> str:
    _SEQ["n"] += 1
    stamp = hashlib.sha1(f"{prefix}{_SEQ['n']}{time.time_ns()}".encode()).hexdigest()[:8]
    return f"{prefix}-{stamp}"


def register_finding(sink: str, chain: List[str], severity: str, preconditions: List[str] | None = None) -> Dict[str, Any]:
    """过台必检：候选发现登记，缺 sink 或调用链的拒收。"""
    if not sink or not chain:
        return {"ok": False, "error": "发现缺 sink 或调用链，拒收（过台必检）"}
    fid = _next_id("F")
    _FINDINGS[fid] = {
        "sink": sink,
        "chain": list(chain),
        "severity": severity,
        "preconditions": list(preconditions or []),
        "time": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
    }
    _RUNS[fid] = []
    _VERDICTS[fid] = []
    return {"ok": True, "finding_id": fid}


def record_run(finding_id: str, command: str, exit_code: int, evidence: str) -> Dict[str, Any]:
    """沙箱实跑记录：退出码为零且证据非空才签发凭证；记录只增不改。"""
    if finding_id not in _FINDINGS:
        return {"ok": False, "error": f"未知发现：{finding_id}"}
    entry = {
        "command": command,
        "exit_code": exit_code,
        "evidence": evidence,
        "time": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
    }
    _RUNS[finding_id].append(entry)
    if exit_code == 0 and evidence.strip():
        token = _next_id("P")
        entry["token"] = token
        return {"ok": True, "token": token, "runs": len(_RUNS[finding_id])}
    return {"ok": False, "error": "退出码非零或证据为空，不签发凭证", "runs": len(_RUNS[finding_id])}


def verdict(finding_id: str) -> Dict[str, Any]:
    """裁决留痕：有凭证即已证实；有失败记录即不可证降级；无记录即未验证不得上报。"""
    if finding_id not in _FINDINGS:
        return {"ok": False, "error": f"未知发现：{finding_id}"}
    tokens = [r["token"] for r in _RUNS[finding_id] if "token" in r]
    if tokens:
        state, basis = "已证实", f"凭证 {tokens[-1]}"
    elif _RUNS[finding_id]:
        state, basis = "不可证，降级", "存在失败执行记录且无凭证"
    else:
        state, basis = "未验证，不得上报", "无沙箱执行记录"
    entry = {"state": state, "basis": basis, "time": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
    _VERDICTS[finding_id].append(entry)
    return {"ok": True, "finding_id": finding_id, "state": state, "basis": basis}


DISPATCH = {
    "register_finding": register_finding,
    "record_run": record_run,
    "verdict": verdict,
}

TOOLS_META = {
    "register_finding": {
        "desc": "司证登记候选发现（缺 sink 或调用链拒收）",
        "schema": {"type": "object", "properties": {"sink": {"type": "string"}, "chain": {"type": "array", "items": {"type": "string"}}, "severity": {"type": "string"}, "preconditions": {"type": "array", "items": {"type": "string"}}}, "required": ["sink", "chain", "severity"]},
    },
    "record_run": {
        "desc": "司证记录沙箱执行（退出码零且证据非空才签发凭证）",
        "schema": {"type": "object", "properties": {"finding_id": {"type": "string"}, "command": {"type": "string"}, "exit_code": {"type": "integer"}, "evidence": {"type": "string"}}, "required": ["finding_id", "command", "exit_code", "evidence"]},
    },
    "verdict": {
        "desc": "司证裁决（已证实/不可证降级/未验证不得上报）",
        "schema": {"type": "object", "properties": {"finding_id": {"type": "string"}}, "required": ["finding_id"]},
    },
}
