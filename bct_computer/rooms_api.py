"""Loopback-only JSON API for the BCT Computer three-room dashboard."""
from __future__ import annotations
import argparse,hashlib,hmac,json,os,platform,threading
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from datetime import datetime,timezone
from urllib.parse import urlparse
from typing import Any
from .core import HashChainLedger,atomic_write
from .governor import sample_system
from .memory_braid import GateRejected,MemoryBraid,canonical_json_bytes,prepare_manifest
from .linux_hardening import collect_linux_inventory
_EVENT_LOCK=threading.RLock()

def run_fault_injection():
    """Corrupt an isolated SSD-stage fixture and prove it cannot enter HOT."""
    import tempfile
    with tempfile.TemporaryDirectory(prefix="bct-fault-demo-") as directory:
        verification_key=b"bct-demo-key-"+b"x"*32
        store=MemoryBraid(Path(directory)/"state",verification_key=verification_key,hot_max_bytes=4096)
        value={"mission":"synthetic test fixture"}
        provenance={"source":"controlled fault-injection fixture"}
        manifest=prepare_manifest("demo-memory",value,provenance)
        certificate=hmac.new(verification_key,canonical_json_bytes(manifest),hashlib.sha256).hexdigest()
        store.put_cold("demo-memory",value,provenance=provenance,manifest=manifest,certificate=certificate)
        pid=store.stage("demo-memory"); (store.pockets/pid/"candidate.json").write_bytes(b'{"mission":"corrupted fixture"}')
        rejected=False; gates=[]
        try: store.admit_hot("demo-memory",pocket_id=pid)
        except GateRejected as exc: rejected=True; gates=exc.results
        state=store.status()
        passed=rejected and state["hot"]["items"]==0 and state["quarantined_pockets"]==1 and any(g["gate"]=="verify" and not g["passed"] for g in gates)
        return {"test":"staged-memory-corruption-blocks-HOT-admission","passed":passed,
          "expected":"corrupted SSD candidate is rejected, quarantined, and never admitted to RAM",
          "observed":{"hot_items":state["hot"]["items"],"quarantined_pockets":state["quarantined_pockets"],"gates":gates},
          "scope":"isolated temporary fixture; not physical SSD failure, OS memory manager, or independent witness"}

