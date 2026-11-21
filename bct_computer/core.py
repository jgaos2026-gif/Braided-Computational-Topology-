from __future__ import annotations
import hashlib, hmac, json, os, secrets, shutil, tempfile, threading
from datetime import datetime, timezone
from contextlib import contextmanager
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Any

def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")

def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()

def atomic_write(path: Path, data: bytes) -> None:
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(prefix="." + path.name + ".", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data); f.flush(); os.fsync(f.fileno())
        os.replace(temp, path)
    except Exception:
        try: os.unlink(temp)
        except OSError: pass
        raise

def _canonical(data: Any) -> bytes:
    return json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")

_LEDGER_LOCKS: dict[str, threading.RLock] = {}
_LEDGER_LOCKS_GUARD = threading.Lock()

def _is_reparse_or_link(path: Path) -> bool:
    if path.is_symlink():
        return True
    try:
        attrs = getattr(path.lstat(), "st_file_attributes", 0)
        if attrs & getattr(__import__("stat"), "FILE_ATTRIBUTE_REPARSE_POINT", 0x400):
            return True
    except OSError:
        return True
    junction_check = getattr(os.path, "isjunction", None)
    return bool(junction_check(path)) if junction_check else False

def _relative_parts(value: str) -> tuple[str, ...]:
    if not isinstance(value, str) or not value or "\x00" in value:
        raise ValueError("A non-empty relative path is required")
    win = PureWindowsPath(value)
    posix = PurePosixPath(value.replace("\\", "/"))
    if win.is_absolute() or win.drive or posix.is_absolute() or any(p in ("", ".", "..") for p in posix.parts):
        raise ValueError("Path must be normalized and relative")
    return tuple(posix.parts)

