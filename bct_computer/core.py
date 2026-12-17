from __future__ import annotations
import copy, hashlib, json, os, shutil, tempfile, stat, threading
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")

def sha256_file(path: Path) -> str:
    path = Path(path)
    if path.is_symlink():
        raise ValueError("Hash source cannot be a symlink")
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise ValueError("Hash source must be a regular file")
        digest = hashlib.sha256()
        with os.fdopen(fd, "rb") as stream:
            fd = -1
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
        return digest.hexdigest()
    finally:
        if fd >= 0:
            os.close(fd)


def read_regular_bytes(path: Path) -> bytes:
    path = Path(path)
    if path.is_symlink():
        raise ValueError("Read source cannot be a symlink")
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise ValueError("Read source must be a regular file")
        with os.fdopen(fd, "rb") as stream:
            fd = -1
            return stream.read()
    finally:
        if fd >= 0:
            os.close(fd)

def atomic_write(path: Path, data: bytes) -> None:
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(prefix="." + path.name + ".", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data); f.flush(); os.fsync(f.fileno())
        os.replace(temp, path)
        if os.name == "posix":
            directory_fd = os.open(path.parent, os.O_RDONLY)
            try:
                os.fsync(directory_fd)
            finally:
                os.close(directory_fd)
    except Exception:
        try: os.unlink(temp)
        except OSError: pass
        raise

