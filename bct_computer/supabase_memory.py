"""Supabase adapter for AVA shared memory.
Uses the existing AVA schema and service-role-only RPCs. Supabase is the
shared durable chain; pages are verified locally against the prior witnessed
head before callers admit entries to HOT. The local witness is not independent.
"""
from __future__ import annotations
import argparse, hashlib, json, os, urllib.error, urllib.request
from urllib.parse import urlparse
from datetime import datetime, timezone
from pathlib import Path
from .core import HashChainLedger

SOURCES=("ava-merged","talent-agent-plus","jays-graphic-arts")
GENESIS="GENESIS"
if os.name=="nt":
    DATA_HOME=Path(os.environ.get("LOCALAPPDATA",Path.home()/"AppData"/"Local"))/"JGA"
else:
    DATA_HOME=Path(os.environ.get("XDG_DATA_HOME",Path.home()/".local"/"share"))/"JGA"

class SupabaseMemoryError(RuntimeError): pass
class MemoryChainDivergence(SupabaseMemoryError): pass
class SupabaseNotConfigured(SupabaseMemoryError): pass

def canonical_json(value:dict)->bytes:
    return json.dumps(value,sort_keys=True,ensure_ascii=False).encode("utf-8")

def entry_id_for(row:dict)->str:
    body={k:row[k] for k in ("cycle_id","division","role","text","thread_id","timestamp")}
    return hashlib.sha256(canonical_json(body)).hexdigest()

def entry_hash_for(row:dict)->str:
    body={"cycle_id":row["cycle_id"],"division":row["division"],"entry_id":row["entry_id"],
          "evidence_hash":row.get("evidence_hash"),"previous_hash":row["previous_hash"],
          "role":row["role"],"self_certified":False,"stage":"WARM","text":row["text"],
          "thread_id":row["thread_id"],"timestamp":row.get("timestamp") or row.get("timestamp_text"),
          "trust_state":"PROVISIONAL"}
    return hashlib.sha256(canonical_json(body)).hexdigest()

def build_entry(*,thread_id:str,cycle_id:str,division:str,role:str,text:str,
                previous_hash:str,evidence_hash:str|None=None)->dict:
    timestamp=datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00","Z")
    entry={"timestamp":timestamp,"thread_id":thread_id,"cycle_id":cycle_id,"division":division,
           "role":role,"text":text,"evidence_hash":evidence_hash,"trust_state":"PROVISIONAL",
           "self_certified":False,"previous_hash":previous_hash,"stage":"WARM"}
    entry["entry_id"]=entry_id_for(entry)
    entry["entry_hash"]=entry_hash_for(entry)
    return entry

def verify_page(rows:list[dict],*,previous_seq:int=0,previous_hash:str=GENESIS)->dict:
    seq,head=previous_seq,previous_hash
    for row in rows:
        try:
            next_seq=int(row["seq"])
            if next_seq<=seq: raise MemoryChainDivergence("sequence is not strictly increasing")
            if row["previous_hash"]!=head: raise MemoryChainDivergence("previous_hash diverges from witnessed head")
            normalized=dict(row); normalized["timestamp"]=row.get("timestamp_text") or row.get("timestamp")
            if entry_id_for(normalized)!=row["entry_id"]: raise MemoryChainDivergence("entry_id mismatch")
            if entry_hash_for(normalized)!=row["entry_hash"]: raise MemoryChainDivergence("entry_hash mismatch")
            seq,head=next_seq,row["entry_hash"]
        except (KeyError,TypeError,ValueError) as exc:
            if isinstance(exc,MemoryChainDivergence): raise
            raise MemoryChainDivergence("malformed memory row") from exc
    return {"ok":True,"last_seq":seq,"head":head,"verified":len(rows)}

