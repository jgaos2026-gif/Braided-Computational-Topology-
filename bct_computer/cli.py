import argparse, json, platform, sys
from pathlib import Path
from .core import HashChainLedger, IntegrityStore

def main():
    p=argparse.ArgumentParser(prog="bct-computer"); sub=p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status", help="Control Room: read-only machine snapshot")
    sub.add_parser("proof", help="Proof Room: verify local evidence ledger")
    sub.add_parser("braid", help="Braid Room: show tier policy and storage paths")
    for name in ("enroll", "scan"):
        q=sub.add_parser(name); q.add_argument("--root", required=True, type=Path); q.add_argument("--state", required=True, type=Path)
        if name == "enroll":
            q.add_argument("--approve-rebaseline", action="store_true", help="Approve replacement of an existing baseline")
            q.add_argument("--reason", default="", help="Required audit reason when replacing a baseline")
    a=p.parse_args()
    if a.cmd == "status":
        print(json.dumps({"platform":platform.platform(),"python":sys.version,"mode":"read-only reference runtime"}, indent=2)); return 0
    if a.cmd == "proof":
        import os
        path=Path(os.environ.get("BCT_STATE", Path.home()/"AppData"/"Local"/"JGA"/"BCTComputer"/"state"))
        result=HashChainLedger(path/"evidence.jsonl").verify(); print(json.dumps({"ledger_path":str(path/"evidence.jsonl"),**result}, indent=2)); return 0
    if a.cmd == "braid":
        import os
        root=Path(os.environ.get("BCT_ROOT", Path.home()/"AppData"/"Local"/"JGA"/"BCTComputer"))
        print(json.dumps({"HOT":"bounded in-process working set (RAM)","WARM":"staged dependencies and indexes (SSD)","COLD":"snapshots, manifests and evidence (SSD/external media)","root":str(root),"status":"policy view only; no automatic tier migration enabled"}, indent=2)); return 0
    store=IntegrityStore(a.root,a.state)
    if a.cmd == "enroll":
        result = store.enroll(approved=a.approve_rebaseline, reason=a.reason)
        print(json.dumps({"files":len(result["files"]), "baseline_replaced": bool(a.approve_rebaseline)}, indent=2)); return 0
    findings=store.scan(); print(json.dumps(findings, indent=2)); return 1 if any(x["status"] != "OK" for x in findings) else 0

if __name__ == "__main__": raise SystemExit(main())
