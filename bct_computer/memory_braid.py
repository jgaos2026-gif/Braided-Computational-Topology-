"""AVA-governed COLD -> SSD verification pocket -> three gates -> HOT RAM pipeline."""
from __future__ import annotations
import hashlib,hmac,json,os,shutil,stat,tempfile,threading,uuid
from collections import OrderedDict
from pathlib import Path
from typing import Any
from .core import HashChainLedger,utc_now

class MemoryBraidError(RuntimeError): pass
class GateRejected(MemoryBraidError):
    def __init__(self,message,results): super().__init__(message); self.results=results

def canonical_json_bytes(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False).encode("utf-8")

def _canonical(value):
    return canonical_json_bytes(value)

def prepare_manifest(key,value,provenance):
    if not isinstance(key,str) or not key or len(key.encode("utf-8"))>1024:
        raise ValueError("key must be non-empty and <=1024 UTF-8 bytes")
    if not isinstance(provenance,dict) or not isinstance(provenance.get("source"),str) or not provenance["source"].strip():
        raise ValueError("provenance.source is required")
    raw=_canonical(value)
    return {"schema_version":"1","key":key,"sha256":hashlib.sha256(raw).hexdigest(),
            "raw_bytes":len(raw),"provenance":provenance,"created_at":utc_now()}

def _atomic_write(path,data):
    path.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    fd,tmp=tempfile.mkstemp(prefix="."+path.name+".",suffix=".tmp",dir=str(path.parent))
    try:
        with os.fdopen(fd,"wb") as stream: stream.write(data); stream.flush(); os.fsync(stream.fileno())
        os.replace(tmp,path)
        if os.name=="posix":
            dfd=os.open(path.parent,os.O_RDONLY)
            try: os.fsync(dfd)
            finally: os.close(dfd)
    except Exception:
        try: os.unlink(tmp)
        except OSError: pass
        raise

