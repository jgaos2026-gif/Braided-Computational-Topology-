"""Optional server-side mirror of local evidence records to Supabase REST.

Only a server-side service-role key is accepted. Never expose it to the browser.
The remote table is an evidence mirror, not an independent witness unless its
credentials, retention, and administration are separated by threat model.
"""
from __future__ import annotations
import argparse, json, os, urllib.error, urllib.parse, urllib.request
from pathlib import Path
from .core import HashChainLedger

if os.name=="nt":
    DATA_HOME=Path(os.environ.get("LOCALAPPDATA",Path.home()/"AppData"/"Local"))/"JGA"
else:
    DATA_HOME=Path(os.environ.get("XDG_DATA_HOME",Path.home()/".local"/"share"))/"JGA"

def sync_ledger(ledger_path:Path, *, url:str|None=None, key:str|None=None, table:str="bct_events")->dict:
    base=(url or os.environ.get("SUPABASE_URL","")).rstrip("/")
    secret=key or os.environ.get("SUPABASE_SERVICE_ROLE_KEY","")
    if not base or not secret: raise RuntimeError("SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY are required")
    parsed=urllib.parse.urlparse(base)
    if parsed.scheme!="https" or not parsed.hostname or not parsed.hostname.endswith(".supabase.co") or parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ValueError("SUPABASE_URL must be an HTTPS Supabase project URL")
    if not table.replace("_","").isalnum(): raise ValueError("invalid table name")
    # Verify the entire append-only chain before any remote side effect.
    records=HashChainLedger(Path(ledger_path)).read_all_records()
    rows=[]
    for record in records:
        if (not isinstance(record,dict)
                or not isinstance(record.get("record_hash"),str)
                or not isinstance(record.get("previous_hash"),str)
                or not isinstance(record.get("timestamp_utc"),str)
                or not isinstance(record.get("event"),str)
                or not isinstance(record.get("details"),dict)):
            raise ValueError("invalid evidence ledger record schema")
        rows.append({"record_hash":record["record_hash"],"previous_hash":record["previous_hash"],
                     "timestamp_utc":record["timestamp_utc"],"event":record["event"],
                     "details":record["details"],"record":record})
    if not rows:return {"submitted":0,"status":"NO_RECORDS"}
    endpoint=base+"/rest/v1/"+urllib.parse.quote(table,safe="") + "?on_conflict=record_hash"
    request=urllib.request.Request(endpoint,data=json.dumps(rows).encode(),
        headers={"apikey":secret,"Authorization":"Bearer "+secret,"Content-Type":"application/json",
                 "Prefer":"resolution=ignore-duplicates,return=minimal"},method="POST")
    try:
        with urllib.request.urlopen(request,timeout=20) as response:
            return {"submitted":len(rows),"http_status":response.status,"status":"SYNC_REQUEST_ACCEPTED"}
    except urllib.error.HTTPError as exc:
        raise RuntimeError("Supabase rejected evidence sync: HTTP "+str(exc.code)) from exc

def main():
    p=argparse.ArgumentParser(description="Mirror local hash-chain evidence to Supabase")
    p.add_argument("--ledger",type=Path,default=DATA_HOME/"BCTComputer"/"state"/"evidence.jsonl")
    p.add_argument("--table",default="bct_events")
    a=p.parse_args()
    print(json.dumps(sync_ledger(a.ledger,table=a.table),indent=2))
if __name__=="__main__":main()
