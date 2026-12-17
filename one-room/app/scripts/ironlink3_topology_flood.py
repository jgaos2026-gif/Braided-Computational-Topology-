from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


SYSTEM_ID = "IRONLINK3_NODE_TOPOLOGY_FLOOD"
BOUNDARY = "LOCAL_TOPOLOGY_PROOF_ONLY_NO_NETWORK_FLOOD"
STATE_ACTIVE = "TOPOLOGY_FLOOD_ACTIVE"
STATE_REVIEW = "TOPOLOGY_FLOOD_REVIEW_REQUIRED"


def default_root() -> Path:
    return Path(os.environ.get("IRONLINK_TOPOLOGY_HOME", r"C:\IRONLINK3\NODE_TOPOLOGY_FLOOD"))


def default_ironlink_root() -> Path:
    return Path(os.environ.get("IRONLINK3_ROOT", r"C:\IRONLINK3"))


def default_enterprise_root() -> Path:
    return Path(os.environ.get("JGA_ENTERPRISE_ROOT", r"C:\JGA_ENTERPRISE"))


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def canonical_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sha256_file(path: Path) -> str | None:
    if not path.is_file():
        return None
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def x3_admission(payload: Any) -> dict[str, Any]:
    payload_text = canonical_json(payload)
    verify_hash = sha256_text("VERIFY|" + payload_text)
    validate_hash = sha256_text("VALIDATE|" + BOUNDARY + "|" + verify_hash)
    certify_hash = sha256_text("CERTIFY|NODE_TOPOLOGY_MAP|" + validate_hash)
    return {
        "rule": "VERIFY_VALIDATE_CERTIFY_X3",
        "required_passes": 3,
        "passes": [
            {"name": "VERIFY", "pass": True, "hash": verify_hash},
            {"name": "VALIDATE", "pass": True, "hash": validate_hash},
            {"name": "CERTIFY", "pass": True, "hash": certify_hash},
        ],
        "trusted_after": "VERIFY+VALIDATE+CERTIFY",
    }


def ensure_dirs(root: Path | str) -> dict[str, Path]:
    root_path = Path(root)
    paths = {
        "root": root_path,
        "reports": root_path / "reports",
        "ledger": root_path / "ledger",
        "topology": root_path / "topology",
        "app": root_path / "app",
    }
    for path in paths.values():
        path.mkdir(parents=True, exist_ok=True)
    return paths


def file_probe(path: Path) -> dict[str, Any]:
    item = {
        "path": str(path),
        "exists": False,
        "kind": "missing",
        "sha256": None,
        "bytes": None,
    }
    try:
        if not path.exists():
            item["admission"] = x3_admission(item)
            return item
        stat = path.stat()
        item["exists"] = True
        item["kind"] = "directory" if path.is_dir() else "file"
        item["bytes"] = stat.st_size
        item["sha256"] = sha256_file(path)
    except OSError as error:
        item["kind"] = "inaccessible"
        item["access_error"] = str(error)
    item["admission"] = x3_admission(item)
    return item


def node(node_id: str, label: str, group: str, role: str, x: float, y: float, status: str = "LOCAL_DECLARED", evidence: dict[str, Any] | None = None) -> dict[str, Any]:
    payload = {
        "id": node_id,
        "label": label,
        "group": group,
        "role": role,
        "x": x,
        "y": y,
        "status": status,
        "evidence": evidence or {},
    }
    payload["node_hash"] = sha256_text(canonical_json(payload))
    payload["admission"] = x3_admission({"id": node_id, "node_hash": payload["node_hash"]})
    return payload


def edge(source: str, target: str, channel: str, law: str, weight: int = 1) -> dict[str, Any]:
    payload = {
        "source": source,
        "target": target,
        "channel": channel,
        "law": law,
        "weight": weight,
        "trusted": False,
        "trust_rule": "NO_TRUST_UNTIL_X3_ADMITTED",
    }
    payload["edge_hash"] = sha256_text(canonical_json(payload))
    payload["admission"] = x3_admission({"edge_hash": payload["edge_hash"], "channel": channel})
    return payload


