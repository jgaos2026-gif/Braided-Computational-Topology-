"""Fail-closed AVA memory admission: SSD pocket -> certify -> verify -> validate -> HOT."""
from __future__ import annotations
import copy, hashlib, json, os, tempfile, uuid, time, threading
from datetime import datetime, timezone
from pathlib import Path
from types import MappingProxyType
from typing import Any, Callable
from .core import HashChainLedger

class AdmissionRejected(RuntimeError):
    def __init__(self, gate: str, reason: str):
        super().__init__(f"{gate}: {reason}"); self.gate, self.reason = gate, reason

def canonical_bytes(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8")

def _atomic_write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(prefix="." + path.name + ".", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data); stream.flush(); os.fsync(stream.fileno())
        os.replace(temp, path)
        if os.name == "posix":
            dfd = os.open(path.parent, os.O_RDONLY)
            try: os.fsync(dfd)
            finally: os.close(dfd)
    except Exception:
        try: os.unlink(temp)
        except OSError: pass
        raise

class MemoryBraidPipeline:
    """Candidate memory is never placed in HOT until all three gates pass.
    certify checks provenance completeness, not cryptographic signatures or witnesses.
    verify checks content identity; validate checks schema, freshness, dependencies.
    """
    def __init__(self, root: Path, *, max_age_seconds: int = 31536000, clock: Callable[[], float] = time.time):
        if max_age_seconds < 1: raise ValueError("max_age_seconds must be positive")
        self.root=Path(root).expanduser().resolve()
        self.root.mkdir(parents=True,exist_ok=True,mode=0o700)
        if os.name=="posix" and (self.root.stat().st_mode & 0o077):
            raise PermissionError("MemoryBraidPipeline root must be private (mode 0700) on POSIX")
        self.warm,self.cold,self.quarantine=(self.root/n for n in ("warm_pockets","cold","quarantine"))
        for d in (self.warm,self.cold,self.quarantine):
            d.mkdir(parents=True,exist_ok=True,mode=0o700)
            if os.name=="posix" and (d.stat().st_mode & 0o077):
                raise PermissionError("MemoryBraidPipeline directories must be private (mode 0700) on POSIX")
        self.max_age_seconds,self.clock=max_age_seconds,clock
        self._hot: dict[str,dict[str,Any]]={}; self.events:list[dict[str,Any]]=[]
        self._event_lock=threading.RLock()
        self._process_lock=threading.RLock()
        self.ledger=HashChainLedger(self.root/"gate-evidence.jsonl")

    def _assert_storage_dirs(self) -> None:
        for directory in (self.root, self.warm, self.cold, self.quarantine):
            if directory.is_symlink() or not directory.is_dir():
                raise AdmissionRejected("verify", "memory storage directory is missing or unsafe")

    @property
    def hot(self):
        """Read-only snapshot; callers cannot mutate the internal HOT index."""
        with self._process_lock:
            return MappingProxyType(copy.deepcopy(self._hot))

    def _gate(self,name:str,passed:bool,reason:str,digest:str)->dict[str,Any]:
        event={"gate":name,"passed":bool(passed),"reason":reason,"sha256":digest,
               "timestamp_utc":datetime.now(timezone.utc).isoformat()}
        with self._event_lock:
            self.events.append(event)
            if len(self.events)>1000: del self.events[:-1000]
            self.ledger.append("MEMORY_GATE",event)
        return event

    def _process_locked(self,*,memory_id:str,payload:dict[str,Any],provenance:dict[str,Any],
                        expected_sha256:str|None,dependencies:list[str]|None,admit_hot:bool)->dict[str,Any]:
        self._assert_storage_dirs()
        if not isinstance(memory_id,str) or not memory_id or len(memory_id)>256: raise ValueError("invalid memory_id")
        if not isinstance(payload,dict) or not isinstance(provenance,dict): raise ValueError("payload and provenance must be objects")
        dependencies=[] if dependencies is None else dependencies
        if not isinstance(dependencies,list) or any(not isinstance(x,str) or not x for x in dependencies):
            raise ValueError("dependencies must be non-empty strings")
        payload_bytes=canonical_bytes(payload)
        safe_payload=json.loads(payload_bytes.decode("utf-8"))
        safe_provenance=json.loads(canonical_bytes(provenance).decode("utf-8"))
        safe_dependencies=list(dependencies)
        digest=hashlib.sha256(payload_bytes).hexdigest()
        identity_suffix="."+hashlib.sha256(memory_id.encode("utf-8")).hexdigest()+".json"
        existing_paths=list(self.cold.glob("*"+identity_suffix))
        if len(existing_paths)>1:
            raise AdmissionRejected("verify","multiple COLD objects claim the same memory identity")
        if existing_paths:
            existing_path=existing_paths[0]
            if existing_path.is_symlink() or not existing_path.is_file():
                raise AdmissionRejected("verify","existing COLD identity path is unsafe")
            try:
                existing=json.loads(existing_path.read_text(encoding="utf-8"))
                existing_digest=hashlib.sha256(canonical_bytes(existing["payload"])).hexdigest()
            except (OSError,ValueError,KeyError,TypeError) as exc:
                raise AdmissionRejected("verify","existing COLD identity is malformed") from exc
            if (existing.get("memory_id")!=memory_id or existing.get("sha256")!=existing_digest
                    or existing_digest!=digest):
                raise AdmissionRejected("validate","memory_id is already bound to different or invalid content")
        pocket_id=uuid.uuid4().hex
        envelope={"memory_id":memory_id,"payload":safe_payload,"provenance":safe_provenance,"dependencies":safe_dependencies,
                  "sha256":digest,"pocket_id":pocket_id}
        pocket=self.warm/(pocket_id+".json"); _atomic_write(pocket,canonical_bytes(envelope))
        try:
            gates=[self._certify(safe_provenance,digest),self._verify(pocket,digest,expected_sha256),
                   self._validate(safe_payload,safe_provenance,safe_dependencies)]
        except Exception:
            target=self.quarantine/(pocket_id+".json")
            if pocket.exists(): os.replace(pocket,target)
            raise
        passed=all(g["passed"] for g in gates)
        result={"memory_id":memory_id,"pocket_id":pocket_id,"sha256":digest,"gates":gates,
                "gates_passed":passed}
        if not passed:
            failed=next(g for g in gates if not g["passed"]); target=self.quarantine/(pocket_id+".json")
            os.replace(pocket,target)
            result.update({"admitted":False,"archived":False,"state":"QUARANTINED",
                           "failed_gate":failed["gate"],"reason":failed["reason"],
                           "quarantine_path":str(target)})
            return result
        cold_path=self.cold/(digest+"."+hashlib.sha256(memory_id.encode("utf-8")).hexdigest()+".json")
        try:
            if cold_path.is_symlink(): raise AdmissionRejected("verify","COLD object path is a symlink")
            if cold_path.exists():
                if not cold_path.is_file(): raise AdmissionRejected("verify","COLD object is not a regular file")
                existing=json.loads(cold_path.read_text(encoding="utf-8"))
                existing_digest=hashlib.sha256(canonical_bytes(existing["payload"])).hexdigest()
                if existing.get("memory_id")!=memory_id or existing.get("sha256")!=digest or existing_digest!=digest:
                    raise AdmissionRejected("verify","existing COLD object failed identity verification")
                pocket.unlink()
            else:
                os.replace(pocket,cold_path)
                if os.name=="posix":
                    dfd=os.open(self.cold,os.O_RDONLY)
                    try: os.fsync(dfd)
                    finally: os.close(dfd)
        except Exception:
            target=self.quarantine/(pocket_id+".json")
            if pocket.exists(): os.replace(pocket,target)
            raise
        if admit_hot:
            self._hot[memory_id]={"payload":safe_payload,"sha256":digest,"provenance":safe_provenance,
                                 "dependencies":safe_dependencies,"pocket_id":pocket_id}
            result.update({"admitted":True,"archived":False,"hot_admitted":True,"state":"HOT"})
        else:
            result.update({"admitted":False,"archived":True,"hot_admitted":False,"state":"COLD"})
        result["cold_path"]=str(cold_path)
        return result

    def _process(self, *, memory_id: str, payload: dict[str, Any], provenance: dict[str, Any],
                 expected_sha256: str | None, dependencies: list[str] | None,
                 admit_hot: bool) -> dict[str, Any]:
        # Serialize the pocket/gate/COLD/HOT transition so two admissions cannot
        # interleave and overwrite the same logical memory identity.
        with self._process_lock:
            return self._process_locked(
                memory_id=memory_id, payload=payload, provenance=provenance,
                expected_sha256=expected_sha256, dependencies=dependencies,
                admit_hot=admit_hot,
            )

    def admit(self,*,memory_id:str,payload:dict[str,Any],provenance:dict[str,Any],
              expected_sha256:str|None=None,dependencies:list[str]|None=None)->dict[str,Any]:
        """Admit a selected memory into HOT after all three gates pass."""
        return self._process(memory_id=memory_id,payload=payload,provenance=provenance,
                             expected_sha256=expected_sha256,dependencies=dependencies,admit_hot=True)

    def archive_verified(self,*,memory_id:str,payload:dict[str,Any],provenance:dict[str,Any],
                         expected_sha256:str|None=None,dependencies:list[str]|None=None)->dict[str,Any]:
        """Verify and persist a candidate in COLD without automatically loading it into HOT."""
        return self._process(memory_id=memory_id,payload=payload,provenance=provenance,
                             expected_sha256=expected_sha256,dependencies=dependencies,admit_hot=False)

    def _certify(self,provenance:dict[str,Any],digest:str)->dict[str,Any]:
        required=("source_id","source_type","captured_at","authority_id","policy_id")
        missing=[k for k in required if not isinstance(provenance.get(k),str) or not provenance[k].strip()]
        return self._gate("certify",not missing,"provenance metadata complete" if not missing else "missing: "+",".join(missing),digest)

    def _verify(self,pocket:Path,digest:str,expected:str|None)->dict[str,Any]:
        try:
            envelope=json.loads(pocket.read_text(encoding="utf-8"))
            actual=hashlib.sha256(canonical_bytes(envelope["payload"])).hexdigest()
            passed=actual==digest and envelope.get("sha256")==digest and (expected is None or expected==actual)
            reason="content digest matches" if passed else "content digest mismatch"
        except (OSError,ValueError,KeyError,TypeError): passed,reason=False,"staged pocket unreadable or malformed"
        return self._gate("verify",passed,reason,digest)

    def _validate(self,payload:dict[str,Any],provenance:dict[str,Any],dependencies:list[str])->dict[str,Any]:
        try:
            captured=datetime.fromisoformat(provenance["captured_at"].replace("Z","+00:00"))
            age=self.clock()-captured.timestamp() if captured.tzinfo else float("inf")
            fresh=-300<=age<=self.max_age_seconds
        except (KeyError,TypeError,ValueError): fresh=False
        passed=isinstance(payload,dict) and fresh and len(dependencies)==len(set(dependencies))
        reason="schema, freshness, dependency checks passed" if passed else "schema, freshness, or dependency check failed"
        return self._gate("validate",passed,reason,hashlib.sha256(canonical_bytes(payload)).hexdigest())

    def retrieve_cold(self,memory_id:str,digest:str,*,provenance:dict[str,Any],dependencies:list[str]|None=None)->dict[str,Any]:
        self._assert_storage_dirs()
        if not isinstance(memory_id,str) or not memory_id or len(memory_id)>256:
            raise AdmissionRejected("verify","invalid COLD memory identity")
        if (not isinstance(digest,str) or len(digest)!=64
                or any(char not in "0123456789abcdef" for char in digest)):
            raise AdmissionRejected("verify","invalid COLD content digest")
        path=self.cold/(digest+"."+hashlib.sha256(memory_id.encode("utf-8")).hexdigest()+".json")
        if path.is_symlink() or not path.is_file(): raise AdmissionRejected("verify","COLD object missing or unsafe")
        envelope=json.loads(path.read_text(encoding="utf-8"))
        if envelope.get("memory_id")!=memory_id or envelope.get("sha256")!=digest:
            raise AdmissionRejected("verify","cold identity mismatch")
        return self.admit(memory_id=memory_id,payload=envelope["payload"],provenance=provenance,
                          expected_sha256=digest,dependencies=dependencies or envelope.get("dependencies",[]))

    def retrieve_cold_by_id(self,memory_id:str,*,provenance:dict[str,Any],dependencies:list[str]|None=None)->dict[str,Any]:
        self._assert_storage_dirs()
        if not isinstance(memory_id,str) or not memory_id or len(memory_id)>256:
            raise AdmissionRejected("verify","invalid COLD memory identity")
        suffix="."+hashlib.sha256(memory_id.encode("utf-8")).hexdigest()+".json"
        matches=[p for p in self.cold.glob("*"+suffix) if not p.is_symlink() and p.is_file()]
        if len(matches)!=1: raise KeyError(memory_id)
        envelope=json.loads(matches[0].read_text(encoding="utf-8"))
        return self.retrieve_cold(memory_id,envelope["sha256"],provenance=provenance,dependencies=dependencies)

    def demote(self,memory_id:str)->bool:
        with self._process_lock:
            return self._hot.pop(memory_id,None) is not None
    def status(self)->dict[str,int]:
        with self._process_lock:
            return {"hot_items":len(self._hot),"warm_pockets":len(list(self.warm.glob("*.json"))),
                    "cold_objects":len(list(self.cold.glob("*.json"))),"quarantined":len(list(self.quarantine.glob("*.json"))),
                    "gate_events":len(self.events)}
