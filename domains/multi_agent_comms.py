"""多体通信域（v0.3）：消息信封 + 握手协议。
目标档位 L2——信封完整性可校验，握手会话可追溯。
入口自净：信封构造与握手入口收到输入先过共享净化，不信任调用方。"""
import hashlib
import json
import time

from governance.sanitize import entry_guard

_HELLO = "HELLO"
_HELLO_ACK = "HELLO_ACK"


class EnvelopeError(ValueError):
    """信封字段缺失或完整性校验失败。"""


def _seal(sender: str, recipient: str, msg_type: str, payload, ts: str, nonce: str) -> str:
    raw = json.dumps([sender, recipient, msg_type, payload, ts, nonce],
                     ensure_ascii=False, sort_keys=True).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


class Envelope:
    """消息信封：发送方/接收方/类型/载荷 + 时间戳 + 完整性哈希。

    - Envelope.make(...)：构造并封口
    - env.verify()：重算哈希，篡改即失败
    """

    def __init__(self, sender: str, recipient: str, msg_type: str, payload,
                 ts: str, nonce: str, integrity: str):
        self.msg = {"sender": sender, "recipient": recipient, "type": msg_type,
                    "payload": payload, "ts": ts, "nonce": nonce}
        self.integrity = integrity

    @classmethod
    @entry_guard
    def make(cls, sender: str, recipient: str, msg_type: str, payload,
             nonce: str = None) -> "Envelope":
        if not sender or not recipient or not msg_type:
            raise EnvelopeError("sender/recipient/type are required")
        nonce = nonce or f"n{time.time_ns()}"
        ts = time.strftime("%Y-%m-%dT%H:%M:%S%z")
        integrity = _seal(sender, recipient, msg_type, payload, ts, nonce)
        env = cls(sender, recipient, msg_type, payload, ts, nonce, integrity)
        env.msg["nonce"] = nonce
        return env

    def verify(self) -> bool:
        m = self.msg
        return _seal(m["sender"], m["recipient"], m["type"], m["payload"],
                     m["ts"], m["nonce"]) == self.integrity

    def run(self, task: dict) -> dict:
        return {"ok": True, "output": {"verified": self.verify(), "type": self.msg["type"]}}


class Handshake:
    """最小握手协议：HELLO（带能力清单）→ HELLO_ACK → 会话建立。

    - open(session_id, peer, capabilities)：发起握手
    - accept(session_id, capabilities)：对端应答，会话就绪
    - session(session_id)：查询会话状态
    """

    def __init__(self):
        self._sessions = {}

    @entry_guard
    def open(self, session_id: str, peer: str, capabilities: list) -> dict:
        if not session_id or session_id in self._sessions:
            raise ValueError(f"invalid or duplicate session: {session_id!r}")
        hello = Envelope.make("self", peer, _HELLO, {"capabilities": capabilities})
        self._sessions[session_id] = {
            "peer": peer, "state": "hello_sent",
            "local_caps": list(capabilities or []), "peer_caps": [],
        }
        return {"session": session_id, "state": "hello_sent", "envelope": hello.msg}

    @entry_guard
    def accept(self, session_id: str, capabilities: list) -> dict:
        s = self._sessions.get(session_id)
        if not s or s["state"] != "hello_sent":
            raise ValueError(f"session not awaiting handshake: {session_id!r}")
        ack = Envelope.make(s["peer"], "self", _HELLO_ACK, {"capabilities": capabilities})
        s["state"] = "established"
        s["peer_caps"] = list(capabilities or [])
        return {"session": session_id, "state": "established", "envelope": ack.msg}

    def session(self, session_id: str) -> dict:
        return dict(self._sessions.get(session_id, {}))

    @entry_guard
    def run(self, task: dict) -> dict:
        action = task.get("action", "open")
        if action == "accept":
            return {"ok": True, "output": self.accept(task["session_id"], task.get("capabilities", []))}
        return {"ok": True, "output": self.open(task.get("session_id", ""), task.get("peer", ""), task.get("capabilities", []))}