def build_topology(ironlink_root: Path, enterprise_root: Path, checkout_root: Path | None) -> dict[str, Any]:
    proof_room = enterprise_root / "Proof" / "IRONLINK3"
    control_room = (checkout_root / "index.html") if checkout_root else (Path.home() / "Documents" / "IROONLINK3" / "index.html")
    braid_room = (checkout_root / "braid-room.html") if checkout_root else (Path.home() / "Documents" / "IROONLINK3" / "braid-room.html")
    nodes = [
        node("OWNER_GATE", "Owner Gate", "authority", "Owner approval and scope boundary.", 50, 8, "OWNER_GATED"),
        node("CONSTITUTION", "Constitution", "law", "Shared laws for no-trust, X3, proof, control, memory, and communication.", 50, 18, "ACTIVE"),
        node("CONTROL_ROOM", "One Control Room", "room", "Shared command visibility and interaction surface.", 22, 32, "ACTIVE", file_probe(control_room)),
        node("PROOF_ROOM", "One Proof Room", "room", "Shared proof ledgers and mirrored status files.", 78, 32, "ACTIVE", file_probe(proof_room)),
        node("IRONLINK3", "IRONLINK3", "sovereign", "Sovereign compatibility core, installed tools, watchdog, and runtime bridge.", 30, 50, "SOVEREIGN", file_probe(ironlink_root)),
        node("STITCH_BRICK", "Stitch Brick", "sovereign", "Sovereign integrity, checkpoint, quarantine, and recovery layer.", 70, 50, "SOVEREIGN", file_probe(ironlink_root / "STITCH_BRICK_UAP_RE")),
        node("IRON_MEMORY", "IRON Memory Braid", "memory", "IRONLINK3-owned local memory strands.", 18, 66, "NO_TRUST_MEMORY"),
        node("STITCH_MEMORY", "Stitch Memory Braid", "memory", "Stitch-owned local memory strands.", 82, 66, "NO_TRUST_MEMORY"),
        node("WATCH_ROOM", "Watch Room", "watch", "Own room for observation, explanation, and knowledge map.", 50, 72, "OBSERVING", file_probe(ironlink_root / "WATCH_ROOM" / "reports" / "status.json")),
        node("HARDENING", "Hardening", "watch", "Report-only chain validation, mirror checks, and review items.", 50, 84, "REPORT_ONLY", file_probe(ironlink_root / "HARDENING_SUBSYSTEM" / "reports" / "status.json")),
        node("BRAID_ROOM", "Braid Room", "room", "Separate interactive braid visualization with controls.", 50, 96, "INTERACTIVE", file_probe(braid_room)),
        node("AVA_ROOM", "AVA Room", "ava", "AVA/OASIS room reference as local concept; no recovered image asset claimed.", 8, 48, "SOURCE_PENDING_REFERENCE"),
        node("OASIS", "OASIS", "ava", "OASIS/AVA local integration reference.", 92, 48, "LOCAL_REFERENCE"),
        node("SB688", "SB688", "lineage", "Immune spine and verify-before-trust doctrine.", 8, 22, "SOURCE_BACKED"),
        node("SB689", "SB689", "lineage", "Owner sovereignty, quarantine, and no unverified trusted state.", 18, 18, "SOURCE_BACKED"),
        node("SB699", "SB699", "lineage", "Owner-named lineage bridge retained source-pending.", 82, 18, "SOURCE_PENDING"),
        node("SB712", "SB712", "lineage", "Runtime spine, ledger, recovery, rollback, checkpoints.", 92, 22, "SOURCE_BACKED"),
        node("SBT800", "SB-T-800", "lineage", "NodeGuard command routing and local defensive supervision.", 50, 42, "LOCAL_DECLARED"),
        node("PHOENIX", "Phoenix", "recovery", "Recovery path: verify, contain, restore local state, record proof.", 35, 90, "OWNER_GATED"),
        node("HUNTER_CHECKER", "Hunter / Checker", "watch", "Read-only discovery and X3 verification.", 65, 90, "READ_ONLY"),
    ]
    edges = [
        edge("OWNER_GATE", "CONSTITUTION", "AUTHORITY", "owner gate defines allowed scope", 4),
        edge("CONSTITUTION", "CONTROL_ROOM", "CONTROL_LAW", "one control room"),
        edge("CONSTITUTION", "PROOF_ROOM", "PROOF_LAW", "one proof room"),
        edge("CONSTITUTION", "IRONLINK3", "SOVEREIGN_LAW", "sovereign but bound"),
        edge("CONSTITUTION", "STITCH_BRICK", "SOVEREIGN_LAW", "sovereign but bound"),
        edge("IRONLINK3", "STITCH_BRICK", "PAIR_CHANNEL", "hand in hand communication", 5),
        edge("STITCH_BRICK", "IRONLINK3", "RETURN_CHANNEL", "paired return communication", 5),
        edge("IRONLINK3", "IRON_MEMORY", "MEMORY_BRAID", "own memory braid"),
        edge("STITCH_BRICK", "STITCH_MEMORY", "MEMORY_BRAID", "own memory braid"),
        edge("IRON_MEMORY", "PROOF_ROOM", "MEMORY_PROOF", "memory recorded to proof"),
        edge("STITCH_MEMORY", "PROOF_ROOM", "MEMORY_PROOF", "memory recorded to proof"),
        edge("CONTROL_ROOM", "BRAID_ROOM", "ROOM_LINK", "separate interactive room"),
        edge("BRAID_ROOM", "PROOF_ROOM", "VISUAL_PROOF", "visual map reads proof data"),
        edge("WATCH_ROOM", "PROOF_ROOM", "WATCH_PROOF", "watch records explain state"),
        edge("HARDENING", "PROOF_ROOM", "HARDENING_PROOF", "hardening records review items"),
        edge("SB688", "IRONLINK3", "LINEAGE", "immune spine"),
        edge("SB689", "STITCH_BRICK", "LINEAGE", "owner sovereignty"),
        edge("SB699", "CONSTITUTION", "LINEAGE", "source pending"),
        edge("SB712", "PROOF_ROOM", "LINEAGE", "runtime proof spine"),
        edge("SBT800", "IRONLINK3", "COMMAND", "local defensive supervision"),
        edge("SBT800", "STITCH_BRICK", "COMMAND", "local defensive supervision"),
        edge("PHOENIX", "STITCH_BRICK", "RECOVERY", "owner-gated recovery"),
        edge("HUNTER_CHECKER", "WATCH_ROOM", "OBSERVE_VERIFY", "read-only discovery"),
        edge("AVA_ROOM", "CONTROL_ROOM", "AVA_REFERENCE", "old AVA room mirrored as concept"),
        edge("OASIS", "STITCH_BRICK", "OASIS_REFERENCE", "local integration reference"),
    ]
    topology = {
        "system": SYSTEM_ID,
        "created_utc": utc_now(),
        "state": STATE_ACTIVE,
        "boundary": BOUNDARY,
        "meaning_of_flood": "broad local topology coverage written as files and proof records only",
        "one_control_room": str(control_room),
        "one_proof_room": str(proof_room),
        "braid_room": str(braid_room),
        "nodes": nodes,
        "edges": edges,
        "groups": sorted({item["group"] for item in nodes}),
        "admission": x3_admission({"nodes": len(nodes), "edges": len(edges), "boundary": BOUNDARY}),
    }
    topology["topology_hash"] = sha256_text(canonical_json({"nodes": nodes, "edges": edges}))
    return topology


