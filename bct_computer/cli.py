import argparse, json, platform, sys
from pathlib import Path
from .core import IntegrityStore

def main():
    p=argparse.ArgumentParser(prog="bct-computer"); sub=p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status")
    for name in ("enroll", "scan"):
        q=sub.add_parser(name); q.add_argument("--root", required=True, type=Path); q.add_argument("--state", required=True, type=Path)
    a=p.parse_args()
    if a.cmd == "status":
        result={"platform":platform.platform(),"python":sys.version,"note":"Read-only status; no privileged Windows changes."}; print(json.dumps(result, indent=2)); return 0
    store=IntegrityStore(a.root,a.state)
    if a.cmd == "enroll": print(json.dumps({"files":len(store.enroll()["files"])}, indent=2)); return 0
    findings=store.scan(); print(json.dumps(findings, indent=2)); return 1 if any(x["status"] != "OK" for x in findings) else 0

if __name__ == "__main__": raise SystemExit(main())
