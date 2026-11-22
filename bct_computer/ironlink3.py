"""IronLink 3 in-process governed message boundary.

This is an authenticated local API primitive, NOT a network transport or IPC
security boundary. Use OS-authenticated IPC before crossing process boundaries.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import threading
from collections import OrderedDict
from typing import Any, Callable


class IronLinkError(RuntimeError):
    pass


def _canonical(value: dict[str, Any]) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")


class IronLink3:
    def __init__(self, *, signing_key: bytes, handlers: dict[str, Callable[[dict[str, Any]], Any]], allowed_sources: dict[str, set[str]], max_seen_messages: int = 10000):
        if len(signing_key) < 32:
            raise ValueError("IronLink 3 signing key must be at least 32 bytes")
        if not handlers or any(not name or not callable(fn) for name, fn in handlers.items()):
            raise ValueError("explicit callable handlers are required")
        if not allowed_sources or any(not source or not actions for source, actions in allowed_sources.items()):
            raise ValueError("explicit source/action allowlist is required")
        if isinstance(max_seen_messages, bool) or not isinstance(max_seen_messages, int) or max_seen_messages < 1:
            raise ValueError("max_seen_messages must be a positive integer")
        self._key = bytes(signing_key)
        self._handlers = dict(handlers)
        self._allowed_sources = {source: set(actions) for source, actions in allowed_sources.items()}
        self._max_seen_messages = max_seen_messages
        self._seen: OrderedDict[str, None] = OrderedDict()
        self._sequence = 0
        self._lock = threading.RLock()

    def sign(self, *, message_id: str, source: str, action: str, payload: dict[str, Any]) -> dict[str, Any]:
        if (not all(isinstance(x, str) and x for x in (message_id, source, action))
                or any(len(x.encode("utf-8")) > 256 for x in (message_id, source, action))):
            raise ValueError("message_id, source, and action must be non-empty strings of at most 256 UTF-8 bytes")
        if action not in self._handlers or action not in self._allowed_sources.get(source, set()) or not isinstance(payload, dict):
            raise IronLinkError("source/action not authorized or payload is not an object")
        try:
            # Detach caller-owned nested objects and reject non-JSON payloads before signing.
            safe_payload = json.loads(_canonical(payload).decode("utf-8"))
            body = {"version": 1, "message_id": message_id, "source": source, "action": action, "payload": safe_payload}
            mac = hmac.new(self._key, b"JGA-IRONLINK3\x00" + _canonical(body), hashlib.sha256).hexdigest()
        except (TypeError, ValueError) as exc:
            raise ValueError("payload must be finite, canonical JSON data") from exc
        return {**body, "mac": mac}

    def dispatch(self, envelope: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            if not isinstance(envelope, dict):
                raise IronLinkError("invalid envelope")
            required = {"version", "message_id", "source", "action", "payload", "mac"}
            if set(envelope) != required:
                raise IronLinkError("invalid envelope fields")
            body = {k: envelope[k] for k in ("version", "message_id", "source", "action", "payload")}
            if body["version"] != 1 or not all(isinstance(body[k], str) and body[k] for k in ("message_id", "source", "action")):
                raise IronLinkError("invalid envelope schema")
            if body["action"] not in self._handlers or body["action"] not in self._allowed_sources.get(body["source"], set()) or not isinstance(body["payload"], dict):
                raise IronLinkError("source/action not authorized")
            try:
                # Snapshot the payload before authentication and handler dispatch so
                # caller mutation cannot race the verification boundary.
                payload_bytes = _canonical(body["payload"])
                body["payload"] = json.loads(payload_bytes.decode("utf-8"))
                expected = hmac.new(self._key, b"JGA-IRONLINK3\x00" + _canonical(body), hashlib.sha256).hexdigest()
            except (TypeError, ValueError) as exc:
                raise IronLinkError("payload is not canonical JSON data") from exc
            supplied = envelope.get("mac")
            if not isinstance(supplied, str) or not hmac.compare_digest(supplied, expected):
                raise IronLinkError("message authentication failed")
            if body["message_id"] in self._seen:
                raise IronLinkError("replay detected")
            if len(self._seen) >= self._max_seen_messages:
                raise IronLinkError("in-process replay window is full; refusing new messages rather than evicting replay history")
            result = self._handlers[body["action"]](body["payload"])
            self._seen[body["message_id"]] = None
            self._sequence += 1
            return {"accepted": True, "sequence": self._sequence, "message_id": body["message_id"], "result": result}
