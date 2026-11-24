"""Local-first AVA/BCT Phoenix Castle prototype. Python standard library only."""
from __future__ import annotations
import hashlib, hmac, json, os, shutil, sqlite3, threading, time, uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

APP_NAME = "AVA BCT Phoenix Castle"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def canonical_hash(value: Any) -> str:
    """Canonical JSON hash — the SAME form as ava_braid.py / bct_reference.

    json.dumps with sorted keys, ensure_ascii=False, and the DEFAULT
    separators (", " and ": "). This is load-bearing: the same entry
    must hash identically here and in the shared braid chain. Do not
    change the separators; a different form would fork the chain.
    """
    raw = json.dumps(value, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _manifest_key() -> bytes | None:
    """HMAC key for signing checkpoint manifests, from the environment.

    Set AVA_BCT_MANIFEST_KEY to a hex-encoded key (32+ bytes). The key
    is read when needed and never logged, stored, or written to disk.
    Returns None when no key is configured (manifests are hash-only).
    """
    raw = os.environ.get("AVA_BCT_MANIFEST_KEY", "").strip()
    if not raw:
        return None
    try:
        key = bytes.fromhex(raw)
    except ValueError:
        raise ValueError("AVA_BCT_MANIFEST_KEY must be hex-encoded")
    if len(key) < 16:
        raise ValueError("AVA_BCT_MANIFEST_KEY must be at least 16 bytes")
    return key


def _sign_manifest_body(body: dict, key: bytes) -> str:
    """HMAC-SHA256 over the canonical JSON of a manifest body."""
    msg = json.dumps(body, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hmac.new(key, msg, hashlib.sha256).hexdigest()


def _is_link_or_reparse(path: Path) -> bool:
    """True if path is a symlink or (on Windows) a reparse point.

    Symlinks and reparse points (junctions, dedup, OneDrive, etc.) can
    redirect a protected-file operation outside the data root, so they
    are rejected at every protected-file boundary.
    """
    try:
        if path.is_symlink():
            return True
    except OSError:
        return True
    try:
        attrs = os.lstat(path).st_file_attributes
        if attrs & 0x400:  # FILE_ATTRIBUTE_REPARSE_POINT
            return True
    except (AttributeError, OSError):
        pass
    return False


def _assert_not_link(path: Path, what: str) -> None:
    """Fail closed if path is a symlink or reparse point."""
    if _is_link_or_reparse(path):
        raise ValueError(f"{what} is a symlink or reparse point, refusing: {path}")


def _assert_within_root(path: Path, root: Path, what: str) -> Path:
    """Resolve path and verify it stays inside root (no symlink escape)."""
    resolved = path.resolve()
    root_resolved = root.resolve()
    try:
        resolved.relative_to(root_resolved)
    except ValueError:
        raise ValueError(f"{what} escapes the data root: {path}")
    return resolved


@dataclass
class Paths:
    root: Path
    cold: Path
    warm: Path
    hot: Path
    castle: Path
    quarantine: Path
    checkpoints: Path
    logs: Path
    db: Path

    @classmethod
    def create(cls, root: Path) -> "Paths":
        root = root.expanduser().resolve()
        p = cls(root, root/"data_nest"/"cold", root/"data_nest"/"warm", root/"runtime"/"hot",
                root/"castle_offline", root/"quarantine", root/"checkpoints", root/"evidence", root/"evidence"/"ledger.sqlite3")
        for d in (p.cold,p.warm,p.hot,p.castle,p.quarantine,p.checkpoints,p.logs): d.mkdir(parents=True, exist_ok=True)
        return p


class Ledger:
    """SQLite append-only-by-API hash chain. Not immutable against an admin rewriting the DB.

    Concurrency: an in-process threading.Lock plus WAL mode, a 10s
    busy timeout, and BEGIN IMMEDIATE (the read-head + insert runs
    inside one immediate transaction, so two processes cannot both
    read the same head and fork the chain)."""
    def __init__(self, db: Path):
        self.db = db
        self.lock = threading.Lock()
        with self._connect() as c:
            c.execute("""CREATE TABLE IF NOT EXISTS events(
                seq INTEGER PRIMARY KEY AUTOINCREMENT, event_id TEXT UNIQUE NOT NULL,
                timestamp_utc TEXT NOT NULL, event_type TEXT NOT NULL, section TEXT NOT NULL,
                payload_json TEXT NOT NULL, previous_hash TEXT NOT NULL, event_hash TEXT NOT NULL)""")

    def _connect(self):
        c = sqlite3.connect(self.db, timeout=10)
        c.execute("PRAGMA journal_mode=WAL")
        c.execute("PRAGMA synchronous=FULL")
        return c

    def append(self, event_type: str, section: str = "system", payload: dict | None = None) -> dict:
        payload = payload or {}
        with self.lock, self._connect() as c:
            # BEGIN IMMEDIATE: the read-head + insert is one atomic
            # write transaction, so a second process cannot read the
            # same head and fork the chain.
            c.execute("BEGIN IMMEDIATE")
            row = c.execute("SELECT seq,event_hash FROM events ORDER BY seq DESC LIMIT 1").fetchone()
            prev = row[1] if row else "GENESIS"
            body = {"event_id":str(uuid.uuid4()),"timestamp_utc":utc_now(),"event_type":event_type,
                    "section":section,"payload":payload,"previous_hash":prev}
            digest = canonical_hash(body)
            c.execute("INSERT INTO events(event_id,timestamp_utc,event_type,section,payload_json,previous_hash,event_hash) VALUES(?,?,?,?,?,?,?)",
                      (body["event_id"],body["timestamp_utc"],event_type,section,json.dumps(payload,sort_keys=True),prev,digest))
            body["event_hash"] = digest
            return body

    def verify(self) -> tuple[bool, str]:
        """Verify the hash chain. Fails closed: any unreadable row,
        malformed JSON, or hash/link mismatch returns (False, reason)
        — never raises."""
        try:
            with self._connect() as c:
                rows = c.execute("SELECT event_id,timestamp_utc,event_type,section,payload_json,previous_hash,event_hash FROM events ORDER BY seq").fetchall()
        except Exception as e:
            return False, f"Ledger unreadable: {type(e).__name__}: {e}"
        previous = "GENESIS"
        for row in rows:
            event_id,ts,typ,section,payload_json,prev,digest = row
            try:
                payload = json.loads(payload_json)
            except Exception as e:
                return False, f"Ledger corrupt payload at event {event_id}: {type(e).__name__}"
            body = {"event_id":event_id,"timestamp_utc":ts,"event_type":typ,"section":section,
                    "payload":payload,"previous_hash":prev}
            if prev != previous or canonical_hash(body) != digest:
                return False, f"Ledger chain mismatch at event {event_id}"
            previous = digest
        return True, f"Verified {len(rows)} events"

    def recent(self, limit=30):
        with self._connect() as c:
            rows = c.execute("SELECT seq,event_id,timestamp_utc,event_type,section,payload_json,previous_hash,event_hash FROM events ORDER BY seq DESC LIMIT ?",(limit,)).fetchall()
        out = []
        for r in rows:
            try:
                payload = json.loads(r[5])
            except Exception:
                payload = {"_unreadable": True}
            out.append({"seq":r[0],"event_id":r[1],"timestamp_utc":r[2],"event_type":r[3],"section":r[4],"payload":payload,"previous_hash":r[6],"event_hash":r[7]})
        return out


class BCTSystem:
    def __init__(self, root: Path):
        self.paths = Paths.create(root)
        self.ledger = Ledger(self.paths.db)
        self.quarantined: set[str] = set()
        self._load_quarantine_state()
        self.ledger.append("SYSTEM_START", payload={"root":str(self.paths.root),"mode":"local-first"})

    def _load_quarantine_state(self):
        state = self.paths.root/"quarantine"/"sections.json"
        if state.exists():
            try: self.quarantined = set(json.loads(state.read_text("utf-8")))
            except Exception: self.quarantined = {"state_unreadable"}

    def _save_quarantine_state(self):
        p=self.paths.root/"quarantine"/"sections.json"
        tmp=p.with_suffix(".tmp"); tmp.write_text(json.dumps(sorted(self.quarantined),indent=2),"utf-8"); os.replace(tmp,p)

    def status(self):
        usage=shutil.disk_usage(self.paths.root)
        return {"root":str(self.paths.root),"disk_total_gb":round(usage.total/1024**3,2),"disk_free_gb":round(usage.free/1024**3,2),
                "quarantined_sections":sorted(self.quarantined),"ledger":self.ledger.verify()[1]}

    def _section_dir(self, section: str) -> Path:
        if not section or any(x in section for x in ("..","/","\\")):
            raise ValueError("Invalid section name")
        return self.paths.cold/section

    def put_cold(self, section: str, name: str, data: bytes) -> dict:
        if section in self.quarantined: raise RuntimeError(f"Section {section} is quarantined (SB688 fail-closed)")
        if Path(name).name != name or name in (".",".."): raise ValueError("name must be a simple filename")
        folder=self._section_dir(section); folder.mkdir(parents=True,exist_ok=True)
        _assert_not_link(folder, "section directory")
        _assert_within_root(folder, self.paths.cold, "section directory")
        target=folder/name
        if target.exists(): _assert_not_link(target, "target file")
        tmp=target.with_name(target.name+".pending")
        with tmp.open("wb") as f:
            f.write(data); f.flush(); os.fsync(f.fileno())
        os.replace(tmp,target)
        digest=sha256_file(target)
        self.ledger.append("COLD_WRITE",section,{"name":name,"sha256":digest,"bytes":len(data)})
        return {"path":str(target),"sha256":digest,"bytes":len(data)}

    def stage_warm(self, section: str, name: str) -> dict:
        if section in self.quarantined: raise RuntimeError("SB688 blocked promotion from quarantined section")
        folder=self._section_dir(section)
        _assert_not_link(folder, "section directory")
        source=folder/name
        if not source.is_file(): raise FileNotFoundError(source)
        _assert_not_link(source, "source file")
        digest=sha256_file(source)
        target=self.paths.warm/section/name; target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(source,target)
        if sha256_file(target)!=digest: raise IOError("Warm staging hash mismatch")
        self.ledger.append("WARM_PROMOTION",section,{"name":name,"sha256":digest})
        return {"path":str(target),"sha256":digest,"gate":"verification-pass"}

    def load_hot(self, section: str, name: str, max_bytes: int=8*1024*1024) -> dict:
        if section in self.quarantined: raise RuntimeError("SB688 blocked HOT load")
        source=self.paths.warm/section/name
        if not source.is_file(): raise FileNotFoundError(source)
        _assert_not_link(source, "warm source file")
        _assert_within_root(source, self.paths.warm, "warm source file")
        size=source.stat().st_size
        if size>max_bytes: raise ValueError(f"HOT load denied: {size} bytes exceeds {max_bytes} byte budget")
        data=source.read_bytes(); digest=hashlib.sha256(data).hexdigest()
        target=self.paths.hot/section/name; target.parent.mkdir(parents=True,exist_ok=True); target.write_bytes(data)
        self.ledger.append("HOT_LOAD",section,{"name":name,"sha256":digest,"bytes":size,"budget":max_bytes})
        return {"path":str(target),"sha256":digest,"bytes":size}

    def checkpoint(self, section: str, label: str="healthy") -> dict:
        if section in self.quarantined: raise RuntimeError("Cannot certify checkpoint from quarantined section")
        source=self._section_dir(section)
        if not source.exists(): raise FileNotFoundError(source)
        _assert_not_link(source, "section directory")
        _assert_within_root(source, self.paths.cold, "section directory")
        files=[]
        for f in sorted(x for x in source.rglob("*") if x.is_file()):
            _assert_not_link(f, "section file")
            files.append({"relative":str(f.relative_to(source)),"sha256":sha256_file(f),"bytes":f.stat().st_size})
        body={"checkpoint_id":str(uuid.uuid4()),"created_utc":utc_now(),"section":section,"label":label,"files":files,"complete":True}
        manifest=dict(body)
        manifest["manifest_sha256"]=canonical_hash(body)
        # Sign the manifest when a key is configured (HMAC-SHA256 over
        # the same body the hash covers). Unsigned when no key is set.
        key = _manifest_key()
        signed = False
        if key is not None:
            manifest["manifest_signature"]=_sign_manifest_body(body, key)
            manifest["manifest_signature_alg"]="HMAC-SHA256"
            signed = True
        out=self.paths.checkpoints/f"{section}-{manifest['checkpoint_id']}.json"
        # Atomic manifest write: temp file + fsync + rename, so a crash
        # can never leave a partial manifest in place.
        tmp=out.with_suffix(".tmp")
        with tmp.open("w", encoding="utf-8") as fh:
            fh.write(json.dumps(manifest,indent=2)); fh.flush(); os.fsync(fh.fileno())
        os.replace(tmp,out)
        # Offline Castle copy is a separate directory. Marking read-only is a guardrail, not physical isolation.
        castle=self.paths.castle/"checkpoints"/out.name; castle.parent.mkdir(parents=True,exist_ok=True)
        castle_tmp=castle.with_suffix(".tmp")
        shutil.copy2(out,castle_tmp)
        os.replace(castle_tmp,castle)
        # Copy the actual checkpoint payload, not just its manifest.
        for item in files:
            rel=Path(item["relative"])
            payload_src=source/rel
            payload_dst=self.paths.castle/"payloads"/section/manifest["checkpoint_id"]/rel
            payload_dst.parent.mkdir(parents=True,exist_ok=True)
            shutil.copy2(payload_src,payload_dst)
            if sha256_file(payload_dst) != item["sha256"]:
                raise IOError(f"Castle payload verification failed: {rel}")
            try: os.chmod(payload_dst,0o444)
            except OSError: pass
        try: os.chmod(castle,0o444)
        except OSError: pass
        self.ledger.append("CASTLE_CHECKPOINT",section,{"checkpoint_id":manifest["checkpoint_id"],"manifest_sha256":manifest["manifest_sha256"],"files":len(files),"signed":signed})
        return {"checkpoint_id":manifest["checkpoint_id"],"manifest":str(out),"castle_copy":str(castle),"files":len(files),"manifest_sha256":manifest["manifest_sha256"],"signed":signed}

    def _verify_manifest(self, manifest_path: Path) -> tuple[dict, str]:
        """Verify a checkpoint manifest's hash and (if present) signature.

        Returns (manifest_body, signature_status) where signature_status
        is "signed" or "unsigned". Raises on a hash mismatch, an
        incomplete manifest, an invalid signature, or a signed manifest
        that cannot be verified because no key is configured (fail
        closed). A manifest without a "complete" field is accepted when
        its hash verifies (pre-V0.2 manifests); an explicit
        complete=False is rejected.
        """
        m=json.loads(manifest_path.read_text("utf-8"))
        claimed=m.pop("manifest_sha256",None)
        sig=m.pop("manifest_signature",None)
        alg=m.pop("manifest_signature_alg",None)
        if not claimed or canonical_hash(m)!=claimed:
            raise ValueError("Checkpoint manifest hash invalid")
        if m.get("complete") is False:
            raise ValueError("Checkpoint manifest is not marked complete")
        if sig is not None:
            if alg != "HMAC-SHA256":
                raise ValueError("Checkpoint manifest signature algorithm unsupported")
            key = _manifest_key()
            if key is None:
                raise ValueError("Checkpoint manifest is signed but no AVA_BCT_MANIFEST_KEY is configured to verify it")
            if not hmac.compare_digest(_sign_manifest_body(m, key), sig):
                raise ValueError("Checkpoint manifest signature invalid")
            return m, "signed"
        return m, "unsigned"

    def quarantine(self, section: str, reason: str) -> dict:
        self.quarantined.add(section); self._save_quarantine_state()
        record=self.ledger.append("SB688_QUARANTINE",section,{"reason":reason,"blocked_operations":["write","warm_promotion","hot_load","checkpoint"]})
        return {"section":section,"quarantined":True,"event":record}

    def scan_section(self, section: str) -> dict:
        folder=self._section_dir(section)
        if not folder.exists(): return {"section":section,"healthy":False,"reason":"section_missing"}
        problems=[]
        # Compare against latest checkpoint manifest for the section.
        manifests=sorted(self.paths.checkpoints.glob(f"{section}-*.json"),key=lambda p:p.stat().st_mtime,reverse=True)
        if not manifests: return {"section":section,"healthy":True,"note":"No baseline checkpoint yet; create one to enable drift detection."}
        try:
            m, _sig=self._verify_manifest(manifests[0]); expected={x["relative"]:x["sha256"] for x in m["files"]}
            actual={str(f.relative_to(folder)):sha256_file(f) for f in folder.rglob("*") if f.is_file() and not _is_link_or_reparse(f)}
            for f in folder.rglob("*"):
                if f.is_file() and _is_link_or_reparse(f):
                    problems.append({"file":str(f.relative_to(folder)),"reason":"symlink_or_reparse_point"})
            for name,d in expected.items():
                if actual.get(name)!=d: problems.append({"file":name,"expected":d,"actual":actual.get(name)})
            for name in actual.keys()-expected.keys(): problems.append({"file":name,"reason":"unexpected_file"})
        except Exception as e: problems.append({"reason":"manifest_invalid","detail":str(e)})
        if problems:
            q=self.quarantine(section,"sectional scan detected integrity drift")
            self.ledger.append("PHOENIX_SCAN_FAILURE",section,{"problems":problems})
            return {"section":section,"healthy":False,"problems":problems,"quarantine":q["quarantined"]}
        self.ledger.append("PHOENIX_SCAN_PASS",section,{"manifest":str(manifests[0])})
        return {"section":section,"healthy":True,"manifest":str(manifests[0])}

    def restore_section(self, section: str, manifest_path: Path | None=None) -> dict:
        candidates=[manifest_path] if manifest_path else sorted((self.paths.castle/"checkpoints").glob(f"{section}-*.json"),key=lambda p:p.stat().st_mtime,reverse=True)
        if not candidates or not candidates[0] or not Path(candidates[0]).exists(): raise FileNotFoundError("No Castle checkpoint available")
        cp=Path(candidates[0]); m, sig_status=self._verify_manifest(cp)
        if m["section"]!=section: raise ValueError("Checkpoint section mismatch")
        source=self._section_dir(section)
        staging=self.paths.root/"rebuild_staging"/f"{section}-{uuid.uuid4().hex}"; staging.mkdir(parents=True,exist_ok=False)
        # This prototype restores files represented by the manifest. It does not delete unrelated files until verification succeeds.
        for item in m["files"]:
            rel=Path(item["relative"])
            if rel.is_absolute() or ".." in rel.parts: raise ValueError("Unsafe manifest path")
            castle_data=self.paths.castle/"payloads"/section/m["checkpoint_id"]/rel
            live_data=source/rel
            # Castle payload was copied at checkpoint time. If a payload
            # file is missing here, fall back to the live file only when
            # its hash still matches the manifest (undamaged live file).
            if not castle_data.exists():
                _assert_not_link(live_data, "live file")
                if live_data.exists() and sha256_file(live_data)==item["sha256"]: shutil.copy2(live_data,staging/rel)
                else: raise RuntimeError(f"Castle payload missing or live file damaged: {rel}")
            else:
                _assert_not_link(castle_data, "Castle payload")
                (staging/rel).parent.mkdir(parents=True,exist_ok=True); shutil.copy2(castle_data,staging/rel)
            if sha256_file(staging/rel)!=item["sha256"]: raise ValueError(f"Restored file failed hash check: {rel}")
        # Replace the whole managed section so unexpected/corrupted extra files do not survive.
        source.parent.mkdir(parents=True,exist_ok=True)
        old= self.paths.quarantine/f"{section}-pre-restore-{uuid.uuid4().hex}"
        moved_old=False
        try:
            if source.exists():
                os.replace(source,old); moved_old=True
            os.replace(staging,source)
        except Exception:
            if moved_old and not source.exists(): os.replace(old,source)
            raise
        shutil.rmtree(old,ignore_errors=True)
        shutil.rmtree(staging,ignore_errors=True)
        self.quarantined.discard(section); self._save_quarantine_state()
        self.ledger.append("PHOENIX_SECTION_RESTORED",section,{"checkpoint_id":m["checkpoint_id"],"files":len(m["files"]),"manifest_sha256":canonical_hash(m),"signature":sig_status})
        return {"section":section,"restored":True,"checkpoint_id":m["checkpoint_id"],"files":len(m["files"]),"reopened":True,"signature":sig_status}

    def recover_section(self, section: str, voters: list[str]) -> dict:
        """Run the full Phoenix recovery state machine for one section.

        Steps: detect (scan) -> verify evidence (ledger) -> contain
        (quarantine) -> authorize (SB712 quorum) -> restore (isolated
        staging, hash + signature checked) -> validate (re-scan) ->
        rejoin (reopen). Each step is logged to the ledger. Fails
        closed: any failed verification stops the recovery and leaves
        the section quarantined. A healthy section needs no recovery.
        """
        steps = []
        scan = self.scan_section(section)
        steps.append({"step": "detect", "healthy": scan.get("healthy", False)})
        if scan.get("healthy"):
            return {"section": section, "recovered": False, "action": "none", "steps": steps}
        ok, reason = self.ledger.verify()
        steps.append({"step": "verify_evidence", "ok": ok, "reason": reason})
        if not ok:
            self.ledger.append("PHOENIX_RECOVERY_BLOCKED", section, {"reason": "ledger_unverified", "detail": reason})
            raise RuntimeError(f"Recovery blocked: ledger unverified ({reason})")
        if section not in self.quarantined:
            self.quarantine(section, "recovery containment")
        steps.append({"step": "contain", "quarantined": True})
        self.ledger.append("PHOENIX_RECOVERY_START", section, {"scan": scan})
        q = self.sb712_authorize(section, voters)
        steps.append({"step": "authorize", "voters": q["voters"]})
        restored = self.restore_section(section)
        steps.append({"step": "restore", "checkpoint_id": restored["checkpoint_id"], "files": restored["files"], "signature": restored.get("signature")})
        post = self.scan_section(section)
        steps.append({"step": "validate", "healthy": post.get("healthy", False)})
        if not post.get("healthy"):
            self.ledger.append("PHOENIX_RECOVERY_FAILED", section, {"post_scan": post})
            raise RuntimeError(f"Recovery validation failed for {section}; section remains quarantined")
        self.ledger.append("PHOENIX_RECOVERY_COMPLETE", section, {"checkpoint_id": restored["checkpoint_id"], "steps": [s["step"] for s in steps]})
        return {"section": section, "recovered": True, "checkpoint_id": restored["checkpoint_id"], "steps": steps}

    def inject_corruption(self, section: str, name: str) -> dict:
        p=self._section_dir(section)/name
        if not p.is_file(): raise FileNotFoundError(p)
        with p.open("ab") as f: f.write(b"\nBCT_TEST_CORRUPTION\n"); f.flush(); os.fsync(f.fileno())
        self.ledger.append("LAB_CORRUPTION_INJECTED",section,{"name":name,"sha256_after":sha256_file(p)})
        return {"injected":True,"file":str(p),"sha256":sha256_file(p)}

    def sb712_authorize(self, section: str, approvals: list[str]) -> dict:
        # Prototype quorum: require 2 distinct named voters from an allowlist.
        allowed={"castle_alpha","castle_beta","castle_gamma"}
        unique=set(approvals)&allowed
        passed=len(unique)>=2
        self.ledger.append("SB712_QUORUM",section,{"voters":sorted(unique),"required":2,"passed":passed})
        if not passed: raise PermissionError("SB712 quorum denied: two distinct Castle voters required")
        return {"authorized":True,"voters":sorted(unique)}


# ---------------------------------------------------------------------
# Braid bridge — Castle evidence as ava_braid-compatible entries.
#
# The Castle's canonical_hash IS the braid canonical form (same
# json.dumps, sorted keys, ensure_ascii=False, default separators).
# These functions replicate bct_reference/hashing.py exactly, so a
# Castle event converted here verifies under the braid's own
# compute_entry_id / compute_entry_hash. The Castle is NOT a
# registered braid writer (SOURCES are ava-merged, talent-agent-plus,
# jays-graphic-arts, ava-sovereign) and it holds no Supabase key, so
# it does NOT append to the shared chain itself. It EMITS braid-format
# entries; a server-side writer (one of SOURCES, with the service-role
# key) appends them. The identity layer is that writer's job.
# ---------------------------------------------------------------------

BRAID_GENESIS = "GENESIS"
BRAID_DIVISIONS = ("EXECUTION", "MEMORY", "VERIFICATION", "EVIDENCE",
                   "RECOVERY", "GOVERNANCE")
BRAID_ROLES = ("user", "ava", "system")


def compute_braid_entry_id(thread_id, cycle_id, division, role, text, timestamp):
    """entry_id = sha256 of the six-field preimage (braid formula)."""
    preimage = {"cycle_id": cycle_id, "division": division, "role": role,
                "text": text, "thread_id": thread_id, "timestamp": timestamp}
    return canonical_hash(preimage)


def compute_braid_entry_hash(entry):
    """entry_hash = sha256 of the full entry (without entry_hash).

    Fixed fields: self_certified False, stage "WARM",
    trust_state "PROVISIONAL". evidence_hash may be None.
    """
    full = {"cycle_id": entry["cycle_id"], "division": entry["division"],
            "entry_id": entry["entry_id"],
            "evidence_hash": entry.get("evidence_hash"),
            "previous_hash": entry["previous_hash"], "role": entry["role"],
            "self_certified": False, "stage": "WARM", "text": entry["text"],
            "thread_id": entry["thread_id"], "timestamp": entry["timestamp"],
            "trust_state": "PROVISIONAL"}
    return canonical_hash(full)


def to_braid_entry(event, previous_hash, thread_id="ava-bct-castle",
                   division="EVIDENCE", role="system"):
    """Convert one Castle ledger event into a braid-format entry.

    event: a Castle ledger event dict (from Ledger.append() or
    Ledger.recent()) with event_id, timestamp_utc, event_type,
    section, payload, previous_hash, event_hash.
    previous_hash: the current braid chain head (or BRAID_GENESIS for
    the first entry). The caller supplies it; the Castle does not
    track the shared chain head.
    The entry's text is the canonical JSON of the Castle event, and
    evidence_hash is the Castle event's own ledger hash, so the braid
    entry is anchored to the Castle record. Returns the complete entry
    (entry_id + entry_hash filled in).
    """
    if division not in BRAID_DIVISIONS:
        raise ValueError("unknown braid division %r" % (division,))
    if role not in BRAID_ROLES:
        raise ValueError("unknown braid role %r" % (role,))
    summary = {"source": "ava-bct-castle",
               "event_id": event["event_id"],
               "event_type": event["event_type"],
               "section": event["section"],
               "timestamp_utc": event["timestamp_utc"],
               "castle_event_hash": event["event_hash"],
               "payload": event.get("payload", {})}
    text = json.dumps(summary, sort_keys=True, ensure_ascii=False)
    if not (1 <= len(text) <= 100000):
        raise ValueError("braid entry text length out of bounds")
    entry = {"thread_id": thread_id, "cycle_id": event["event_id"],
             "division": division, "role": role, "text": text,
             "timestamp": event["timestamp_utc"],
             "evidence_hash": event["event_hash"],
             "previous_hash": previous_hash}
    entry["entry_id"] = compute_braid_entry_id(
        thread_id, event["event_id"], division, role, text,
        event["timestamp_utc"])
    entry["entry_hash"] = compute_braid_entry_hash(entry)
    return entry


def verify_braid_entry(entry):
    """Verify one braid-format entry (recompute id + hash, check form).

    Returns (True, "ok") or (False, reason). Fails closed: any
    malformed or mismatched entry returns False — never raises.
    This is the Castle acting as a witness to the shared chain.
    """
    import re as _re
    try:
        e = entry or {}
        _hex = _re.compile(r"^[0-9a-f]{64}$")
        for field in ("thread_id", "cycle_id", "division", "role",
                      "text", "timestamp", "previous_hash"):
            if not e.get(field):
                return False, "missing field %s" % (field,)
        if e.get("division") not in BRAID_DIVISIONS:
            return False, "unknown division %r" % (e.get("division"),)
        if e.get("role") not in BRAID_ROLES:
            return False, "unknown role %r" % (e.get("role"),)
        if not _hex.match(e.get("entry_id") or ""):
            return False, "entry_id not 64 hex chars"
        if not _hex.match(e.get("entry_hash") or ""):
            return False, "entry_hash not 64 hex chars"
        if compute_braid_entry_id(e["thread_id"], e["cycle_id"],
                                  e["division"], e["role"], e["text"],
                                  e["timestamp"]) != e["entry_id"]:
            return False, "entry_id mismatch"
        if compute_braid_entry_hash(e) != e["entry_hash"]:
            return False, "entry_hash mismatch"
        return True, "ok"
    except Exception as exc:
        return False, "%s: %s" % (type(exc).__name__, exc)