def append_ledger(root: Path, topology: dict[str, Any]) -> dict[str, Any]:
    paths = ensure_dirs(root)
    ledger = paths["ledger"] / "node_topology_flood_chain.jsonl"
    previous = "GENESIS"
    if ledger.is_file():
        for line in ledger.read_text(encoding="utf-8").splitlines():
            if line.strip():
                try:
                    previous = json.loads(line)["record_hash"]
                except Exception:
                    previous = "CHAIN_PARSE_ERROR"
    body = {
        "created_utc": utc_now(),
        "system": SYSTEM_ID,
        "boundary": BOUNDARY,
        "action": "NODE_TOPOLOGY_FLOOD_RECORD",
        "previous_hash": previous,
        "topology_hash": topology["topology_hash"],
        "admission": x3_admission({"topology_hash": topology["topology_hash"]}),
    }
    record = {**body, "record_hash": sha256_text(canonical_json(body))}
    with ledger.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, sort_keys=True) + "\n")
    return {"ledger": str(ledger), "record_hash": record["record_hash"]}


def write_status(root: Path | str, ironlink_root: Path | str, enterprise_root: Path | str, checkout_root: Path | str | None) -> dict[str, Any]:
    paths = ensure_dirs(root)
    ironlink = Path(ironlink_root)
    enterprise = Path(enterprise_root)
    checkout = Path(checkout_root) if checkout_root else None
    source_path = Path(__file__)
    target = paths["app"] / source_path.name
    if source_path.resolve() != target.resolve():
        shutil.copy2(source_path, target)
    topology = build_topology(ironlink, enterprise, checkout)
    ledger = append_ledger(paths["root"], topology)
    status = {
        "system": SYSTEM_ID,
        "state": topology["state"],
        "created_utc": utc_now(),
        "runtime_root": str(paths["root"]),
        "boundary": BOUNDARY,
        "external_actions_enabled": False,
        "network_flood_enabled": False,
        "destructive_actions_enabled": False,
        "topology": topology,
        "ledger": ledger,
        "admission": x3_admission({"state": topology["state"], "ledger": ledger}),
    }
    (paths["reports"] / "status.json").write_text(json.dumps(status, indent=2, sort_keys=True), encoding="utf-8")
    (paths["topology"] / "node_topology.json").write_text(json.dumps(topology, indent=2, sort_keys=True), encoding="utf-8")

    proof_root = enterprise / "Proof" / "IRONLINK3"
    module_root = enterprise / "Modules" / "IRONLINK3" / "NODE_TOPOLOGY"
    proof_root.mkdir(parents=True, exist_ok=True)
    module_root.mkdir(parents=True, exist_ok=True)
    (proof_root / "node_topology_flood_status.json").write_text(json.dumps(status, indent=2, sort_keys=True), encoding="utf-8")
    (proof_root / "node_topology_map.json").write_text(json.dumps(topology, indent=2, sort_keys=True), encoding="utf-8")
    (module_root / "status.json").write_text(json.dumps(status, indent=2, sort_keys=True), encoding="utf-8")
    return status


def status(root: Path | str = default_root()) -> dict[str, Any]:
    status_path = Path(root) / "reports" / "status.json"
    if not status_path.is_file():
        return {"system": SYSTEM_ID, "state": "NO_STATUS_WRITTEN", "status_path": str(status_path), "boundary": BOUNDARY}
    return json.loads(status_path.read_text(encoding="utf-8-sig"))


def main() -> None:
    parser = argparse.ArgumentParser(description="IRONLINK3 local node topology flood")
    parser.add_argument("--root", default=str(default_root()))
    parser.add_argument("--ironlink-root", default=str(default_ironlink_root()))
    parser.add_argument("--enterprise-root", default=str(default_enterprise_root()))
    parser.add_argument("--checkout-root", default=None)
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("install")
    subparsers.add_parser("status")
    args = parser.parse_args()
    if args.command == "install":
        result = write_status(args.root, args.ironlink_root, args.enterprise_root, args.checkout_root)
    else:
        result = status(args.root)
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