def atomic_copy(source: Path, target: Path) -> None:
    """Stream a regular source file into an atomically replaced destination."""
    source, target = Path(source), Path(target)
    if source.is_symlink():
        raise ValueError("Copy source cannot be a symlink")
    source_fd = os.open(source, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    fd = -1
    temp = None
    try:
        if not stat.S_ISREG(os.fstat(source_fd).st_mode):
            raise ValueError("Copy source must be a regular file")
        target.parent.mkdir(parents=True, exist_ok=True)
        fd, temp = tempfile.mkstemp(prefix="." + target.name + ".", suffix=".tmp", dir=str(target.parent))
        with os.fdopen(source_fd, "rb") as src:
            source_fd = -1
            with os.fdopen(fd, "wb") as dst:
                fd = -1
                shutil.copyfileobj(src, dst, length=1024 * 1024)
                dst.flush()
                os.fsync(dst.fileno())
        os.replace(temp, target)
        temp = None
        if os.name == "posix":
            directory_fd = os.open(target.parent, os.O_RDONLY)
            try:
                os.fsync(directory_fd)
            finally:
                os.close(directory_fd)
    except Exception:
        if temp is not None:
            try:
                os.unlink(temp)
            except OSError:
                pass
        raise
    finally:
        if source_fd >= 0:
            os.close(source_fd)
        if fd >= 0:
            os.close(fd)


class HashChainLedger:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        if os.name == "posix" and stat.S_IMODE(self.path.parent.stat().st_mode) & 0o077:
            raise PermissionError("Evidence ledger directory must be private (mode 0700)")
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
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode):
                raise ValueError("Ledger lock must be a regular file")
            if os.name == "posix" and stat.S_IMODE(info.st_mode) & 0o077:
                raise PermissionError("Ledger lock must be private (mode 0600)")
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

    @staticmethod
    def _open_regular(path: Path, flags: int, mode: int = 0o600) -> int:
        fd = os.open(path, flags | getattr(os, "O_NOFOLLOW", 0), mode)
        try:
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode):
                raise ValueError("Ledger path must be a regular file")
            if os.name == "posix" and stat.S_IMODE(info.st_mode) & 0o077:
                raise PermissionError("Ledger file must be private (mode 0600)")
            return fd
        except Exception:
            os.close(fd)
            raise

    def _read_text(self):
        if self.path.is_symlink():
            raise ValueError("Ledger path cannot be a symlink")
        fd = self._open_regular(self.path, os.O_RDONLY)
        return os.fdopen(fd, "r", encoding="utf-8")

    def _head(self) -> str:
        previous = "0" * 64
        if self.path.is_symlink():
            raise ValueError("Ledger path cannot be a symlink")
        if not self.path.exists(): return previous
        with self._read_text() as f:
            for number, line in enumerate(f, 1):
                item = json.loads(line); supplied = item.pop("record_hash", None)
                if item.get("previous_hash") != previous: raise ValueError("Ledger predecessor mismatch at line " + str(number))
                canonical = json.dumps(item, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
                actual = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
                if supplied != actual: raise ValueError("Ledger hash mismatch at line " + str(number))
                previous = actual
        return previous

    def append(self, event: str, details: dict[str, Any] | None = None) -> dict[str, Any]:
        if not isinstance(event, str) or not event.strip():
            raise ValueError("ledger event must be a non-empty string")
        if details is not None and not isinstance(details, dict):
            raise ValueError("ledger details must be an object")
        with self._thread_lock, self._file_lock():
            created = not self.path.exists()
            item = {"timestamp_utc": utc_now(), "event": str(event), "details": details or {}, "previous_hash": self._head()}
            canonical = json.dumps(item, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
            item["record_hash"] = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
            encoded = (json.dumps(item, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n").encode("utf-8")
            fd = self._open_regular(self.path, os.O_CREAT | os.O_APPEND | os.O_WRONLY, 0o600)
            try:
                view = memoryview(encoded)
                while view:
                    written = os.write(fd, view)
                    if written <= 0:
                        raise OSError("Ledger append made no progress")
                    view = view[written:]
                os.fsync(fd)
            finally:
                os.close(fd)
            if created and os.name == "posix":
                dfd = os.open(self.path.parent, os.O_RDONLY)
                try: os.fsync(dfd)
                finally: os.close(dfd)
            return item

    def verify(self) -> dict[str, Any]:
        with self._thread_lock, self._file_lock():
            head = self._head()
            if self.path.exists():
                with self._read_text() as stream:
                    count = sum(1 for line in stream if line.strip())
            else:
                count = 0
            return {"valid": True, "records": count, "head": head}

    def find_last_event(self, event: str) -> dict[str, Any] | None:
        """Find the latest event using bounded memory after verifying the full chain."""
        with self._thread_lock, self._file_lock():
            self._head()
            if not self.path.exists():
                return None
            found = None
            with self._read_text() as stream:
                for line in stream:
                    if line.strip():
                        item = json.loads(line)
                        if item.get("event") == event:
                            found = item
            return found

    def has_event(self, event: str, details_match: dict[str, Any]) -> bool:
        """Check for an event with exact detail fields after full-chain verification."""
        if not isinstance(details_match, dict):
            raise ValueError("details_match must be an object")
        with self._thread_lock, self._file_lock():
            self._head()
            if not self.path.exists():
                return False
            with self._read_text() as stream:
                for line in stream:
                    if not line.strip():
                        continue
                    item = json.loads(line)
                    details = item.get("details")
                    if (item.get("event") == event and isinstance(details, dict)
                            and all(details.get(key) == value for key, value in details_match.items())):
                        return True
            return False

    def read_all_records(self) -> list[dict[str, Any]]:
        """Return all records only after verifying the complete chain under lock."""
        with self._thread_lock, self._file_lock():
            self._head()
            if not self.path.exists():
                return []
            with self._read_text() as stream:
                return [json.loads(line) for line in stream if line.strip()]

    def read_records(self, limit: int = 100) -> list[dict[str, Any]]:
        if limit < 1: raise ValueError("limit must be positive")
        with self._thread_lock, self._file_lock():
            self._head()
            if not self.path.exists(): return []
            with self._read_text() as stream:
                records = [json.loads(line) for line in stream if line.strip()]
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
        raw_root, raw_state = Path(root).expanduser(), Path(state_dir).expanduser()
        if raw_root.is_symlink() or raw_state.is_symlink():
            raise ValueError("Managed root and state directory cannot be symlinks")
        self.root, self.state = raw_root.resolve(), raw_state.resolve()
        if self.root == self.state or self.root in self.state.parents or self.state in self.root.parents:
            raise ValueError("Managed root and state directory must be separate, non-nested paths")
        if not self.root.is_dir():
            raise FileNotFoundError(str(self.root))
        self.state.mkdir(parents=True, exist_ok=True, mode=0o700)
        if os.name == "posix" and stat.S_IMODE(self.state.stat().st_mode) & 0o077:
            raise PermissionError("Integrity state directory must be private (mode 0700)")
        self.manifest_path = self.state / "manifest.json"; self.quarantine = self.state / "quarantine"; self.snapshots = self.state / "snapshots"
        self.ledger = HashChainLedger(self.state / "evidence.jsonl")

    @staticmethod
    def _resolve_inside(base: Path, relative_path: str, *, must_exist: bool) -> Path:
        if base.is_symlink() or not base.is_dir():
            raise ValueError("Managed directory is missing or unsafe")
        if (not isinstance(relative_path, str) or not relative_path or "\\" in relative_path
                or Path(relative_path).is_absolute()
                or any(part in ("", ".", "..") for part in relative_path.split("/"))):
            raise ValueError("Path must be a safe non-empty relative POSIX path")
        candidate = base
        for part in relative_path.split("/"):
            candidate = candidate / part
            if candidate.is_symlink():
                raise ValueError("Path components cannot be symlinks")
        resolved = candidate.resolve(strict=must_exist)
        if base.resolve() not in resolved.parents:
            raise ValueError("Path escapes its managed directory")
        return resolved

    def _assert_state_paths(self) -> None:
        for path in (self.root, self.state, self.manifest_path, self.quarantine, self.snapshots,
                     self.state / "baseline-history"):
            if path.is_symlink():
                raise ValueError("Integrity state paths cannot be symlinks")
            if os.name == "posix" and path.is_dir() and stat.S_IMODE(path.stat().st_mode) & 0o077:
                raise PermissionError("Integrity state directories must be private (mode 0700)")
    def _files(self):
        if self.root.is_symlink() or not self.root.is_dir(): raise FileNotFoundError(str(self.root))
        for p in sorted(self.root.rglob("*")):
            if not p.is_symlink() and p.is_file(): yield p

    def _symlinks(self):
        if self.root.is_symlink() or not self.root.is_dir(): raise FileNotFoundError(str(self.root))
        for p in sorted(self.root.rglob("*")):
            if p.is_symlink():
                yield p

    def build_manifest(self):
        unsafe = [p.relative_to(self.root).as_posix() for p in self._symlinks()]
        if unsafe:
            raise ValueError("Managed root contains symlinks: " + ", ".join(unsafe[:10]))
        return {"schema": 1, "created_at": utc_now(), "root_label": self.root.name, "files": {p.relative_to(self.root).as_posix(): sha256_file(p) for p in self._files()}}
    @contextmanager
    def _operation_lock(self):
        # Serialize baseline replacement and restore transactions across threads
        # and processes without reusing the evidence-ledger lock.
        lock = HashChainLedger(self.state / ".integrity-operation")
        with lock._file_lock():
            yield

    def enroll(self, *, approved: bool = False, reason: str | None = None):
        with self._operation_lock():
            return self._enroll_locked(approved=approved, reason=reason)

    def _enroll_locked(self, *, approved: bool = False, reason: str | None = None):
        self._assert_state_paths()
        existing_baseline = self.manifest_path.exists() or self.ledger.find_last_event("BASELINE_ENROLLED") is not None
        if existing_baseline and (approved is not True or not isinstance(reason, str) or not reason.strip()):
            raise PermissionError("Replacing an enrolled baseline requires explicit approval and a non-empty reason")
        if not existing_baseline and (approved or reason is not None):
            raise ValueError("replacement approval/reason is only valid when a baseline already exists")

        previous_bytes = read_regular_bytes(self.manifest_path) if existing_baseline else None
        if existing_baseline:
            # Refuse to replace a baseline that no longer matches its evidence anchor.
            self._load_anchored_manifest()
        manifest = self.build_manifest()
        data = json.dumps(manifest, sort_keys=True, indent=2).encode("utf-8")
        new_digest = hashlib.sha256(data).hexdigest()
        history_path = None
        if existing_baseline:
            history_dir = self.state / "baseline-history"
            history_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
            generation = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
            history_path = history_dir / (generation + ".json")
            atomic_write(history_path, previous_bytes)
            old_digest = hashlib.sha256(previous_bytes).hexdigest()
            self.ledger.append("BASELINE_REPLACEMENT_PREPARED", {
                "old_manifest_sha256": old_digest,
                "new_manifest_sha256": new_digest,
                "reason": reason.strip()[:512],
                "history_file": history_path.name,
            })

        try:
            atomic_write(self.manifest_path, data)
            self.ledger.append("BASELINE_ENROLLED", {
                "files": len(manifest["files"]),
                "manifest_sha256": new_digest,
                "replacement": bool(existing_baseline),
                "reason": reason.strip()[:512] if existing_baseline else None,
            })
        except Exception:
            if existing_baseline and previous_bytes is not None:
                atomic_write(self.manifest_path, previous_bytes)
                try:
                    self.ledger.append("BASELINE_REPLACEMENT_ROLLED_BACK", {
                        "restored_manifest_sha256": hashlib.sha256(previous_bytes).hexdigest(),
                        "failed_manifest_sha256": new_digest,
                    })
                except Exception:
                    pass
            else:
                try:
                    self.manifest_path.unlink()
                except OSError:
                    pass
            raise
        return manifest
    def _load_anchored_manifest(self) -> dict[str, Any]:
        self._assert_state_paths()
        if self.manifest_path.is_symlink() or not self.manifest_path.is_file():
            raise FileNotFoundError("A regular enrolled manifest is required; run enroll()")
        manifest_bytes = read_regular_bytes(self.manifest_path)
        manifest_digest = hashlib.sha256(manifest_bytes).hexdigest()
        baseline = self.ledger.find_last_event("BASELINE_ENROLLED")
        if baseline is None:
            raise ValueError("No enrolled baseline exists in the verified evidence ledger")
        details = baseline.get("details")
        if (not isinstance(details, dict)
                or details.get("manifest_sha256") != manifest_digest):
            raise ValueError("Enrolled manifest does not match its evidence-ledger anchor")
        manifest = json.loads(manifest_bytes.decode("utf-8"))
        if (not isinstance(manifest, dict) or manifest.get("schema") != 1
                or manifest.get("root_label") != self.root.name
                or not isinstance(manifest.get("files"), dict)):
            raise ValueError("Enrolled manifest schema or root identity is invalid")
        for relative, digest in manifest["files"].items():
            if (not isinstance(relative, str) or not relative or "\\" in relative
                    or Path(relative).is_absolute()
                    or any(part in ("", ".", "..") for part in relative.split("/"))):
                raise ValueError("Enrolled manifest contains an unsafe relative path")
            if (not isinstance(digest, str) or len(digest) != 64
                    or any(char not in "0123456789abcdef" for char in digest)):
                raise ValueError("Enrolled manifest contains an invalid SHA-256 digest")
        if details.get("files") != len(manifest["files"]):
            raise ValueError("Enrolled manifest file count differs from its evidence anchor")
        return manifest

    def scan(self):
        expected = self._load_anchored_manifest()["files"]
        actual = {p.relative_to(self.root).as_posix(): p for p in self._files()}
        symlinks = {p.relative_to(self.root).as_posix() for p in self._symlinks()}
        results=[]
        for rel in sorted(set(expected) | set(actual) | symlinks):
            if rel in symlinks:
                status, old, new = "SYMLINK", expected.get(rel), None
            elif rel not in expected: status, old, new = "UNEXPECTED", None, sha256_file(actual[rel])
            elif rel not in actual: status, old, new = "MISSING", expected[rel], None
            else:
                old, new = expected[rel], sha256_file(actual[rel]); status = "OK" if old == new else "CHANGED"
            results.append({"path": rel, "status": status, "expected_sha256": old, "actual_sha256": new})
        self.ledger.append("INTEGRITY_SCAN", {"findings": len(results), "issues": sum(x["status"] != "OK" for x in results)})
        return results
    def quarantine_copy(self, relative_path: str) -> Path:
        self._assert_state_paths()
        source = self._resolve_inside(self.root, relative_path, must_exist=True)
        if not source.is_file(): raise ValueError("Quarantine source must be a regular file")
        digest = sha256_file(source)
        target = self.quarantine / (digest[:16] + "-" + source.name + ".evidence")
        self.quarantine.mkdir(parents=True, exist_ok=True, mode=0o700)
        if target.is_symlink(): raise ValueError("Quarantine evidence path cannot be a symlink")
        if not target.exists(): atomic_copy(source, target)
        if sha256_file(target) != digest: raise IOError("Quarantine copy hash mismatch")
        self.ledger.append("QUARANTINE_COPY_VERIFIED", {"path": relative_path, "sha256": digest, "evidence": target.name})
        return target
    def snapshot(self) -> Path:
        self._assert_state_paths()
        self.snapshots.mkdir(parents=True, exist_ok=True, mode=0o700)
        m = self.build_manifest(); generation = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ"); dest = self.snapshots / generation; dest.mkdir(parents=True, exist_ok=False, mode=0o700)
        for rel, digest in m["files"].items():
            src = self.root / rel; out = dest / rel; out.parent.mkdir(parents=True, exist_ok=True, mode=0o700); shutil.copy2(src, out)
            if sha256_file(out) != digest: raise IOError("Snapshot verification failed: " + rel)
        payload = json.dumps(m, sort_keys=True, indent=2).encode("utf-8")
        atomic_write(dest / "manifest.json", payload)
        manifest_sha256 = hashlib.sha256(payload).hexdigest()
        self.ledger.append("SNAPSHOT_CREATED", {
            "generation": generation, "files": len(m["files"]),
            "manifest_sha256": manifest_sha256,
        })
        return dest

    def _verify_snapshot_anchor(self, snapshot: Path, manifest_bytes: bytes) -> dict[str, Any]:
        """Require the manifest digest recorded when this snapshot was created."""
        if snapshot.is_symlink():
            raise ValueError("Snapshot directory cannot be a symlink")
        try:
            snapshot.relative_to(self.snapshots.resolve())
        except ValueError as exc:
            raise ValueError("Recovery source is not inside this store's snapshot directory") from exc
        digest = hashlib.sha256(manifest_bytes).hexdigest()
        generation = snapshot.name
        anchored = self.ledger.has_event(
            "SNAPSHOT_CREATED",
            {"generation": generation, "manifest_sha256": digest},
        )
        if not anchored:
            raise ValueError("Snapshot manifest is not anchored to a verified local evidence record")
        manifest = json.loads(manifest_bytes.decode("utf-8"))
        if (not isinstance(manifest, dict) or manifest.get("schema") != 1
                or manifest.get("root_label") != self.root.name
                or not isinstance(manifest.get("files"), dict)):
            raise ValueError("Snapshot manifest schema or root identity is invalid")
        for relative, file_digest in manifest["files"].items():
            if (not isinstance(relative, str) or not relative or "\\" in relative
                    or Path(relative).is_absolute()
                    or any(part in ("", ".", "..") for part in relative.split("/"))):
                raise ValueError("Snapshot manifest contains an unsafe relative path")
            if (not isinstance(file_digest, str) or len(file_digest) != 64
                    or any(char not in "0123456789abcdef" for char in file_digest)):
                raise ValueError("Snapshot manifest contains an invalid SHA-256 digest")
        return manifest

    def restore_file(self, snapshot_dir: Path, relative_path: str, *, approved: bool = False):
        with self._operation_lock():
            return self._restore_file_locked(snapshot_dir, relative_path, approved=approved)

    def _restore_file_locked(self, snapshot_dir: Path, relative_path: str, *, approved: bool = False):
        self._assert_state_paths()
        if not approved:
            raise PermissionError("Restore requires explicit operator approval")
        raw_snapshot = Path(snapshot_dir)
        try:
            relative_snapshot = raw_snapshot.relative_to(self.snapshots)
        except ValueError as exc:
            raise ValueError("Recovery source must be inside this store's snapshot directory") from exc
        if not relative_snapshot.parts:
            raise ValueError("Recovery source must identify a snapshot generation")
        snap = self._resolve_inside(self.snapshots, relative_snapshot.as_posix(), must_exist=True)
        if not snap.is_dir():
            raise ValueError("Recovery snapshot must be a directory")
        manifest_path = snap / "manifest.json"
        if manifest_path.is_symlink() or not manifest_path.is_file():
            raise ValueError("Snapshot manifest must be a regular file")
        manifest = self._verify_snapshot_anchor(snap, read_regular_bytes(manifest_path))
        if not isinstance(relative_path, str) or not relative_path or Path(relative_path).is_absolute():
            raise ValueError("Recovery path must be a non-empty relative path")
        expected = manifest["files"].get(relative_path)
        if not isinstance(expected, str) or len(expected) != 64:
            raise ValueError("File absent from snapshot manifest")
        source = self._resolve_inside(snap, relative_path, must_exist=True)
        if not source.is_file() or sha256_file(source) != expected:
            raise ValueError("Recovery source failed path or hash verification")
        target = self._resolve_inside(self.root, relative_path, must_exist=False)
        if target.exists() and not target.is_file():
            raise ValueError("Restore target must be a regular file when it exists")
        target_existed = target.exists()
        backup_path = self.quarantine_copy(relative_path) if target_existed else None
        backup_digest = sha256_file(backup_path) if backup_path is not None else None
        self.ledger.append("RESTORE_PREPARED", {
            "path": relative_path, "sha256": expected, "snapshot": snap.name,
            "target_existed": target_existed,
        })
        try:
            atomic_copy(source, target)
            if sha256_file(target) != expected:
                raise IOError("Restored file failed post-write verification")
            self.ledger.append("RESTORE_VERIFIED", {
                "path": relative_path, "sha256": expected, "snapshot": snap.name,
            })
        except Exception:
            # If final verification or its evidence append fails, restore the
            # prior target from its already-verified quarantine copy.
            try:
                if backup_path is not None and backup_path.is_file():
                    if sha256_file(backup_path) != backup_digest:
                        raise IOError("Quarantine rollback source failed hash verification")
                    atomic_copy(backup_path, target)
                    if sha256_file(target) != backup_digest:
                        raise IOError("Quarantine rollback target failed hash verification")
                elif not target_existed and target.exists():
                    target.unlink()
            finally:
                try:
                    self.ledger.append("RESTORE_ROLLED_BACK", {
                        "path": relative_path, "sha256": expected, "snapshot": snap.name,
                    })
                except Exception:
                    pass
            raise