class SupabaseAVAMemory:
    def __init__(self,url:str|None=None,key:str|None=None):
        self.url=(url if url is not None else os.environ.get("SUPABASE_URL","")).strip().rstrip("/")
        self.key=(key if key is not None else os.environ.get("SUPABASE_SERVICE_ROLE_KEY","")).strip()
    @property
    def configured(self)->bool:
        parsed=urlparse(self.url)
        return bool(parsed.scheme=="https" and parsed.hostname and parsed.hostname.endswith(".supabase.co")
                    and not parsed.username and not parsed.password and not parsed.query and not parsed.fragment and self.key)
    def _request(self,name:str,params:dict|None=None):
        if not self.configured: raise SupabaseNotConfigured("SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY required; HTTPS only")
        req=urllib.request.Request(self.url+"/rest/v1/rpc/"+name,data=json.dumps(params or {}).encode("utf-8"),
            headers={"apikey":self.key,"Authorization":"Bearer "+self.key,"Content-Type":"application/json"},method="POST")
        try:
            with urllib.request.urlopen(req,timeout=15) as response:
                raw=response.read(2_000_001)
                if len(raw)>2_000_000: raise SupabaseMemoryError("Supabase response exceeds 2 MB")
                return json.loads(raw.decode("utf-8")) if raw else None
        except urllib.error.HTTPError as exc:
            detail=exc.read(300).decode("utf-8","replace")
            if "AVA_GATE_REFUSED layer=" in detail:
                layer=detail.split("AVA_GATE_REFUSED layer=",1)[1].split()[0].split(",")[0]
                raise SupabaseMemoryError("Supabase admission gate refused at "+layer)
            raise SupabaseMemoryError("Supabase HTTP "+str(exc.code)+" on "+name) from exc
        except SupabaseMemoryError: raise
        except Exception as exc: raise SupabaseMemoryError("Supabase request failed: "+type(exc).__name__) from exc
    def verify_remote_chain(self)->dict:
        result=self._request("ava_verify_memory_chain")
        if not isinstance(result,dict) or result.get("ok") is not True or result.get("certified") is not False:
            raise MemoryChainDivergence("remote database chain did not verify")
        return result
    def append_memory(self,entry:dict,source:str="ava-merged")->str:
        if source not in SOURCES: raise ValueError("unknown AVA memory source")
        params={"p_entry_id":entry["entry_id"],"p_timestamp":entry.get("timestamp") or entry.get("timestamp_text"),
                "p_thread_id":entry["thread_id"],"p_cycle_id":entry["cycle_id"],"p_division":entry["division"],
                "p_role":entry["role"],"p_text":entry["text"],"p_evidence_hash":entry.get("evidence_hash"),
                "p_previous_hash":entry["previous_hash"],"p_entry_hash":entry["entry_hash"],"p_source":source}
        result=self._request("ava_append_memory",params)
        if result!=entry["entry_hash"]: raise SupabaseMemoryError("database returned a different entry hash")
        return result
    def recall_page(self,after_seq:int=0,limit:int=100)->dict:
        if after_seq<0: raise ValueError("after_seq cannot be negative")
        result=self._request("ava_recall_memory_after",{"p_after_seq":after_seq,"p_limit":max(1,min(int(limit),100))})
        if not isinstance(result,dict) or not isinstance(result.get("chain"),dict) or not isinstance(result.get("rows"),list):
            raise SupabaseMemoryError("memory cursor RPC returned an invalid snapshot")
        chain=result["chain"]
        if chain.get("ok") is not True or chain.get("certified") is not False:
            raise MemoryChainDivergence("database did not verify the memory chain")
        return result
    def _write_witness(self,path:Path,seq:int,head:str,remote:dict)->None:
        HashChainLedger(path).append("AVA_REMOTE_HEAD",{
            "seq":seq,"head":head,"remote_entries":int(remote.get("entries",0)),
            "remote_head":remote.get("head",GENESIS)})

    def _read_witness(self,path:Path)->tuple[int,str,bool]:
        ledger=HashChainLedger(path)
        records=ledger.read_records(1)
        if not records: return 0,GENESIS,True
        latest=records[-1]
        if latest.get("event")!="AVA_REMOTE_HEAD" or not isinstance(latest.get("details"),dict):
            raise MemoryChainDivergence("local witness ledger has an unexpected event")
        details=latest["details"]
        try: return int(details["seq"]),str(details["head"]),False
        except (KeyError,TypeError,ValueError) as exc:
            raise MemoryChainDivergence("local witness record is malformed") from exc

    def append_and_admit(self,entry:dict,pipeline,source:str="ava-merged")->dict:
        remote=self.verify_remote_chain()
        if entry.get("previous_hash")!=remote.get("head",GENESIS):
            raise MemoryChainDivergence("entry predecessor is not the current Supabase head")
        self.append_memory(entry,source)
        provenance={"source_id":entry["entry_id"],"source_type":"supabase-ava-memory",
                    "captured_at":datetime.now(timezone.utc).isoformat(),
                    "authority_id":"local-supabase-admission-client","policy_id":"bct-ava-memory-v1"}
        local=pipeline.admit(memory_id=entry["entry_id"],payload=entry,provenance=provenance)
        return {"remote_state":"APPENDED_PROVISIONAL","remote_entry_hash":entry["entry_hash"],
                "local_admission":local,"hot_admitted":local.get("admitted") is True}

    def sync_verified_page(self,witness_path:Path,limit:int=100,pipeline=None)->dict:
        path=Path(witness_path)
        seq,head,first_sync=self._read_witness(path)
        snapshot=self.recall_page(seq,limit); remote=snapshot["chain"]; rows=snapshot["rows"]
        checked=verify_page(rows,previous_seq=seq,previous_hash=head)
        remote_count=int(remote.get("entries",0)); remote_head=remote.get("head",GENESIS)
        if not rows and head!=remote_head: raise MemoryChainDivergence("remote chain head differs from local witness")
        if rows and len(rows)<max(1,min(int(limit),100)) and checked["head"]!=remote_head:
            raise MemoryChainDivergence("final page head differs from database verifier head")
        if pipeline is not None:
            current_seq,current_head=seq,head
            for row in rows:
                provenance={"source_id":row["entry_id"],"source_type":"supabase-ava-memory",
                            "captured_at":datetime.now(timezone.utc).isoformat(),
                            "authority_id":"local-supabase-admission-client","policy_id":"bct-ava-memory-v1"}
                archived=pipeline.archive_verified(memory_id=row["entry_id"],payload=row,provenance=provenance)
                if not archived.get("archived"):
                    return {"ok":False,"state":"LOCAL_ARCHIVE_QUARANTINED","failed_gate":archived.get("failed_gate"),
                            "last_seq":current_seq,"head":current_head,"first_sync":first_sync}
                current_seq=int(row["seq"]); current_head=row["entry_hash"]
                self._write_witness(path,current_seq,current_head,remote)
            if not rows: self._write_witness(path,current_seq,current_head,remote)
            checked={"last_seq":current_seq,"head":current_head,"verified":len(rows)}
        else:
            self._write_witness(path,checked["last_seq"],checked["head"],remote)
        state = "PAGE_VERIFIED_COLD_ARCHIVED" if pipeline is not None else "PAGE_VERIFIED_WITNESS_ONLY"
        return {"ok":True,"state":state,"verified":checked["verified"],"last_seq":checked["last_seq"],
                "head":checked["head"],"has_more":len(rows)==max(1,min(int(limit),100)),"first_sync":first_sync}


