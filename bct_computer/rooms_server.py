"""Local-only three-room BCT Computer dashboard. Read-only; bind to loopback."""
from __future__ import annotations
import argparse, json, os, platform, sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse
from .core import HashChainLedger
from .governor import sample_system
from .memory_pipeline import MemoryBraidPipeline

ROOT=Path(__file__).resolve().parent.parent
DASHBOARD=ROOT/"rooms"/"index.html"
if os.name=="nt":
    DATA_HOME=Path(os.environ.get("LOCALAPPDATA",Path.home()/"AppData"/"Local"))/"JGA"
else:
    DATA_HOME=Path(os.environ.get("XDG_DATA_HOME",Path.home()/".local"/"share"))/"JGA"
DEFAULT_STATE=Path(os.environ.get("BCT_STATE",DATA_HOME/"BCTComputer"/"state"))
DEFAULT_MEMORY=Path(os.environ.get("BCT_MEMORY_ROOT",DATA_HOME/"AVA"/"memory-braid"))

def _json(handler:BaseHTTPRequestHandler,obj:dict,status:int=200)->None:
    data=json.dumps(obj,sort_keys=True,default=str).encode()
    handler.send_response(status); handler.send_header("Content-Type","application/json; charset=utf-8")
    handler.send_header("Cache-Control","no-store"); handler.send_header("Content-Length",str(len(data)))
    handler.end_headers(); handler.wfile.write(data)

def build_state(state_root:Path=DEFAULT_STATE,memory_root:Path=DEFAULT_MEMORY)->dict:
    ledger=HashChainLedger(state_root/"evidence.jsonl")
    try: proof=ledger.verify(); proof["state"]="VERIFIED_LOCAL_HASH_CHAIN"
    except Exception as exc: proof={"valid":False,"state":"LEDGER_ERROR","error":type(exc).__name__}
    pipeline=MemoryBraidPipeline(memory_root)
    events=[]
    for event_path,source in ((state_root/"evidence.jsonl","integrity"),
                              (memory_root/"gate-evidence.jsonl","memory-gates")):
        try:
            for item in HashChainLedger(event_path).read_records(100):
                item.setdefault("source",source); events.append(item)
        except Exception as exc:
            events.append({"source":source,"health":"LEDGER_READ_FAILED","error":type(exc).__name__})
    event_path=state_root/"watchdog-events.jsonl"
    if event_path.is_file():
        try:
            for line in event_path.read_text(encoding="utf-8").splitlines()[-100:]:
                try:
                    item=json.loads(line); item.setdefault("source","watchdog"); events.append(item)
                except json.JSONDecodeError:
                    events.append({"source":"watchdog","health":"MALFORMED_EVENT_LINE"})
        except OSError:
            events.append({"source":"watchdog","health":"EVENT_LOG_UNAVAILABLE"})
    events.sort(key=lambda item:str(item.get("timestamp_utc",item.get("timestamp_ns",""))))
    return {"schema":"bct.rooms.state.v1","platform":platform.platform(),"python":sys.version.split()[0],
            "host":sample_system(),"proof":proof,"memory":{**pipeline.status(),"hot_items":None,"hot_status":"NOT_CONNECTED_TO_LIVE_AVA_PROCESS"},"memory_proof":pipeline.ledger.verify(),
            "events":events,"event_count":len(events),
            "supabase_configured":bool(os.environ.get("SUPABASE_URL") and os.environ.get("SUPABASE_SERVICE_ROLE_KEY")),
            "limitations":["Dashboard is a read-only local view.","The BCT-66 strand drawing is a topology reference, not measured live data flow.",
                           "Local hash-chain verification is not an independent signature or witness."]}

class Handler(BaseHTTPRequestHandler):
    server_version="BCTComputerRooms/0.1"
    def do_GET(self):
        path=urlparse(self.path).path
        if path=="/api/state":
            try: _json(self,build_state())
            except Exception as exc: _json(self,{"error":type(exc).__name__,"message":str(exc)},500)
            return
        if path in ("/","/index.html"):
            try: data=DASHBOARD.read_bytes()
            except OSError: self.send_error(404,"Dashboard file missing"); return
            self.send_response(200); self.send_header("Content-Type","text/html; charset=utf-8")
            self.send_header("Cache-Control","no-store"); self.send_header("Content-Length",str(len(data)))
            self.end_headers(); self.wfile.write(data); return
        self.send_error(404)
    def log_message(self,fmt,*args):
        print("BCT_ROOMS",self.address_string(),fmt%args)

def main():
    parser=argparse.ArgumentParser(description="Serve the read-only BCT three-room dashboard on loopback")
    parser.add_argument("--host",default="127.0.0.1")
    parser.add_argument("--port",type=int,default=8765)
    args=parser.parse_args()
    if args.host not in ("127.0.0.1","::1","localhost"):
        parser.error("Only loopback binding is permitted by this reference server")
    server=ThreadingHTTPServer((args.host,args.port),Handler)
    print(f"BCT three rooms: http://{args.host}:{args.port} (Ctrl+C to stop)")
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally: server.server_close()

if __name__=="__main__": main()