class BCTRoomsHandler(BaseHTTPRequestHandler):
    server_version="BCTRooms/0.1"
    @property
    def state_root(self):
        return Path(os.environ.get("BCT_ROOMS_STATE",str(Path.home()/".local"/"share"/"jga"/"bct-computer"/"rooms"))).expanduser()
    def _ledger(self): return HashChainLedger(self.state_root/"rooms-evidence.jsonl")
    def _json(self,status,payload):
        body=json.dumps(payload,sort_keys=True,default=str).encode()
        self.send_response(status); self.send_header("Content-Type","application/json; charset=utf-8")
        self.send_header("Content-Length",str(len(body))); self.send_header("Cache-Control","no-store")
        origin=self.headers.get("Origin"); allowed={x.strip() for x in os.environ.get("BCT_ALLOWED_ORIGINS","").split(",") if x.strip()}
        if origin and origin in allowed: self.send_header("Access-Control-Allow-Origin",origin); self.send_header("Vary","Origin")
        self.end_headers(); self.wfile.write(body)
    def do_OPTIONS(self):
        origin=self.headers.get("Origin"); allowed={x.strip() for x in os.environ.get("BCT_ALLOWED_ORIGINS","").split(",") if x.strip()}
        if origin not in allowed: self._json(403,{"error":"origin is not allowlisted"}); return
        self.send_response(204); self.send_header("Access-Control-Allow-Origin",origin)
        self.send_header("Access-Control-Allow-Methods","GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers","Authorization, Content-Type"); self.send_header("Access-Control-Allow-Private-Network","true"); self.send_header("Vary","Origin"); self.end_headers()
    def do_GET(self):
        path=urlparse(self.path).path
        if path not in ("/api/health","/api/state","/api/events","/api/proof","/api/linux/inventory"): self._json(404,{"error":"not found"}); return
        try:
            if path=="/api/health":
                t=sample_system(); self._json(200,{"ok":True,"service":"BCT Computer local rooms API","telemetry":t}); return
            if path=="/api/state":
                t=sample_system()
                state={"captured_at":t.get("timestamp_utc"),"platform":t.get("platform"),"telemetry":t,
                  "room_contract":"all rooms read the same local runtime and evidence ledger",
                  "bct66":{"predictor_strands":54,"anchor_knots":9,"group_anchors":3,"total":66,
                    "status":"structural topology; live strand activity requires event-linked strand IDs"}}
                secret=os.environ.get("BCT_MEMORY_VERIFY_KEY")
                state["memory_braid"]=MemoryBraid(self.state_root/"memory-braid",verification_key=secret.encode(),ledger_path=self.state_root/"rooms-evidence.jsonl").status() if secret else {"configured":False,"status":"not configured; no memory admission claim"}
                self._json(200,state); return
            if path=="/api/linux/inventory":
                if platform.system().lower()!="linux":
                    self._json(501,{"error":"Linux inventory endpoint requires a Linux host; no Windows package inventory is substituted"})
                    return
                inventory=collect_linux_inventory()
                raw=json.dumps(inventory,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode("utf-8")
                digest=hashlib.sha256(raw).hexdigest()
                snapshot_id=datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
                snapshot_path=self.state_root/"linux-inventory"/(snapshot_id+".json")
                atomic_write(snapshot_path,raw)
                summary={"snapshot_id":snapshot_id,"sha256":digest,"packages":len(inventory["packages"]),
                         "services":len(inventory["services"]),"listening_sockets":len(inventory["listening_sockets"]),
                         "collection_errors":len(inventory["collection_errors"])}
                with _EVENT_LOCK:
                    self._ledger().append("LINUX_INVENTORY_CAPTURED",summary)
                inventory["evidence"]=summary
                self._json(200,inventory)
                return
            ledger=self._ledger()
            with _EVENT_LOCK:
                verification=ledger.verify(); records=[]
                if ledger.path.exists():
                    for line in ledger.path.read_text(encoding="utf-8").splitlines()[-100:]:
                        if line.strip(): records.append(json.loads(line))
            payload={"ledger":verification,"records":records}
            if path=="/api/proof": payload["fault_injection_enabled"]=os.environ.get("BCT_ENABLE_DEMO_INJECTION")=="1"
            self._json(200,payload)
        except Exception as exc: self._json(503,{"error":type(exc).__name__,"detail":str(exc),"status":"unavailable"})
    def do_POST(self):
        if urlparse(self.path).path!="/api/proof/fault-injection": self._json(404,{"error":"not found"}); return
        expected=os.environ.get("BCT_CONTROL_TOKEN","")
        if not expected or not hmac.compare_digest(self.headers.get("Authorization",""),"Bearer "+expected):
            self._json(401,{"error":"operator authorization required"}); return
        if os.environ.get("BCT_ENABLE_DEMO_INJECTION")!="1": self._json(403,{"error":"controlled fault injection disabled"}); return
        try:
            length=int(self.headers.get("Content-Length","0"))
            if length>1024: self._json(413,{"error":"request too large"}); return
            if length: self.rfile.read(length)
            result=run_fault_injection()
            with _EVENT_LOCK: self._ledger().append("CONTROLLED_FAULT_INJECTION",result)
            self._json(200 if result["passed"] else 500,result)
        except Exception as exc: self._json(500,{"error":type(exc).__name__,"detail":str(exc)})
    def log_message(self,fmt,*args):
        if os.environ.get("BCT_ROOMS_ACCESS_LOG")=="1": super().log_message(fmt,*args)

def main():
    p=argparse.ArgumentParser(description="Run the loopback BCT Computer three-room API")
    p.add_argument("--host",default="127.0.0.1"); p.add_argument("--port",type=int,default=8765); p.add_argument("--fault-demo",action="store_true")
    a=p.parse_args()
    if a.fault_demo:
        import json
        print(json.dumps(run_fault_injection(),indent=2)); return
    if a.host not in ("127.0.0.1","::1","localhost"): p.error("remote bind is blocked by default")
    server=ThreadingHTTPServer((a.host,a.port),BCTRoomsHandler)
    print("BCT Computer rooms API listening on http://"+a.host+":"+str(a.port))
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally: server.server_close()
if __name__=="__main__": main()