def main():
    parser=argparse.ArgumentParser(description="Verify and sync AVA shared memory from Supabase")
    sub=parser.add_subparsers(dest="action",required=True)
    sub.add_parser("verify",help="verify the complete remote AVA memory chain")
    sync=sub.add_parser("sync",help="verify one remote page and stage it through local memory gates")
    sync.add_argument("--witness",type=Path,default=Path(os.environ.get("BCT_AVA_WITNESS",DATA_HOME/"BCTComputer"/"state"/"ava-memory-witness.jsonl")))
    sync.add_argument("--memory-root",type=Path,default=Path(os.environ.get("BCT_MEMORY_ROOT",DATA_HOME/"AVA"/"memory-braid")))
    sync.add_argument("--limit",type=int,default=100)
    args=parser.parse_args()
    client=SupabaseAVAMemory()
    if args.action=="verify":
        print(json.dumps(client.verify_remote_chain(),indent=2))
        return 0
    from .memory_pipeline import MemoryBraidPipeline
    pipeline=MemoryBraidPipeline(args.memory_root)
    result=client.sync_verified_page(args.witness,limit=args.limit,pipeline=pipeline)
    print(json.dumps(result,indent=2))
    return 0 if result.get("ok") else 1

if __name__=="__main__":
    raise SystemExit(main())
