"""Fail-closed reference admission spine reconstructed for the BCT repository.

This is a new reference implementation, not a recovered copy of the missing
workspace source. It provides integrity/admission checks only. SHA-256 chaining
is tamper-evident relative to a trusted prior head; it is NOT a signature,
external timestamp, independent witness, or SB712 quorum.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import math
import os
from pathlib import Path
import threading
import time
import uuid
from typing import Any, Mapping


class SpineError(RuntimeError):
    """Base error for fail-closed spine operations."""


class LedgerIntegrityError(SpineError):
    """Raised when an existing ledger cannot be verified."""


@dataclass(frozen=True)
class AdmissionResult:
    admitted: bool
    status: str
    digest: str
    reason: str
    ledger_sequence: int | None = None
    quarantine_path: str | None = None


class MobiusGate:
    """Ordered VERIFY -> VALIDATE -> CERTIFY checks for a byte payload."""

    def __init__(self, *, max_bytes: int = 8 * 1024 * 1024):
        if not isinstance(max_bytes, int) or isinstance(max_bytes, bool) or max_bytes < 1:
            raise ValueError("max_bytes must be a positive integer")
        self.max_bytes = max_bytes

    def evaluate(self, payload: bytes, metadata: Mapping[str, Any] | None) -> tuple[bool, str, str]:
        if not isinstance(payload, bytes):
            return False, "VERIFY_FAILED", "payload must be bytes"
        digest = hashlib.sha256(payload).hexdigest()
        # VERIFY: recompute digest before considering metadata.
        if len(payload) > self.max_bytes:
            return False, "VERIFY_FAILED", "payload exceeds configured byte limit"
        # VALIDATE: metadata must be a mapping with required provenance.
        if not isinstance(metadata, Mapping):
            return False, "VALIDATE_FAILED", "metadata must be a mapping"
        source = metadata.get("source")
        created_at = metadata.get("created_at")
        if not isinstance(source, str) or not source.strip():
            return False, "VALIDATE_FAILED", "metadata.source is required"
        if not isinstance(created_at, (int, float)) or isinstance(created_at, bool):
            return False, "VALIDATE_FAILED", "metadata.created_at must be a Unix timestamp"
        if not math.isfinite(created_at) or created_at <= 0:
            return False, "VALIDATE_FAILED", "metadata.created_at must be finite and positive"
        # CERTIFY: require an explicit approval record. Its identity is not authenticated here.
        approval = metadata.get("approval")
        if not isinstance(approval, str) or not approval.strip():
            return False, "CERTIFY_FAILED", "explicit approval record is required"
        return True, "ADMITTED", "all admission gates passed"


class QuantumSilenceMeshSpine:
    """Append-only local hash-chain ledger with fail-closed admission.

    The class never deletes or silently repairs ledger history. A malformed or
    altered ledger blocks further admission until an operator investigates.
    Synchronization is thread-safe within one process; cross-process writers must
    be serialized by the host application. No independent quorum is claimed.
    """

    GENESIS = "0" * 64

    def __init__(self, ledger_path: str | os.PathLike[str], quarantine_dir: str | os.PathLike[str], *, max_bytes: int = 8 * 1024 * 1024):
        self.ledger_path = Path(ledger_path)
        self.quarantine_dir = Path(quarantine_dir)
        self.gate = MobiusGate(max_bytes=max_bytes)
        self._lock = threading.RLock()
        self.ledger_path.parent.mkdir(parents=True, exist_ok=True)
        self.quarantine_dir.mkdir(parents=True, exist_ok=True)
        if self.ledger_path.is_symlink() or self.quarantine_dir.is_symlink():
            raise SpineError("symlink paths are not permitted")
        if not self.ledger_path.exists():
            fd = os.open(self.ledger_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            os.close(fd)

    @staticmethod
    def _write_all(fd: int, data: bytes) -> None:
        view = memoryview(data)
        while view:
            written = os.write(fd, view)
            if written <= 0:
                raise SpineError("short write; operation not committed")
            view = view[written:]

    @staticmethod
    def _canonical(record: Mapping[str, Any]) -> bytes:
        return json.dumps(record, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")

    def verify_ledger(self) -> tuple[bool, int, str]:
        with self._lock:
            previous = self.GENESIS
            sequence = 0
            try:
                raw = self.ledger_path.read_bytes()
            except OSError as exc:
                raise LedgerIntegrityError(f"cannot read ledger: {exc}") from exc
            for line_number, line in enumerate(raw.splitlines(), 1):
                try:
                    record = json.loads(line)
                    supplied_hash = record.pop("record_hash")
                    if record.get("sequence") != sequence + 1 or record.get("previous_hash") != previous:
                        return False, sequence, "sequence or predecessor mismatch at line " + str(line_number)
                    actual_hash = hashlib.sha256(self._canonical(record)).hexdigest()
                    if supplied_hash != actual_hash:
                        return False, sequence, "record hash mismatch at line " + str(line_number)
                    previous = supplied_hash
                    sequence += 1
                except (ValueError, TypeError, KeyError, AttributeError):
                    return False, sequence, "malformed ledger record at line " + str(line_number)
            return True, sequence, previous

    def _append(self, event: Mapping[str, Any]) -> int:
        ok, sequence, head = self.verify_ledger()
        if not ok:
            raise LedgerIntegrityError("ledger verification failed: " + head)
        record = {"sequence": sequence + 1, "previous_hash": head, **dict(event)}
        record_hash = hashlib.sha256(self._canonical(record)).hexdigest()
        record["record_hash"] = record_hash
        encoded = self._canonical(record) + b"\n"
        flags = os.O_WRONLY | os.O_APPEND
        if hasattr(os, "O_NOFOLLOW"):
            flags |= os.O_NOFOLLOW
        fd = os.open(self.ledger_path, flags)
        try:
            self._write_all(fd, encoded)
            os.fsync(fd)
        finally:
            os.close(fd)
        return sequence + 1

    def admit(self, payload: bytes, metadata: Mapping[str, Any] | None) -> AdmissionResult:
        with self._lock:
            ok, _, head_or_reason = self.verify_ledger()
            if not ok:
                raise LedgerIntegrityError("ledger verification failed: " + head_or_reason)
            passed, status, reason = self.gate.evaluate(payload, metadata)
            digest = hashlib.sha256(payload).hexdigest() if isinstance(payload, bytes) else ""
            if not passed:
                name = f"{int(time.time() * 1000)}-{uuid.uuid4().hex}-{digest or 'invalid'}.quarantine"
                target = self.quarantine_dir / name
                # Exclusive create prevents overwriting prior evidence.
                fd = os.open(target, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
                try:
                    if isinstance(payload, bytes):
                        self._write_all(fd, payload)
                    os.fsync(fd)
                finally:
                    os.close(fd)
                seq = self._append({"event": "QUARANTINED", "digest": digest, "status": status, "reason": reason})
                return AdmissionResult(False, status, digest, reason, seq, str(target))
            seq = self._append({"event": "ADMITTED", "digest": digest, "source": str(metadata["source"]), "approval": str(metadata["approval"])})
            return AdmissionResult(True, "ADMITTED", digest, reason, seq, None)


# Explicit descriptive alias for callers that prefer the shorter name.
SovereignQuantumImmuneSpine = QuantumSilenceMeshSpine
