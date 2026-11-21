"""BCT Silence Mesh and Liquid Nodes.

Single-process reference implementation. It is not a network transport, kernel
firewall, distributed consensus service, or independently trusted security boundary.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import math
import secrets
import threading
import time
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


class SilenceMeshError(ValueError):
    """Invalid topology, message, or policy configuration."""


def _finite(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False).encode("utf-8")


def _check_payload_budget(value: Any, limit: int, *, max_depth: int = 32, max_items: int = 10000) -> None:
    """Reject oversized/non-JSON payloads before allocating canonical JSON bytes.

    The estimate is deliberately conservative: Unicode strings are budgeted at
    six output bytes per code point, covering JSON escaping. This is a local
    reference-engine guard, not a network parser or complete DoS boundary.
    """
    if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
        raise SilenceMeshError("payload limit must be a positive integer")
    seen: set[int] = set()
    remaining = [limit]
    items = [0]

    def charge(amount: int) -> None:
        remaining[0] -= amount
        if remaining[0] < 0:
            raise SilenceMeshError("payload_too_large")

    def visit(item: Any, depth: int) -> None:
        items[0] += 1
        if items[0] > max_items:
            raise SilenceMeshError("payload_too_complex")
        if depth > max_depth:
            raise SilenceMeshError("payload_too_deep")
        if item is None:
            charge(4)
        elif isinstance(item, bool):
            charge(5 if item else 4)
        elif isinstance(item, int):
            charge(max(1, (item.bit_length() * 30103) // 100000 + 1))
        elif isinstance(item, float):
            if not math.isfinite(item):
                raise SilenceMeshError("payload contains a non-finite number")
            charge(32)
        elif isinstance(item, str):
            charge(len(item) * 6 + 2)
        elif isinstance(item, list):
            ident = id(item)
            if ident in seen:
                raise SilenceMeshError("payload contains a cycle")
            seen.add(ident)
            charge(2 + max(0, len(item) - 1))
            for child in item:
                visit(child, depth + 1)
            seen.remove(ident)
        elif isinstance(item, dict):
            ident = id(item)
            if ident in seen:
                raise SilenceMeshError("payload contains a cycle")
            seen.add(ident)
            charge(2 + max(0, len(item) - 1))
            for key, child in item.items():
                if not isinstance(key, str):
                    raise SilenceMeshError("payload object keys must be strings")
                charge(len(key) * 6 + 3)
                visit(child, depth + 1)
            seen.remove(ident)
        else:
            raise SilenceMeshError("payload contains a non-JSON value")

    visit(value, 0)


class Ledger:
    """Thread-safe hash chain with optional append+fsync JSONL persistence.

    A hash chain detects edits relative to a trusted head. It cannot stop an
    administrator from rewriting the complete file and replacing the head.
    """

    GENESIS = "0" * 64

    def __init__(self, path: str | Path | None = None):
        self.path = Path(path) if path is not None else None
        self.entries: list[dict[str, Any]] = []
        self._lock = threading.RLock()
        if self.path is not None:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            if self.path.exists():
                self._load()

    @staticmethod
    def _hash(body: dict[str, Any]) -> str:
        return hashlib.sha256(_canonical(body)).hexdigest()

    def _load(self) -> None:
        assert self.path is not None
        previous = self.GENESIS
        loaded: list[dict[str, Any]] = []
        with self.path.open("r", encoding="utf-8") as stream:
            for expected, line in enumerate(stream):
                if not line.strip():
                    raise SilenceMeshError("blank record in evidence ledger")
                row = json.loads(line)
                if not isinstance(row, dict) or set(row) != {"i", "kind", "data", "prev", "hash"}:
                    raise SilenceMeshError("invalid evidence record schema")
                body = {k: row[k] for k in ("i", "kind", "data", "prev")}
                if row["i"] != expected or row["prev"] != previous or row["hash"] != self._hash(body):
                    raise SilenceMeshError("evidence ledger integrity failure")
                previous = row["hash"]
                loaded.append(row)
        self.entries = loaded

    def head(self) -> str:
        with self._lock:
            return self.entries[-1]["hash"] if self.entries else self.GENESIS

    def append(self, kind: str, data: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(kind, str) or not kind or not isinstance(data, dict):
            raise SilenceMeshError("ledger kind and data must be non-empty string and dict")
        with self._lock:
            safe_data = json.loads(_canonical(data).decode("utf-8"))
            body = {"i": len(self.entries), "kind": kind, "data": safe_data, "prev": self.head()}
            row = {**body, "hash": self._hash(body)}
            if self.path is not None:
                line = _canonical(row) + b"\n"
                with self.path.open("ab") as stream:
                    stream.write(line)
                    stream.flush()
                    import os
                    os.fsync(stream.fileno())
            self.entries.append(row)
            return row

    def verify(self) -> bool:
        with self._lock:
            previous = self.GENESIS
            try:
                for i, row in enumerate(self.entries):
                    if not isinstance(row, dict) or set(row) != {"i", "kind", "data", "prev", "hash"}:
                        return False
                    body = {k: row[k] for k in ("i", "kind", "data", "prev")}
                    expected = self._hash(body)
                    if row["i"] != i or row["prev"] != previous or not hmac.compare_digest(str(row["hash"]), expected):
                        return False
                    previous = row["hash"]
                return True
            except (KeyError, TypeError, ValueError, OverflowError):
                return False

    def of_kind(self, kind: str) -> list[dict[str, Any]]:
        with self._lock:
            return [row for row in self.entries if row.get("kind") == kind]


class Membrane:
    """One directed edge. Invalid traffic is silently dropped to the sender."""

    REQUIRED = {"src", "dst", "ts", "nonce", "payload", "mac"}

    def __init__(self, src: str, dst: str, key: bytes, ledger: Ledger,
                 max_age: float = 30.0, nonce_cache: int = 4096,
                 max_payload_bytes: int = 65536):
        if not src or not dst or src == dst or not isinstance(key, bytes) or len(key) < 16:
            raise SilenceMeshError("invalid membrane identity or key")
        if not _finite(max_age) or max_age <= 0:
            raise SilenceMeshError("max_age must be finite and positive")
        if isinstance(nonce_cache, bool) or not isinstance(nonce_cache, int) or nonce_cache < 1:
            raise SilenceMeshError("nonce_cache must be a positive integer")
        if isinstance(max_payload_bytes, bool) or not isinstance(max_payload_bytes, int) or max_payload_bytes < 1:
            raise SilenceMeshError("max_payload_bytes must be a positive integer")
        self.src, self.dst, self.key, self.ledger = src, dst, key, ledger
        self.max_age, self._cap = float(max_age), nonce_cache
        self.max_payload_bytes = max_payload_bytes
        self._seen: dict[str, float] = {}
        self._lock = threading.RLock()
        self.rejects = 0

    @staticmethod
    def _mac(key: bytes, env: dict[str, Any]) -> str:
        body = {k: env[k] for k in ("src", "dst", "ts", "nonce", "payload")}
        return hmac.new(key, _canonical(body), hashlib.sha256).hexdigest()

    def seal(self, payload: dict, now: float | None = None, nonce: str | None = None,
             key: bytes | None = None) -> dict:
        if not isinstance(payload, dict):
            raise SilenceMeshError("payload must be a dictionary")
        _check_payload_budget(payload, self.max_payload_bytes)
        ts = time.time() if now is None else now
        if not _finite(ts):
            raise SilenceMeshError("timestamp must be finite")
        env = {"src": self.src, "dst": self.dst, "ts": ts,
               "nonce": nonce if nonce is not None else secrets.token_hex(16),
               "payload": payload}
        if not isinstance(env["nonce"], str) or not env["nonce"] or len(env["nonce"]) > 256:
            raise SilenceMeshError("nonce must be a non-empty string up to 256 characters")
        env["mac"] = self._mac(self.key if key is None else key, env)
        return env

    def _reject(self, reason: str):
        self.rejects += 1
        self.ledger.append("DROP", {"edge": [self.src, self.dst], "reason": reason})
        return None

    def admit(self, env: Any, now: float | None = None):
        current = time.time() if now is None else now
        with self._lock:
            try:
                if not _finite(current):
                    return self._reject("clock")
                if not isinstance(env, dict) or set(env) != self.REQUIRED:
                    return self._reject("schema")
                if env["src"] != self.src or env["dst"] != self.dst:
                    return self._reject("route")
                if not _finite(env["ts"]):
                    return self._reject("timestamp")
                if abs(current - env["ts"]) > self.max_age:
                    return self._reject("stale")
                nonce = env["nonce"]
                if not isinstance(nonce, str) or not nonce or len(nonce) > 256:
                    return self._reject("nonce")
                if not isinstance(env["payload"], dict):
                    return self._reject("payload")
                try:
                    _check_payload_budget(env["payload"], self.max_payload_bytes)
                except SilenceMeshError as exc:
                    return self._reject(str(exc))
                mac = env["mac"]
                if not isinstance(mac, str) or len(mac) != 64:
                    return self._reject("mac")
                expected = self._mac(self.key, env)
                if not hmac.compare_digest(mac, expected):
                    return self._reject("mac")
                # Expire only entries outside the acceptance window. If capacity
                # is exhausted, fail closed instead of evicting replay evidence.
                cutoff = current - self.max_age
                expired = [n for n, ts in self._seen.items() if ts < cutoff]
                for old in expired:
                    del self._seen[old]
                if nonce in self._seen:
                    return self._reject("replay")
                if len(self._seen) >= self._cap:
                    return self._reject("replay_cache_full")
                self._seen[nonce] = float(env["ts"])
                # Detach accepted content from caller-owned mutable objects.
                return json.loads(_canonical(env["payload"]).decode("utf-8"))
            except (KeyError, TypeError, ValueError, OverflowError):
                return self._reject("malformed")


@dataclass
class LiquidNode:
    id: str
    capacity: float = 100.0
    level: float = 0.0
    state: str = "ACTIVE"
    inbox: list = field(default_factory=list)

    def __post_init__(self):
        if not isinstance(self.id, str) or not self.id:
            raise SilenceMeshError("node id must be a non-empty string")
        if not _finite(self.capacity) or self.capacity <= 0:
            raise SilenceMeshError("node capacity must be finite and positive")
        if not _finite(self.level) or self.level < 0 or self.level > self.capacity:
            raise SilenceMeshError("node level must be between zero and capacity")
        if not isinstance(self.state, str) or self.state not in {"ACTIVE", "ISOLATED"}:
            raise SilenceMeshError("invalid node state")

    @property
    def fill(self) -> float:
        return self.level / self.capacity

    def room(self) -> float:
        return max(0.0, self.capacity - self.level)


class SilenceMesh:
    def __init__(self, reject_threshold: int = 5, master: bytes | None = None,
                 quarantine_secs: float = 30.0, max_age: float = 30.0,
                 nonce_cache: int = 4096, ledger_path: str | Path | None = None,
                 max_inbox: int = 256, max_payload_bytes: int = 65536):
        if isinstance(reject_threshold, bool) or not isinstance(reject_threshold, int) or reject_threshold < 1:
            raise SilenceMeshError("reject_threshold must be a positive integer")
        if not _finite(quarantine_secs) or quarantine_secs <= 0:
            raise SilenceMeshError("quarantine_secs must be finite and positive")
        if not _finite(max_age) or max_age <= 0:
            raise SilenceMeshError("max_age must be finite and positive")
        if isinstance(nonce_cache, bool) or not isinstance(nonce_cache, int) or nonce_cache < 1:
            raise SilenceMeshError("nonce_cache must be a positive integer")
        if isinstance(max_inbox, bool) or not isinstance(max_inbox, int) or max_inbox < 1:
            raise SilenceMeshError("max_inbox must be a positive integer")
        if isinstance(max_payload_bytes, bool) or not isinstance(max_payload_bytes, int) or max_payload_bytes < 1:
            raise SilenceMeshError("max_payload_bytes must be a positive integer")
        if master is not None and (not isinstance(master, bytes) or len(master) < 32):
            raise SilenceMeshError("master key must contain at least 32 bytes")
        self.nodes: dict[str, LiquidNode] = {}
        self.adj: dict[str, set[str]] = {}
        self.membranes: dict[tuple[str, str], Membrane] = {}
        self.ledger = Ledger(ledger_path)
        self._master = master if master is not None else secrets.token_bytes(32)
        self.reject_threshold, self.quarantine_secs = reject_threshold, float(quarantine_secs)
        self.max_age, self.nonce_cache = float(max_age), nonce_cache
        self.max_inbox, self.max_payload_bytes = max_inbox, max_payload_bytes
        self._strikes: dict[tuple[str, str], int] = {}
        self._quar: dict[tuple[str, str], float] = {}
        self._quar_dropped: dict[tuple[str, str], int] = {}
        self.checkpoints: list[str] = []
        self._lock = threading.RLock()

    def _edge_key(self, src: str, dst: str) -> bytes:
        return hmac.new(self._master, f"bct-silence-mesh|{src}|{dst}".encode(), hashlib.sha256).digest()

    def add_node(self, node_id: str, capacity: float = 100.0, level: float = 0.0) -> LiquidNode:
        with self._lock:
            if node_id in self.nodes:
                raise SilenceMeshError("duplicate node")
            node = LiquidNode(node_id, capacity, level)
            self.nodes[node_id] = node
            self.adj[node_id] = set()
            self.ledger.append("NODE_ADD", {"id": node_id, "capacity": capacity, "level": level})
            return node

    def connect(self, a: str, b: str):
        with self._lock:
            if a not in self.nodes or b not in self.nodes or a == b:
                raise SilenceMeshError("connect requires two existing distinct nodes")
            if b in self.adj[a]:
                raise SilenceMeshError("edge already exists")
            for src, dst in ((a, b), (b, a)):
                self.membranes[(src, dst)] = Membrane(
                    src, dst, self._edge_key(src, dst), self.ledger,
                    self.max_age, self.nonce_cache, self.max_payload_bytes)
            self.adj[a].add(b)
            self.adj[b].add(a)
            self.ledger.append("EDGE_ADD", {"edge": sorted((a, b))})

    @classmethod
    def grid(cls, rows: int, cols: int, **kwargs) -> "SilenceMesh":
        if any(isinstance(x, bool) or not isinstance(x, int) or x < 1 for x in (rows, cols)):
            raise SilenceMeshError("grid dimensions must be positive integers")
        mesh = cls(**kwargs)
        for r in range(rows):
            for c in range(cols):
                mesh.add_node(f"n{r}_{c}")
        for r in range(rows):
            for c in range(cols):
                if c + 1 < cols:
                    mesh.connect(f"n{r}_{c}", f"n{r}_{c+1}")
                if r + 1 < rows:
                    mesh.connect(f"n{r}_{c}", f"n{r+1}_{c}")
        return mesh

    def _live(self, node_id: str) -> bool:
        return node_id in self.nodes and self.nodes[node_id].state == "ACTIVE"

    def _quarantined(self, edge: tuple[str, str], now: float) -> bool:
        until = self._quar.get(edge)
        if until is None:
            return False
        if now < until:
            return True
        dropped = self._quar_dropped.pop(edge, 0)
        del self._quar[edge]
        self._strikes[edge] = 0
        self.ledger.append("QUARANTINE_END", {"edge": list(edge), "dropped_silently": dropped})
        return False

    def _deliver(self, membrane: Membrane, envelope: Any, now: float | None = None) -> None:
        current = time.time() if now is None else now
        edge = (membrane.src, membrane.dst)
        with self._lock:
            if not _finite(current) or not self.ledger.verify():
                return
            if self._quarantined(edge, current):
                self._quar_dropped[edge] = self._quar_dropped.get(edge, 0) + 1
                return
            payload = membrane.admit(envelope, current)
            if payload is None:
                self._strikes[edge] = self._strikes.get(edge, 0) + 1
                if self._strikes[edge] >= self.reject_threshold:
                    self._quar[edge] = current + self.quarantine_secs
                    self._quar_dropped[edge] = 0
                    self.ledger.append("QUARANTINE", {
                        "edge": list(edge), "strikes": self._strikes[edge],
                        "secs": self.quarantine_secs})
                return
            if self._live(membrane.dst):
                inbox = self.nodes[membrane.dst].inbox
                if len(inbox) >= self.max_inbox:
                    self.ledger.append("DROP", {"edge": [membrane.src, membrane.dst], "reason": "inbox_full"})
                    return
                try:
                    payload_size = len(_canonical(payload))
                except (TypeError, ValueError, OverflowError):
                    self.ledger.append("DROP", {"edge": [membrane.src, membrane.dst], "reason": "payload_invalid"})
                    return
                if payload_size > self.max_payload_bytes:
                    self.ledger.append("DROP", {"edge": [membrane.src, membrane.dst], "reason": "payload_too_large"})
                    return
                inbox.append((membrane.src, payload))

    def send(self, src: str, dst: str, payload: dict, now: float | None = None) -> None:
        with self._lock:
            if not self.ledger.verify():
                return
            membrane = self.membranes.get((src, dst))
            if membrane is None or not (self._live(src) and self._live(dst)):
                self.ledger.append("DROP", {"edge": [src, dst], "reason": "no_edge_or_isolated"})
                return
            current = time.time() if now is None else now
            if not _finite(current):
                self.ledger.append("DROP", {"edge": [src, dst], "reason": "clock"})
                return
            if self._quarantined((src, dst), current):
                self._quar_dropped[(src, dst)] = self._quar_dropped.get((src, dst), 0) + 1
                return
            # The sender authenticates with the mesh's expected directional
            # key, not the membrane's mutable verifier key. A corrupted
            # membrane must reject traffic rather than self-authenticate it.
            envelope = membrane.seal(payload, current, key=self._edge_key(src, dst))
            self._deliver(membrane, envelope, current)

    def route(self, src: str, dst: str, now: float | None = None) -> list[str] | None:
        current = time.time() if now is None else now
        if not _finite(current):
            return None
        with self._lock:
            if not self.ledger.verify() or not (self._live(src) and self._live(dst)):
                return None
            previous = {src: None}
            queue = deque([src])
            while queue:
                node = queue.popleft()
                if node == dst:
                    path = []
                    while node is not None:
                        path.append(node)
                        node = previous[node]
                    return path[::-1]
                for peer in sorted(self.adj[node]):
                    edge = (node, peer)
                    if peer not in previous and self._live(peer) and not self._quarantined(edge, current):
                        previous[peer] = node
                        queue.append(peer)
            return None

    def _state_valid(self) -> bool:
        return all(
            _finite(node.capacity) and node.capacity > 0
            and _finite(node.level) and 0 <= node.level <= node.capacity
            and isinstance(node.state, str) and node.state in {"ACTIVE", "ISOLATED"}
            for node in self.nodes.values()
        )

    def total(self) -> float:
        with self._lock:
            return sum(node.level for node in self.nodes.values())

    def _transfer(self, src: LiquidNode, dst: LiquidNode, amount: float,
                  now: float) -> bool:
        if amount <= 1e-12:
            return False
        edge = (src.id, dst.id)
        membrane = self.membranes[edge]
        if self._quarantined(edge, now):
            return False
        # Sign with the mesh's expected directional key, not the mutable
        # membrane verifier key. A damaged membrane therefore blocks transfer.
        envelope = membrane.seal({"op": "FLOW", "amount": amount}, now,
                                 key=self._edge_key(src.id, dst.id))
        accepted = membrane.admit(envelope, now)
        if accepted is None or accepted.get("op") != "FLOW":
            return False
        if amount > src.level + 1e-9 or amount > dst.room() + 1e-9:
            return False
        src.level -= amount
        dst.level += amount
        return True

    def flow_step(self, alpha: float = 0.25, now: float | None = None) -> float:
        if not _finite(alpha) or not 0 < alpha <= 0.5:
            raise SilenceMeshError("alpha must be finite and in (0, 0.5]")
        current = time.time() if now is None else now
        if not _finite(current):
            raise SilenceMeshError("now must be finite")
        moved = 0.0
        with self._lock:
            if not self.ledger.verify() or not self._state_valid():
                return 0.0
            # Expire quarantine timers even when the affected edge currently
            # carries no load; recovery must not depend on traffic.
            for edge in list(self._quar):
                self._quarantined(edge, current)
            transfers = 0
            for a in sorted(self.nodes):
                for b in sorted(self.adj[a]):
                    if a >= b or not (self._live(a) and self._live(b)):
                        continue
                    na, nb = self.nodes[a], self.nodes[b]
                    high, low = (na, nb) if na.fill > nb.fill else (nb, na)
                    amount = min(alpha * (high.fill - low.fill) *
                                 min(high.capacity, low.capacity),
                                 high.level, low.room())
                    if self._transfer(high, low, amount, current):
                        moved += amount
                        transfers += 1
            if moved > 0:
                self.ledger.append("FLOW_STEP", {"transfers": transfers, "volume": moved})
            return moved

    def settle(self, max_steps: int = 500, eps: float = 1e-6) -> int:
        if isinstance(max_steps, bool) or not isinstance(max_steps, int) or max_steps < 1:
            raise SilenceMeshError("max_steps must be a positive integer")
        if not _finite(eps) or eps <= 0:
            raise SilenceMeshError("eps must be finite and positive")
        for step in range(1, max_steps + 1):
            if self.flow_step() < eps:
                return step
        return max_steps

    def isolate(self, node_id: str, reason: str = "manual") -> None:
        with self._lock:
            if not self.ledger.verify() or not self._state_valid():
                raise RuntimeError("evidence or liquid state invalid; isolation mutation blocked")
            if node_id not in self.nodes:
                raise SilenceMeshError("unknown node")
            node = self.nodes[node_id]
            if node.state == "ISOLATED":
                return
            before = self.total()
            node.state = "ISOLATED"
            self.ledger.append("ISOLATE", {"id": node_id, "reason": str(reason)[:256]})
            # Maintenance evacuation is an internal state transition, not an
            # untrusted network message. It preserves total volume and bounds.
            for peer_id in sorted(self.adj[node_id], key=lambda p: self.nodes[p].fill):
                if node.level <= 1e-12:
                    break
                peer = self.nodes[peer_id]
                if self._live(peer_id):
                    amount = min(node.level, peer.room())
                    # Evacuation is an authorized maintenance transfer, but it
                    # still crosses the directed membrane and honors quarantine.
                    self._transfer(node, peer, amount, time.time())
            stranded = node.level
            if stranded > 1e-12:
                self.ledger.append("STRANDED", {"id": node_id, "level": stranded})
            conserved = abs(self.total() - before) <= 1e-9
            self.ledger.append("HEAL_VERIFY", {
                "id": node_id, "conserved": conserved,
                "stranded": stranded, "ledger_valid": self.ledger.verify()})
            if not conserved:
                raise RuntimeError("liquid conservation invariant failed during isolation")
            self.checkpoints.append(self.ledger.head())

    def rejoin(self, node_id: str) -> None:
        with self._lock:
            if not self.ledger.verify() or not self._state_valid():
                raise RuntimeError("evidence or liquid state invalid; rejoin mutation blocked")
            if node_id not in self.nodes:
                raise SilenceMeshError("unknown node")
            node = self.nodes[node_id]
            if node.state == "ACTIVE":
                return
            node.state = "ACTIVE"
            for edge in list(self._strikes):
                if node_id in edge:
                    self._strikes[edge] = 0
            self.ledger.append("REJOIN", {"id": node_id})

    def assert_invariants(self, expected_total: float | None = None) -> bool:
        with self._lock:
            for node in self.nodes.values():
                if (not _finite(node.capacity) or node.capacity <= 0
                        or not _finite(node.level) or node.level < -1e-9
                        or node.level > node.capacity + 1e-9
                        or not isinstance(node.state, str)
                        or node.state not in {"ACTIVE", "ISOLATED"}):
                    return False
            if expected_total is not None and abs(self.total() - expected_total) > 1e-6:
                return False
            return self.ledger.verify()