class MemoryBraid:
    """Explicit AVA-owned memory pipeline; no candidate reaches RAM before all gates pass."""
    def __init__(self,root:Path,*,verification_key:bytes,hot_max_bytes=32*1024*1024,max_object_bytes=64*1024*1024,ledger_path:Path|None=None):
        if not isinstance(verification_key,bytes) or len(verification_key)<32: raise ValueError("verification_key must be >=32 bytes and kept outside the state directory")
        if hot_max_bytes<1 or max_object_bytes<1: raise ValueError("memory limits must be positive")
        self.root=Path(root).expanduser().resolve(); self.root.mkdir(parents=True,exist_ok=True,mode=0o700)
        if os.name=="posix" and stat.S_IMODE(self.root.stat().st_mode)&0o077: raise PermissionError("memory root must be mode 0700")
        self.cold=self.root/"cold"; self.manifests=self.cold/"manifests"; self.pockets=self.root/"warm"/"verification-pockets"; self.quarantine=self.root/"quarantine"
        for p in (self.cold,self.manifests,self.pockets,self.quarantine): p.mkdir(parents=True,exist_ok=True,mode=0o700)
        self._verification_key=verification_key; self.hot_max_bytes=int(hot_max_bytes); self.max_object_bytes=int(max_object_bytes)
        self._hot=OrderedDict(); self._hot_bytes=0; self._lock=threading.RLock()
        self.ledger=HashChainLedger(ledger_path or self.root/"no-trust-ledger.jsonl")
    def _manifest_path(self,key): return self.manifests/(hashlib.sha256(key.encode()).hexdigest()+".json")
    def _load_envelope(self,key):
        e=json.loads(self._manifest_path(key).read_text(encoding="utf-8"))
        if not isinstance(e,dict) or not isinstance(e.get("manifest"),dict) or e["manifest"].get("key")!=key: raise MemoryBraidError("manifest identity or envelope invalid")
        return e
    def put_cold(self,key,value,*,provenance,manifest,certificate):
        """Persist only a candidate carrying an externally prepared manifest certificate.

        This store verifies the certificate; it never signs its own candidate.
        The HMAC verifier key is symmetric, so production use still needs separate
        signer/verifier custody or an asymmetric-signature implementation.
        """
        if not isinstance(key,str) or not key or len(key.encode("utf-8"))>1024:
            raise ValueError("key must be non-empty and <=1024 UTF-8 bytes")
        if not isinstance(provenance,dict) or not isinstance(provenance.get("source"),str) or not provenance["source"].strip():
            raise ValueError("provenance.source is required")
        if not isinstance(manifest,dict) or manifest.get("key")!=key:
            raise ValueError("externally supplied manifest identity does not match key")
        raw=_canonical(value)
        expected={"schema_version":"1","key":key,"sha256":hashlib.sha256(raw).hexdigest(),
                  "raw_bytes":len(raw),"provenance":provenance,"created_at":manifest.get("created_at")}
        if manifest!=expected or len(raw)>self.max_object_bytes:
            raise ValueError("externally supplied manifest does not match candidate or memory policy")
        if not isinstance(certificate,str):
            raise ValueError("external certificate is required")
        expected_certificate=hmac.new(self._verification_key,_canonical(manifest),hashlib.sha256).hexdigest()
        if not hmac.compare_digest(certificate,expected_certificate):
            raise ValueError("external manifest certificate rejected")
        digest=manifest["sha256"]
        envelope={"manifest":manifest,"certificate_hmac_sha256":certificate}
        blob=self.cold/(digest+".json")
        with self._lock:
            if blob.exists():
                if hashlib.sha256(blob.read_bytes()).hexdigest()!=digest:
                    raise MemoryBraidError("existing COLD object corrupt; refusing overwrite")
            else:
                _atomic_write(blob,raw)
            _atomic_write(self._manifest_path(key),_canonical(envelope))
            self.ledger.append("MEMORY_STORED_COLD",{"key":key,"sha256":digest,"raw_bytes":len(raw),
                                "source":provenance["source"],"certificate":"external-hmac-verified"})
        return {"key":key,"sha256":digest,"raw_bytes":len(raw),"tier":"COLD"}

    def stage(self,key):
        with self._lock:
            e=self._load_envelope(key); digest=e["manifest"].get("sha256","")
            if not isinstance(digest,str) or len(digest)!=64: raise MemoryBraidError("invalid COLD digest")
            source=self.cold/(digest+".json")
            if not source.is_file(): raise MemoryBraidError("COLD object missing")
            pid=uuid.uuid4().hex; pocket=self.pockets/pid; pocket.mkdir(mode=0o700)
            _atomic_write(pocket/"candidate.json",source.read_bytes()); _atomic_write(pocket/"manifest.json",_canonical(e))
            self.ledger.append("MEMORY_STAGED_SSD",{"key":key,"pocket_id":pid,"sha256":digest})
            return pid
    def _certify(self,key,e):
        m=e.get("manifest"); sig=e.get("certificate_hmac_sha256")
        if not isinstance(m,dict) or m.get("key")!=key: return False,"manifest identity invalid"
        try: expected=hmac.new(self._verification_key,_canonical(m),hashlib.sha256).hexdigest()
        except (TypeError,ValueError): return False,"manifest is not canonical JSON"
        if not isinstance(sig,str) or not hmac.compare_digest(sig,expected): return False,"certification HMAC invalid"
        p=m.get("provenance")
        if not isinstance(p,dict) or not isinstance(p.get("source"),str) or not p["source"].strip(): return False,"source provenance missing"
        return True,"identity, provenance, and certification HMAC passed"
    def _verify(self,e,raw):
        m=e.get("manifest")
        if not isinstance(m,dict): return False,"manifest schema invalid"
        if hashlib.sha256(raw).hexdigest()!=m.get("sha256"): return False,"staged digest mismatch"
        if len(raw)!=m.get("raw_bytes"): return False,"staged byte count mismatch"
        return True,"content digest and byte count passed"
    def _validate(self,key,e,raw):
        try: value=json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError,json.JSONDecodeError): return False,"candidate is not valid UTF-8 JSON",None
        m=e.get("manifest")
        if not isinstance(m,dict): return False,"manifest schema invalid",None
        if m.get("schema_version")!="1" or m.get("key")!=key or not isinstance(m.get("provenance"),dict): return False,"schema, identity, or provenance invalid",None
        if len(raw)>self.max_object_bytes: return False,"object exceeds memory policy",None
        return True,"schema, identity, provenance, and size policy passed",value
    def admit_hot(self,key,*,pocket_id=None):
        with self._lock:
            pid=pocket_id or self.stage(key)
            if len(pid)!=32 or any(c not in "0123456789abcdef" for c in pid): raise ValueError("invalid pocket ID")
            pocket=self.pockets/pid
            try:
                e=json.loads((pocket/"manifest.json").read_text()); raw=(pocket/"candidate.json").read_bytes()
            except (OSError,json.JSONDecodeError) as exc:
                failure=[{"gate":"pocket-integrity","passed":False,"reason":"verification pocket unreadable: "+type(exc).__name__}]
                self.ledger.append("NO_TRUST_QUARANTINE",{"key":key,"pocket_id":pid,"failed_gates":["pocket-integrity"]})
                target=self.quarantine/(pid+".rejected")
                if pocket.exists() and not target.exists(): shutil.copytree(pocket,target)
                raise GateRejected("unreadable memory pocket rejected; no HOT admission",failure) from exc
            if not isinstance(e,dict): e={}
            a,ar=self._certify(key,e); b,br=self._verify(e,raw); c,cr,value=self._validate(key,e,raw)
            results=[{"gate":"certify","passed":a,"reason":ar},{"gate":"verify","passed":b,"reason":br},{"gate":"validate","passed":c,"reason":cr}]
            for r in results: self.ledger.append("MEMORY_GATE_RESULT",{"key":key,"pocket_id":pid,**r})
            if not all(r["passed"] for r in results):
                target=self.quarantine/(pid+".rejected")
                if target.exists(): shutil.rmtree(target)
                shutil.copytree(pocket,target)
                self.ledger.append("NO_TRUST_QUARANTINE",{"key":key,"pocket_id":pid,"failed_gates":[r["gate"] for r in results if not r["passed"]]})
                raise GateRejected("candidate rejected; not admitted to HOT RAM",results)
            size=len(raw)
            if size>self.hot_max_bytes:
                self.ledger.append("MEMORY_HOT_ADMISSION_DENIED",{"key":key,"reason":"exceeds HOT budget","raw_bytes":size})
                raise GateRejected("candidate passed gates but exceeds HOT budget",results)
            while self._hot and self._hot_bytes+size>self.hot_max_bytes:
                old,(_,n)=self._hot.popitem(last=False); self._hot_bytes-=n
                self.ledger.append("MEMORY_RETURNED_TO_COLD",{"key":old,"reason":"HOT budget pressure"})
            if key in self._hot:
                _,n=self._hot.pop(key); self._hot_bytes-=n
            self._hot[key]=(value,size); self._hot_bytes+=size
            self.ledger.append("MEMORY_ADMITTED_HOT",{"key":key,"pocket_id":pid,"sha256":e["manifest"]["sha256"],"raw_bytes":size})
            return {"key":key,"tier":"HOT","pocket_id":pid,"gates":results,"raw_bytes":size}
    def get(self,key):
        with self._lock:
            if key in self._hot:
                value,n=self._hot.pop(key); self._hot[key]=(value,n); return value
        self.admit_hot(key)
        with self._lock: return self._hot[key][0]
    def return_to_cold(self,key):
        with self._lock:
            item=self._hot.pop(key,None)
            if item is None: return False
            self._hot_bytes-=item[1]; self.ledger.append("MEMORY_RETURNED_TO_COLD",{"key":key,"reason":"AVA retention policy"}); return True
    def status(self):
        with self._lock:
            return {"pipeline":["AVA_SELECTS","STITCH_BRAID","VERIFICATION_POCKET","SSD_STAGE","CERTIFY","VERIFY","VALIDATE","HOT_RAM"],
             "hot":{"items":len(self._hot),"bytes":self._hot_bytes,"max_bytes":self.hot_max_bytes},
             "warm":{"verification_pockets":sum(p.is_dir() for p in self.pockets.iterdir()),"backing":"SSD"},
             "cold":{"objects":sum(p.is_file() for p in self.cold.glob("*.json")),"backing":"content-addressed persistent storage"},
             "quarantined_pockets":sum(1 for _ in self.quarantine.iterdir()),"admission_policy":"all three gates required; fail closed"}
