from __future__ import annotations
import copy, hashlib, json, os, shutil, tempfile, stat, threading
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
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

class HashChainLedger:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.lock_path = self.path.with_name(self.path.name + ".lock")
        if self.path.is_symlink() or self.lock_path.is_symlink():
            raise ValueError("Ledger and lock paths cannot be symlinks")
        self._thread_lock = threading.RLock()

    @contextmanager
    def _file_lock(self):
        if self.lock_path.is_symlink(): raise ValueError("Ledger lock path cannot be a symlink")
        flags = os.O_CREAT | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0)
        fd = os.open(self.lock_path, flags, 0o600)
        try:
            if not stat.S_ISREG(os.fstat(fd).st_mode):
                raise ValueError("Ledger lock must be a regular file")
            if os.name == "nt":
                import msvcrt
                if os.fstat(fd).st_size == 0:
                    os.write(fd, b"\0")
                os.lseek(fd, 0, os.SEEK_SET)
                msvcrt.locking(fd, msvcrt.LK_LOCK, 1)
                try:
                    yield
                finally:
                    os.lseek(fd, 0, os.SEEK_SET)
                    msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
            else:
                import fcntl
                fcntl.flock(fd, fcntl.LOCK_EX)
                try:
                    yield
                finally:
                    fcntl.flock(fd, fcntl.LOCK_UN)
        finally:
            os.close(fd)

    def _head(self) -> str:
        previous = "0" * 64
        if not self.path.exists(): return previous
        with self.path.open("r", encoding="utf-8") as f:
            for number, line in enumerate(f, 1):
                item = json.loads(line)
                if not isinstance(item, dict) or line != json.dumps(item, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n":
                    raise ValueError("Ledger record bytes are not canonical at line " + str(number))
                supplied = item.pop("record_hash", None)
                if item.get("previous_hash") != previous: raise ValueError("Ledger predecessor mismatch at line " + str(number))
                canonical = json.dumps(item, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
                actual = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
                if supplied != actual: raise ValueError("Ledger hash mismatch at line " + str(number))
                previous = actual
        return previous

    def append(self, event: str, details: dict[str, Any] | None = None) -> dict[str, Any]:
        with self._thread_lock, self._file_lock():
            created = not self.path.exists()
            item = {"timestamp_utc": utc_now(), "event": str(event), "details": details or {}, "previous_hash": self._head()}
            canonical = json.dumps(item, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
            item["record_hash"] = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
            with self.path.open("a", encoding="utf-8", newline="\n") as f:
                f.write(json.dumps(item, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n")
                f.flush(); os.fsync(f.fileno())
            if created and os.name == "posix":
                dfd = os.open(self.path.parent, os.O_RDONLY)
                try: os.fsync(dfd)
                finally: os.close(dfd)
            return item

    def verify(self) -> dict[str, Any]:
        with self._thread_lock, self._file_lock():
            head = self._head()
            count = sum(1 for line in self.path.open("r", encoding="utf-8") if line.strip()) if self.path.exists() else 0
            return {"valid": True, "records": count, "head": head}

    def read_records(self, limit: int = 100) -> list[dict[str, Any]]:
        if limit < 1: raise ValueError("limit must be positive")
        with self._thread_lock, self._file_lock():
            self._head()
            if not self.path.exists(): return []
            records = [json.loads(line) for line in self.path.open("r", encoding="utf-8") if line.strip()]
            return records[-limit:]

    def records_at(self, height: int) -> dict[str, Any]:
        """Return a verified, read-only ledger prefix at a 1-based record height.

        Height zero denotes the empty genesis state. The full local chain is
        verified before any historical view is returned; this detects a broken
        suffix rather than allowing a caller to hide later tampering by querying
        an earlier height. This implementation replays from genesis because this
        ledger has no independently authenticated anchor index yet.
        """
        if isinstance(height, bool) or not isinstance(height, int) or height < 0:
            raise ValueError("height must be a non-negative integer")
        with self._thread_lock, self._file_lock():
            current_head = self._head()
            records = [json.loads(line) for line in self.path.open("r", encoding="utf-8") if line.strip()] if self.path.exists() else []
            if height > len(records):
                raise ValueError("requested height exceeds the verified ledger height")
            prefix = records[:height]
            prefix_head = prefix[-1]["record_hash"] if prefix else "0" * 64
            return {
                "height": height,
                "head": prefix_head,
                "current_height": len(records),
                "current_head": current_head,
                "records": copy.deepcopy(prefix),
                "read_only": True,
                "replay_origin": "genesis",
                "anchor_status": "NOT_CONFIGURED",
            }

    def state_at(self, height: int, reducer, initial_state: Any) -> dict[str, Any]:
        """Reconstruct application state at height using a caller-supplied reducer.

        The reducer must be deterministic and side-effect-free. No generic state
        semantics are inferred from arbitrary ledger event names. The returned
        state is detached from the caller's initial object and ledger records.
        """
        if not callable(reducer):
            raise TypeError("reducer must be callable")
        view = self.records_at(height)
        state = copy.deepcopy(initial_state)
        for record in view["records"]:
            state = reducer(state, copy.deepcopy(record))
        view.pop("records")
        view["state"] = state
        view["state_reconstruction"] = "CALLER_REDUCER"
        return view

class IntegrityStore:
    """Explicitly enrolled directory monitor. Scans never alter source files."""
    def __init__(self, root: Path, state_dir: Path):
        self.root = Path(root).resolve(); self.state = Path(state_dir).resolve()
        if self.root == self.state or self.root in self.state.parents or self.state in self.root.parents:
            raise ValueError("Managed root and state directory must be separate, non-nested paths")
        self.manifest_path = self.state / "manifest.json"; self.quarantine = self.state / "quarantine"; self.snapshots = self.state / "snapshots"
        self.ledger = HashChainLedger(self.state / "evidence.jsonl")
    def _files(self):
        if not self.root.is_dir(): raise FileNotFoundError(str(self.root))
        for p in sorted(self.root.rglob("*")):
            if not p.is_symlink() and p.is_file(): yield p
    def build_manifest(self):
        return {"schema": 1, "created_at": utc_now(), "root_label": self.root.name, "files": {p.relative_to(self.root).as_posix(): sha256_file(p) for p in self._files()}}
    def enroll(self):
        m = self.build_manifest(); data = json.dumps(m, sort_keys=True, indent=2).encode("utf-8"); atomic_write(self.manifest_path, data)
        self.ledger.append("BASELINE_ENROLLED", {"files": len(m["files"]), "manifest_sha256": hashlib.sha256(data).hexdigest()}); return m
    def scan(self):
        if not self.manifest_path.is_file(): raise FileNotFoundError("Run enroll() before scan()")
        raw = self.manifest_path.read_bytes()
        enrolled = [r for r in self.ledger.read_records(limit=10**9) if r.get("event") == "BASELINE_ENROLLED"]
        if not enrolled or enrolled[-1].get("details", {}).get("manifest_sha256") != hashlib.sha256(raw).hexdigest():
            # The manifest must be the one the verified ledger recorded at enroll(); an edited
            # manifest would otherwise turn tampered files into OK results.
            self.ledger.append("INTEGRITY_SCAN_REFUSED", {"reason": "manifest does not match ledger-recorded baseline"})
            raise ValueError("Manifest does not match the ledger-recorded baseline; refusing to scan")
        expected = json.loads(raw.decode("utf-8"))["files"]
        actual = {p.relative_to(self.root).as_posix(): p for p in self._files()}; results=[]
        for rel in sorted(set(expected) | set(actual)):
            if rel not in expected: status, old, new = "UNEXPECTED", None, sha256_file(actual[rel])
            elif rel not in actual: status, old, new = "MISSING", expected[rel], None
            else:
                old, new = expected[rel], sha256_file(actual[rel]); status = "OK" if old == new else "CHANGED"
            results.append({"path": rel, "status": status, "expected_sha256": old, "actual_sha256": new})
        self.ledger.append("INTEGRITY_SCAN", {"findings": len(results), "issues": sum(x["status"] != "OK" for x in results)})
        return results
    def quarantine_copy(self, relative_path: str) -> Path:
        source = (self.root / relative_path).resolve()
        if self.root not in source.parents or source.is_symlink() or not source.is_file(): raise ValueError("Path must be a regular file inside enrolled root")
        digest = sha256_file(source); target = self.quarantine / (digest[:16] + "-" + source.name + ".evidence"); target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists(): shutil.copy2(source, target)
        if sha256_file(target) != digest: raise IOError("Quarantine copy hash mismatch")
        self.ledger.append("QUARANTINE_COPY_VERIFIED", {"path": relative_path, "sha256": digest, "evidence": target.name}); return target
    def snapshot(self) -> Path:
        m = self.build_manifest(); generation = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ"); dest = self.snapshots / generation; dest.mkdir(parents=True, exist_ok=False)
        for rel, digest in m["files"].items():
            src = self.root / rel; out = dest / rel; out.parent.mkdir(parents=True, exist_ok=True); shutil.copy2(src, out)
            if sha256_file(out) != digest: raise IOError("Snapshot verification failed: " + rel)
        payload = json.dumps(m, sort_keys=True, indent=2).encode("utf-8"); atomic_write(dest / "manifest.json", payload)
        self.ledger.append("SNAPSHOT_CREATED", {"generation": generation, "files": len(m["files"]) }); return dest
    def restore_file(self, snapshot_dir: Path, relative_path: str, *, approved: bool = False):
        if not approved: raise PermissionError("Restore requires explicit operator approval")
        snap = Path(snapshot_dir).resolve(); manifest = json.loads((snap / "manifest.json").read_text(encoding="utf-8")); expected = manifest["files"].get(relative_path)
        if not expected: raise ValueError("File absent from snapshot manifest")
        source = (snap / relative_path).resolve()
        if snap not in source.parents or not source.is_file() or sha256_file(source) != expected: raise ValueError("Recovery source failed path or hash verification")
        target = (self.root / relative_path).resolve()
        if self.root not in target.parents: raise ValueError("Restore target escapes enrolled root")
        if target.exists(): self.quarantine_copy(relative_path)
        atomic_write(target, source.read_bytes())
        if sha256_file(target) != expected: raise IOError("Restored file failed post-write verification")
        self.ledger.append("RESTORE_VERIFIED", {"path": relative_path, "sha256": expected, "snapshot": snap.name})