class HashChainLedger:
    def __init__(self, path: Path):
        self.path = Path(path); self.path.parent.mkdir(parents=True, exist_ok=True)
        self.lock_path = self.path.with_name(self.path.name + ".lock")
    @contextmanager
    def _exclusive_lock(self):
        key = str(self.lock_path.resolve())
        with _LEDGER_LOCKS_GUARD:
            thread_lock = _LEDGER_LOCKS.setdefault(key, threading.RLock())
        with thread_lock:
            with self.lock_path.open("a+b") as lock_file:
                lock_file.seek(0, os.SEEK_END)
                if lock_file.tell() == 0:
                    lock_file.write(b"\x00"); lock_file.flush()
                lock_file.seek(0)
                if os.name == "nt":
                    import msvcrt
                    msvcrt.locking(lock_file.fileno(), msvcrt.LK_LOCK, 1)
                    try:
                        yield
                    finally:
                        lock_file.seek(0)
                        msvcrt.locking(lock_file.fileno(), msvcrt.LK_UNLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
                    try:
                        yield
                    finally:
                        fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)
    def _head(self) -> str:
        previous = "0" * 64
        if not self.path.exists(): return previous
        with self.path.open("r", encoding="utf-8") as f:
            for number, line in enumerate(f, 1):
                if not line.strip():
                    raise ValueError("Blank ledger record at line " + str(number))
                item = json.loads(line); supplied = item.pop("record_hash", None)
                if item.get("previous_hash") != previous: raise ValueError("Ledger predecessor mismatch at line " + str(number))
                canonical = json.dumps(item, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
                actual = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
                if supplied != actual: raise ValueError("Ledger hash mismatch at line " + str(number))
                previous = actual
        return previous
    def append(self, event: str, details: dict[str, Any] | None = None) -> dict[str, Any]:
        with self._exclusive_lock():
            item = {"timestamp_utc": utc_now(), "event": str(event), "details": details or {}, "previous_hash": self._head()}
            canonical = json.dumps(item, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
            item["record_hash"] = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
            with self.path.open("a", encoding="utf-8", newline="\n") as f:
                f.write(json.dumps(item, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n"); f.flush(); os.fsync(f.fileno())
            return item
    def verify(self) -> dict[str, Any]:
        with self._exclusive_lock():
            head = self._head()
            count = 0
            if self.path.exists():
                with self.path.open("r", encoding="utf-8") as stream:
                    count = sum(1 for line in stream if line.strip())
            return {"valid": True, "records": count, "head": head}

class IntegrityStore:
    """Explicitly enrolled directory monitor. Scans never alter source files."""
    def __init__(self, root: Path, state_dir: Path):
        self.root = Path(root).resolve(); self.state = Path(state_dir).resolve()
        if self.root == self.state or self.root in self.state.parents or self.state in self.root.parents:
            raise ValueError("Managed root and state directory must be separate, non-nested paths")
        self.manifest_path = self.state / "manifest.json"; self.quarantine = self.state / "quarantine"; self.snapshots = self.state / "snapshots"
        self.trust = self.state / "trust"; self.key_path = self.trust / "snapshot-hmac.key"
        self.ledger = HashChainLedger(self.state / "evidence.jsonl")
    def _files(self):
        if not self.root.is_dir(): raise FileNotFoundError(str(self.root))
        for base, dirs, files in os.walk(self.root, topdown=True, followlinks=False):
            base_path = Path(base)
            for name in list(dirs):
                p = base_path / name
                if _is_reparse_or_link(p): raise ValueError("Symlink or reparse point rejected: " + str(p))
            for name in files:
                p = base_path / name
                if _is_reparse_or_link(p): raise ValueError("Symlink or reparse point rejected: " + str(p))
                if not p.is_file(): raise ValueError("Non-regular file rejected: " + str(p))
                yield p
    def _safe_path(self, root: Path, relative_path: str) -> Path:
        parts = _relative_parts(relative_path); current = root
        for part in parts:
            current = current / part
            if current.exists() or current.is_symlink():
                if _is_reparse_or_link(current): raise ValueError("Symlink or reparse point rejected: " + str(current))
        resolved = current.resolve(strict=False)
        if resolved != root and root not in resolved.parents:
            raise ValueError("Path escapes its authorized root")
        return current
    def build_manifest(self):
        return {"schema": 1, "created_at": utc_now(), "root_label": self.root.name, "files": {p.relative_to(self.root).as_posix(): sha256_file(p) for p in self._files()}}
    def enroll(self, *, approved: bool = False, reason: str = ""):
        m = self.build_manifest()
        data = json.dumps(m, sort_keys=True, indent=2).encode("utf-8")
        if self.manifest_path.exists():
            if not approved or not reason.strip():
                raise PermissionError("Replacing an enrolled baseline requires explicit approval and a non-empty reason")
            previous = self.manifest_path.read_bytes()
            history = self.state / "baseline-history"
            history.mkdir(parents=True, exist_ok=True)
            previous_name = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ") + "-" + hashlib.sha256(previous).hexdigest()[:12] + ".json"
            atomic_write(history / previous_name, previous)
            atomic_write(self.manifest_path, data)
            self.ledger.append("BASELINE_REPLACED", {
                "previous_manifest_sha256": hashlib.sha256(previous).hexdigest(),
                "new_manifest_sha256": hashlib.sha256(data).hexdigest(),
                "history_file": previous_name,
                "reason": reason.strip(),
                "files": len(m["files"]),
            })
        else:
            atomic_write(self.manifest_path, data)
            self.ledger.append("BASELINE_ENROLLED", {"files": len(m["files"]), "manifest_sha256": hashlib.sha256(data).hexdigest()})
        return m
    def scan(self):
        if not self.manifest_path.is_file(): raise FileNotFoundError("Run enroll() before scan()")
        expected = json.loads(self.manifest_path.read_text(encoding="utf-8"))["files"]
        actual = {p.relative_to(self.root).as_posix(): p for p in self._files()}; results=[]
        for rel in sorted(set(expected) | set(actual)):
            if rel not in expected: status, old, new = "UNEXPECTED", None, sha256_file(actual[rel])
            elif rel not in actual: status, old, new = "MISSING", expected[rel], None
            else:
                old, new = expected[rel], sha256_file(actual[rel]); status = "OK" if old == new else "CHANGED"
            results.append({"path": rel, "status": status, "expected_sha256": old, "actual_sha256": new})
        self.ledger.append("INTEGRITY_SCAN", {"findings": len(results), "issues": sum(x["status"] != "OK" for x in results)})
        return results
    def _snapshot_key(self, create: bool = False) -> bytes:
        self.trust.mkdir(parents=True, exist_ok=True)
        if self.key_path.exists():
            if _is_reparse_or_link(self.key_path): raise ValueError("Snapshot trust key cannot be a symlink or reparse point")
            key = self.key_path.read_bytes()
            if len(key) != 32: raise ValueError("Snapshot trust key is invalid; refusing recovery")
            return key
        if not create: raise ValueError("Snapshot trust key is missing; refusing recovery")
        key = secrets.token_bytes(32)
        try:
            fd = os.open(str(self.key_path), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "wb") as stream:
                stream.write(key); stream.flush(); os.fsync(stream.fileno())
        except FileExistsError:
            key = self.key_path.read_bytes()
            if len(key) != 32: raise ValueError("Snapshot trust key is invalid; refusing recovery")
        return key
    def quarantine_copy(self, relative_path: str) -> Path:
        source = self._safe_path(self.root, relative_path)
        if not source.is_file(): raise ValueError("Path must be a regular file inside enrolled root")
        digest = sha256_file(source); target = self.quarantine / (digest[:16] + "-" + source.name + ".evidence"); target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists(): shutil.copy2(source, target)
        if sha256_file(target) != digest: raise IOError("Quarantine copy hash mismatch")
        self.ledger.append("QUARANTINE_COPY_VERIFIED", {"path": relative_path, "sha256": digest, "evidence": target.name}); return target
    def snapshot(self) -> Path:
        m = self.build_manifest()
        generation = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ") + "-" + secrets.token_hex(4)
        self.snapshots.mkdir(parents=True, exist_ok=True)
        staging = Path(tempfile.mkdtemp(prefix=".pending-", dir=str(self.snapshots)))
        destination = self.snapshots / generation
        try:
            for rel, digest in m["files"].items():
                src = self._safe_path(self.root, rel); out = self._safe_path(staging, rel)
                out.parent.mkdir(parents=True, exist_ok=True); shutil.copy2(src, out)
                if sha256_file(out) != digest or sha256_file(src) != digest:
                    raise IOError("Snapshot source/destination verification failed: " + rel)
            manifest_bytes = json.dumps(m, sort_keys=True, indent=2).encode("utf-8")
            atomic_write(staging / "manifest.json", manifest_bytes)
            atomic_write(staging / "COMPLETE", (hashlib.sha256(manifest_bytes).hexdigest() + "\n").encode("ascii"))
            os.replace(staging, destination)
            signature = hmac.new(self._snapshot_key(create=True), manifest_bytes, hashlib.sha256).hexdigest()
            attestation = {"schema": 1, "generation": generation, "manifest_sha256": hashlib.sha256(manifest_bytes).hexdigest(), "hmac_sha256": signature}
            atomic_write(self.trust / (generation + ".attestation.json"), json.dumps(attestation, sort_keys=True, indent=2).encode("utf-8"))
        except Exception:
            if staging.exists(): shutil.rmtree(staging, ignore_errors=True)
            raise
        self.ledger.append("SNAPSHOT_CREATED", {"generation": generation, "files": len(m["files"]), "manifest_sha256": hashlib.sha256(manifest_bytes).hexdigest()})
        return destination
    def restore_file(self, snapshot_dir: Path, relative_path: str, *, approved: bool = False):
        if not approved: raise PermissionError("Restore requires explicit operator approval")
        snap = Path(snapshot_dir)
        if _is_reparse_or_link(snap) or snap.resolve().parent != self.snapshots.resolve() or not snap.is_dir():
            raise ValueError("Recovery source must be a direct, regular snapshot generation")
        generation = snap.name
        manifest_path = snap / "manifest.json"
        marker_path = snap / "COMPLETE"
        if _is_reparse_or_link(manifest_path) or _is_reparse_or_link(marker_path):
            raise ValueError("Snapshot metadata cannot be a symlink or reparse point")
        manifest_bytes = manifest_path.read_bytes()
        marker = marker_path.read_text(encoding="ascii").strip()
        digest = hashlib.sha256(manifest_bytes).hexdigest()
        if not hmac.compare_digest(marker, digest): raise ValueError("Snapshot completion marker mismatch")
        attestation_path = self.trust / (generation + ".attestation.json")
        if _is_reparse_or_link(attestation_path): raise ValueError("Snapshot attestation cannot be a symlink or reparse point")
        if not attestation_path.is_file(): raise ValueError("Snapshot has no external trust attestation")
        attestation = json.loads(attestation_path.read_text(encoding="utf-8"))
        if attestation.get("generation") != generation or attestation.get("manifest_sha256") != digest:
            raise ValueError("Snapshot trust attestation does not match this generation")
        expected_sig = hmac.new(self._snapshot_key(create=False), manifest_bytes, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(str(attestation.get("hmac_sha256", "")), expected_sig):
            raise ValueError("Snapshot manifest authentication failed")
        manifest = json.loads(manifest_bytes.decode("utf-8"))
        expected = manifest.get("files", {}).get("/".join(_relative_parts(relative_path)))
        if not isinstance(expected, str) or len(expected) != 64: raise ValueError("File absent from snapshot manifest")
        source = self._safe_path(snap, relative_path)
        if not source.is_file() or sha256_file(source) != expected:
            raise ValueError("Recovery source failed path or hash verification")
        target = self._safe_path(self.root, relative_path)
        if target.exists():
            self.quarantine_copy(relative_path)
        data = source.read_bytes()
        if hashlib.sha256(data).hexdigest() != expected: raise ValueError("Recovery source changed during read")
        atomic_write(target, data)
        if sha256_file(target) != expected: raise IOError("Restored file failed post-write verification")
        self.ledger.append("RESTORE_VERIFIED", {"path": relative_path, "sha256": expected, "snapshot": generation})
