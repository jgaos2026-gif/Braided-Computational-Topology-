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

def _security_headers(handler: BaseHTTPRequestHandler) -> None:
    handler.send_header("X-Content-Type-Options", "nosniff")
    handler.send_header("X-Frame-Options", "DENY")
    handler.send_header("Referrer-Policy", "no-referrer")
    handler.send_header(
        "Content-Security-Policy",
        "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; "
        "connect-src 'self'; img-src 'self' data:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'",
    )


def _json(handler: BaseHTTPRequestHandler, obj: dict, status: int = 200) -> None:
    data = json.dumps(obj, sort_keys=True, default=str).encode()
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Cache-Control", "no-store")
    handler.send_header("Content-Length", str(len(data)))
    _security_headers(handler)
    handler.end_headers()
    handler.wfile.write(data)


def build_state(state_root: Path = DEFAULT_STATE, memory_root: Path = DEFAULT_MEMORY) -> dict:
    state_root, memory_root = Path(state_root), Path(memory_root)
    ledger = HashChainLedger(state_root / "evidence.jsonl")
    try:
        proof = ledger.verify()
        proof["state"] = (
            "VERIFIED_LOCAL_HASH_CHAIN" if proof["records"] else "EMPTY_NO_EVIDENCE"
        )
    except Exception as exc:
        proof = {"valid": False, "state": "LEDGER_ERROR", "error": type(exc).__name__}

    try:
        pipeline = MemoryBraidPipeline(memory_root)
        memory_status = pipeline.status()
        memory_proof = pipeline.ledger.verify()
        memory_proof["state"] = (
            "VERIFIED_LOCAL_HASH_CHAIN" if memory_proof["records"] else "EMPTY_NO_EVIDENCE"
        )
    except Exception as exc:
        memory_status = {
            "hot_items": 0, "warm_pockets": 0, "cold_objects": 0,
            "quarantined": 0, "gate_events": 0,
        }
        memory_proof = {"valid": False, "state": "MEMORY_STORE_ERROR", "error": type(exc).__name__}

    events = []
    for event_path, source in (
        (state_root / "evidence.jsonl", "integrity"),
        (memory_root / "gate-evidence.jsonl", "memory-gates"),
    ):
        try:
            for item in HashChainLedger(event_path).read_records(100):
                item.setdefault("source", source)
                events.append(item)
        except Exception as exc:
            events.append({"source": source, "health": "LEDGER_READ_FAILED", "error": type(exc).__name__})

    event_path = state_root / "watchdog-events.jsonl"
    if event_path.is_symlink():
        events.append({"source": "watchdog", "health": "EVENT_LOG_UNSAFE"})
    elif event_path.is_file():
        try:
            for line in event_path.read_text(encoding="utf-8").splitlines()[-100:]:
                try:
                    item = json.loads(line)
                    item.setdefault("source", "watchdog")
                    events.append(item)
                except json.JSONDecodeError:
                    events.append({"source": "watchdog", "health": "MALFORMED_EVENT_LINE"})
        except OSError as exc:
            events.append({"source": "watchdog", "health": "EVENT_LOG_UNAVAILABLE", "error": type(exc).__name__})

    events.sort(key=lambda item: str(item.get("timestamp_utc", item.get("timestamp_ns", ""))))
    try:
        host = sample_system()
        host_status = "OBSERVED" if host.get("memory", {}).get("available_bytes") is not None else "DEGRADED"
    except Exception as exc:
        host = {"error": type(exc).__name__}
        host_status = "UNKNOWN"

    watchdog_events = [item for item in events if item.get("source") == "watchdog"]
    watchdog_status = (
        "SAFE_MODE" if any(item.get("safe_mode") is True for item in watchdog_events)
        else "OBSERVED" if watchdog_events else "NOT_OBSERVED"
    )
    readiness = {
        "overall": "NOT_READY",
        "domains": {
            "host_telemetry": host_status,
            "integrity_ledger": "VERIFIED" if proof.get("valid") and proof.get("records", 0) else "NO_EVIDENCE_OR_FAULT",
            "memory_gate_ledger": "VERIFIED" if memory_proof.get("valid") and memory_proof.get("records", 0) else "NO_EVIDENCE_OR_FAULT",
            "watchdog": watchdog_status,
            "admission": "PARTIAL_METADATA_AND_DIGEST_GATES",
            "containment": "NOT_IMPLEMENTED_IN_BCT_COMPUTER",
            "independent_sb712_witness": "NOT_IMPLEMENTED",
            "phoenix_recovery": "PARTIAL_LOCAL_OPERATOR_APPROVED_RESTORE",
            "upload_healing": "NOT_IMPLEMENTED",
            "authenticated_remote_operator_controls": "NOT_IMPLEMENTED",
        },
        "rule": "NOT_READY remains until required authorization, containment, independent witness, and recovery gates are implemented and validated",
    }
    return {
        "schema": "bct.rooms.state.v1",
        "platform": platform.platform(),
        "python": sys.version.split()[0],
        "host": host,
        "proof": proof,
        "memory": {**memory_status, "hot_items": None, "hot_status": "NOT_CONNECTED_TO_LIVE_AVA_PROCESS"},
        "memory_proof": memory_proof,
        "events": events,
        "event_count": len(events),
        "readiness": readiness,
        "supabase_configured": bool(os.environ.get("SUPABASE_URL") and os.environ.get("SUPABASE_SERVICE_ROLE_KEY")),
        "limitations": [
            "Dashboard is a read-only local view.",
            "The BCT-66 strand drawing is a topology reference, not measured live data flow.",
            "Local hash-chain verification is not an independent signature or witness.",
            "Ready Guard reports NOT_READY while required containment, independent witness, and governed recovery gates are incomplete.",
        ],
    }

class Handler(BaseHTTPRequestHandler):
    server_version="BCTComputerRooms"
    sys_version=""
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
            _security_headers(self)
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
