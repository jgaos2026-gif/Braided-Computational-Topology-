"""Transactional HOT/WARM/COLD storage for AVA-owned reconstructible state.

Original user files are never enrolled or modified by this store. Values written
here are owned by the caller and stored under this store's private root.
"""
from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import stat
import tempfile
import threading
import time
import zlib
from pathlib import Path
from typing import Any

from .governor import BoundedCache


class TierIntegrityError(RuntimeError):
    pass


MAX_OBJECT_BYTES = 64 * 1024 * 1024


def _canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8")


def _atomic_write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix="." + path.name + ".", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(tmp, path)
        if os.name == "posix":
            dfd = os.open(path.parent, os.O_RDONLY)
            try:
                os.fsync(dfd)
            finally:
                os.close(dfd)
    except Exception:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


class BraidStore:
    """A bounded RAM cache over an SSD warm cache and content-addressed cold store."""
    def __init__(
        self,
        root: Path,
        *,
        hot_max_bytes: int = 32 * 1024 * 1024,
        hot_max_items: int = 256,
        warm_max_bytes: int = 256 * 1024 * 1024,
        compression_level: int = 3,
    ):
        if warm_max_bytes < 0 or not 0 <= compression_level <= 9:
            raise ValueError("invalid warm cache size or compression level")
        self.root = Path(root).expanduser().resolve()
        self.root.mkdir(parents=True, exist_ok=True, mode=0o700)
        if os.name == "posix" and (stat.S_IMODE(self.root.stat().st_mode) & 0o077):
            raise PermissionError("BraidStore root must be private (mode 0700) on POSIX")
        self.cold_dir = self.root / "cold"
        self.cold_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
        if os.name == "posix" and (stat.S_IMODE(self.cold_dir.stat().st_mode) & 0o077):
            raise PermissionError("BraidStore cold directory must be private (mode 0700) on POSIX")
        self.db_path = self.root / "braid.sqlite3"
        if self.db_path.is_symlink():
            raise TierIntegrityError("BraidStore database path cannot be a symlink")
        self.warm_max_bytes = int(warm_max_bytes)
        self.compression_level = compression_level
        self.hot = BoundedCache(hot_max_bytes, hot_max_items)
        self._lock = threading.RLock()
        self.db = sqlite3.connect(self.db_path, timeout=10, check_same_thread=False)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.execute("PRAGMA busy_timeout=10000")
        self.db.execute("CREATE TABLE IF NOT EXISTS objects (key TEXT PRIMARY KEY, digest TEXT NOT NULL, raw_size INTEGER NOT NULL, compressed_size INTEGER NOT NULL, updated_ns INTEGER NOT NULL)")
        self.db.execute("CREATE TABLE IF NOT EXISTS warm_cache (digest TEXT PRIMARY KEY, payload BLOB NOT NULL, size_bytes INTEGER NOT NULL, touched_ns INTEGER NOT NULL)")
        self.db.commit()
        if os.name == "posix":
            os.chmod(self.db_path, 0o600)

    def close(self) -> None:
        with self._lock:
            self.db.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.close()

    def _blob_path(self, digest: str) -> Path:
        if len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
            raise TierIntegrityError("invalid content digest")
        if self.cold_dir.is_symlink():
            raise TierIntegrityError("cold storage directory cannot be a symlink")
        shard = self.cold_dir / digest[:2]
        if shard.is_symlink():
            raise TierIntegrityError("cold storage shard cannot be a symlink")
        resolved_shard = shard.resolve()
        if self.cold_dir.resolve() not in resolved_shard.parents:
            raise TierIntegrityError("cold storage shard escapes the store root")
        return shard / (digest[2:] + ".z")

    @staticmethod
    def _require_regular_blob(path: Path) -> None:
        if path.is_symlink():
            raise TierIntegrityError("cold object cannot be a symlink")
        try:
            mode = path.lstat().st_mode
        except FileNotFoundError:
            raise
        if not stat.S_ISREG(mode):
            raise TierIntegrityError("cold object must be a regular file")

    def _decode(self, compressed: bytes, digest: str) -> tuple[bytes, Any]:
        try:
            decoder = zlib.decompressobj()
            raw = decoder.decompress(compressed, MAX_OBJECT_BYTES + 1)
            if len(raw) > MAX_OBJECT_BYTES or decoder.unconsumed_tail or not decoder.eof or decoder.unused_data:
                raise TierIntegrityError("compressed object exceeds limit or has trailing data")
        except zlib.error as exc:
            raise TierIntegrityError("compressed object cannot be decoded") from exc
        actual = hashlib.sha256(raw).hexdigest()
        if actual != digest:
            raise TierIntegrityError("cold object digest mismatch")
        try:
            return raw, json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise TierIntegrityError("object is not valid canonical JSON") from exc

    def _warm_insert(self, digest: str, compressed: bytes) -> None:
        if self.warm_max_bytes <= 0 or len(compressed) > self.warm_max_bytes:
            return
        now = time.time_ns()
        with self._lock:
            self.db.execute("BEGIN IMMEDIATE")
            try:
                self.db.execute(
                    "INSERT INTO warm_cache(digest,payload,size_bytes,touched_ns) VALUES(?,?,?,?) "
                    "ON CONFLICT(digest) DO UPDATE SET payload=excluded.payload,size_bytes=excluded.size_bytes,touched_ns=excluded.touched_ns",
                    (digest, compressed, len(compressed), now),
                )
                total = self.db.execute("SELECT COALESCE(SUM(size_bytes),0) FROM warm_cache").fetchone()[0]
                while total > self.warm_max_bytes:
                    row = self.db.execute("SELECT digest,size_bytes FROM warm_cache ORDER BY touched_ns ASC LIMIT 1").fetchone()
                    if row is None:
                        break
                    self.db.execute("DELETE FROM warm_cache WHERE digest=?", (row[0],))
                    total -= row[1]
                self.db.commit()
            except Exception:
                self.db.rollback()
                raise

    def put(self, key: str, value: Any) -> dict[str, Any]:
        if not isinstance(key, str) or not key or len(key.encode("utf-8")) > 1024:
            raise ValueError("key must be a non-empty UTF-8 string no longer than 1024 bytes")
        raw = _canonical(value)
        if len(raw) > MAX_OBJECT_BYTES:
            raise ValueError(f"object exceeds {MAX_OBJECT_BYTES} byte limit")
        digest = hashlib.sha256(raw).hexdigest()
        compressed = zlib.compress(raw, self.compression_level)
        target = self._blob_path(digest)
        with self._lock:
            if target.exists() or target.is_symlink():
                self._require_regular_blob(target)
                existing = target.read_bytes()
                self._decode(existing, digest)
                if existing != compressed:
                    # Compression settings may differ; content identity remains raw digest.
                    pass
            else:
                _atomic_write(target, compressed)
            self.db.execute("BEGIN IMMEDIATE")
            try:
                self.db.execute(
                    "INSERT INTO objects(key,digest,raw_size,compressed_size,updated_ns) VALUES(?,?,?,?,?) "
                    "ON CONFLICT(key) DO UPDATE SET digest=excluded.digest,raw_size=excluded.raw_size,compressed_size=excluded.compressed_size,updated_ns=excluded.updated_ns",
                    (key, digest, len(raw), len(compressed), time.time_ns()),
                )
                self.db.commit()
            except Exception:
                self.db.rollback()
                raise
            self._warm_insert(digest, compressed)
            # Cache immutable canonical bytes, not caller-mutable Python objects.
            self.hot.put(key, (digest, raw), len(raw))
        return {"key": key, "sha256": digest, "raw_bytes": len(raw), "compressed_bytes": len(compressed)}

    def get(self, key: str) -> Any:
        with self._lock:
            row = self.db.execute("SELECT digest,raw_size FROM objects WHERE key=?", (key,)).fetchone()
            if row is None:
                self.hot.delete(key)
                raise KeyError(key)
            digest, expected_size = row
            cached = self.hot.get(key)
            if cached is not None:
                if (not isinstance(cached, tuple) or len(cached) != 2
                        or cached[0] != digest or not isinstance(cached[1], bytes)
                        or len(cached[1]) != expected_size
                        or hashlib.sha256(cached[1]).hexdigest() != digest):
                    self.hot.delete(key)
                    raise TierIntegrityError("HOT cache entry failed digest or metadata verification")
                try:
                    return json.loads(cached[1].decode("utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                    self.hot.delete(key)
                    raise TierIntegrityError("HOT cache entry is not valid JSON") from exc
            warm = self.db.execute("SELECT payload FROM warm_cache WHERE digest=?", (digest,)).fetchone()
            compressed = bytes(warm[0]) if warm else None
            if warm:
                self.db.execute("UPDATE warm_cache SET touched_ns=? WHERE digest=?", (time.time_ns(), digest))
                self.db.commit()
            if compressed is not None:
                try:
                    raw, value = self._decode(compressed, digest)
                    if len(raw) != expected_size:
                        raise TierIntegrityError("warm object size mismatch")
                except TierIntegrityError:
                    self.db.execute("DELETE FROM warm_cache WHERE digest=?", (digest,))
                    self.db.commit()
                    compressed = None
            if compressed is None:
                path = self._blob_path(digest)
                try:
                    self._require_regular_blob(path)
                    compressed = path.read_bytes()
                except OSError as exc:
                    raise TierIntegrityError("cold object is missing") from exc
                raw, value = self._decode(compressed, digest)
                if len(raw) != expected_size:
                    raise TierIntegrityError("cold object size mismatch")
                self._warm_insert(digest, compressed)
            self.hot.put(key, (digest, raw), len(raw))
            return value

    def delete(self, key: str) -> bool:
        """Remove a logical key; retain content-addressed cold bytes for audit/recovery."""
        with self._lock:
            self.hot.delete(key)
            row = self.db.execute("SELECT 1 FROM objects WHERE key=?", (key,)).fetchone()
            self.db.execute("DELETE FROM objects WHERE key=?", (key,))
            self.db.commit()
            return row is not None

    def verify(self) -> dict[str, Any]:
        checked = 0
        with self._lock:
            rows = self.db.execute("SELECT key,digest,raw_size FROM objects ORDER BY key").fetchall()
            for key, digest, expected_size in rows:
                path = self._blob_path(digest)
                try:
                    self._require_regular_blob(path)
                    raw, _ = self._decode(path.read_bytes(), digest)
                except OSError as exc:
                    raise TierIntegrityError(f"missing cold object for key {key!r}") from exc
                if len(raw) != expected_size:
                    raise TierIntegrityError(f"cold object size mismatch for key {key!r}")
                checked += 1
        return {"valid": True, "objects_checked": checked}

    def status(self) -> dict[str, Any]:
        with self._lock:
            object_count, unique_blobs = self.db.execute("SELECT COUNT(*),COUNT(DISTINCT digest) FROM objects").fetchone()
            warm_bytes, warm_items = self.db.execute("SELECT COALESCE(SUM(size_bytes),0),COUNT(*) FROM warm_cache").fetchone()
            cold_bytes = sum(p.lstat().st_size for p in self.cold_dir.rglob("*.z")
                             if not p.is_symlink() and stat.S_ISREG(p.lstat().st_mode))
            return {
                "hot": {"items": self.hot.item_count, "bytes": self.hot.byte_count, "max_bytes": self.hot.max_bytes},
                "warm": {"items": warm_items, "bytes": warm_bytes, "max_bytes": self.warm_max_bytes},
                "cold": {"logical_objects": object_count, "unique_blobs": unique_blobs, "bytes": cold_bytes},
                "root": str(self.root),
            }
