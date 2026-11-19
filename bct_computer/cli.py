import argparse
import json
import platform
import sys
from pathlib import Path

from .core import HashChainLedger, IntegrityStore
from .topology import BraidWord, verify_artin_relations


def _parse_crossing(value: str) -> tuple[int, int]:
    try:
        index_text, sign_text = value.split(":", 1)
        index, sign = int(index_text), int(sign_text)
    except (ValueError, AttributeError) as exc:
        raise argparse.ArgumentTypeError(
            "crossing must use INDEX:SIGN, e.g. 1:1 or 2:-1"
        ) from exc
    if sign not in (-1, 1):
        raise argparse.ArgumentTypeError("crossing sign must be +1 or -1")
    return index, sign


def main():
    p = argparse.ArgumentParser(prog="bct-computer")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status", help="Control Room: read-only machine snapshot")
    sub.add_parser("proof", help="Proof Room: verify local evidence ledger")
    sub.add_parser("braid", help="Braid Room: show tier policy and storage paths")
    topology = sub.add_parser(
        "topology",
        help="Proof Room: check bounded Artin braid relations and inspect a braid word",
    )
    topology.add_argument("--strands", required=True, type=int)
    topology.add_argument(
        "--crossing", action="append", type=_parse_crossing, default=[],
        help="ordered crossing INDEX:SIGN; repeat per crossing",
    )
    for name in ("enroll", "scan"):
        q = sub.add_parser(name)
        q.add_argument("--root", required=True, type=Path)
        q.add_argument("--state", required=True, type=Path)
    a = p.parse_args()

    if a.cmd == "status":
        print(json.dumps({
            "platform": platform.platform(), "python": sys.version,
            "mode": "read-only reference runtime",
        }, indent=2))
        return 0
    if a.cmd == "proof":
        import os
        path = Path(os.environ.get(
            "BCT_STATE",
            Path.home() / "AppData" / "Local" / "JGA" / "BCTComputer" / "state",
        ))
        result = HashChainLedger(path / "evidence.jsonl").verify()
        print(json.dumps({"ledger_path": str(path / "evidence.jsonl"), **result}, indent=2))
        return 0
    if a.cmd == "braid":
        import os
        root = Path(os.environ.get(
            "BCT_ROOT", Path.home() / "AppData" / "Local" / "JGA" / "BCTComputer"
        ))
        print(json.dumps({
            "HOT": "bounded in-process working set (RAM)",
            "WARM": "staged dependencies and indexes (SSD)",
            "COLD": "snapshots, manifests and evidence (SSD/external media)",
            "root": str(root),
            "status": "policy view only; no automatic tier migration enabled",
        }, indent=2))
        return 0
    if a.cmd == "topology":
        try:
            word = BraidWord(a.strands, tuple(a.crossing))
            checks = verify_artin_relations(a.strands)
            print(json.dumps({
                "mode": "analysis-only; no trust promotion or state mutation",
                "artin_relation_checks": checks,
                "braid_word": word.exact_word_encoding(),
                "artin_action": word.action_encoding(),
            }, indent=2))
            return 0 if checks["valid"] else 1
        except ValueError as exc:
            print(json.dumps({"valid": False, "error": str(exc)}, indent=2), file=sys.stderr)
            return 2

    store = IntegrityStore(a.root, a.state)
    if a.cmd == "enroll":
        print(json.dumps({"files": len(store.enroll()["files"])}, indent=2))
        return 0
    findings = store.scan()
    print(json.dumps(findings, indent=2))
    return 1 if any(x["status"] != "OK" for x in findings) else 0


if __name__ == "__main__":
    raise SystemExit(main())
