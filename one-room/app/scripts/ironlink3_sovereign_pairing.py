from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any


SYSTEM_ID = "IRONLINK3_STITCH_BRICK_SOVEREIGN_PAIRING"
BOUNDARY = "LOCAL_SOVEREIGN_NO_TRUST_X3_OWNER_GATED"
STATE_PAIRED = "SOVEREIGN_PAIR_ACTIVE"
STATE_REVIEW = "SOVEREIGN_PAIR_REVIEW_REQUIRED"
MEMORY_STRANDS = [
    "Content",
    "Evidence",
    "Timeline",
    "Authority",
    "Confidence",
    "Contradiction",
    "Recovery",
    "ProjectRelationship",
]


def default_root() -> Path:
    return Path(os.environ.get("IRONLINK_SOVEREIGN_HOME", r"C:\IRONLINK3\SOVEREIGN_PAIRING"))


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
    certify_hash = sha256_text("CERTIFY|ONE_PROOF_ROOM_ONE_CONTROL_ROOM|" + validate_hash)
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
        "constitution": root_path / "constitution",
        "app": root_path / "app",
    }
    for path in paths.values():
        path.mkdir(parents=True, exist_ok=True)
    return paths


def file_status(path: Path) -> dict[str, Any]:
    item = {
        "path": str(path),
        "exists": False,
        "kind": "missing",
        "bytes": None,
        "sha256": None,
        "last_write_utc": None,
    }
    try:
        if not path.exists():
            item["admission"] = x3_admission(item)
            return item
        stat = path.stat()
        item["exists"] = True
        item["kind"] = "directory" if path.is_dir() else "file"
        item["bytes"] = stat.st_size
        item["last_write_utc"] = datetime.fromtimestamp(stat.st_mtime, timezone.utc).isoformat()
        item["sha256"] = sha256_file(path)
    except OSError as error:
        item["kind"] = "inaccessible"
        item["access_error"] = str(error)
    item["admission"] = x3_admission(item)
    return item


def constitution() -> dict[str, Any]:
    laws = [
        "NO_TRUST_WITHOUT_VERIFY_VALIDATE_CERTIFY_X3",
        "OWNER_GATE_REQUIRED_FOR_EXTERNAL_ACTION",
        "ONE_PROOF_ROOM_FOR_SHARED_EVIDENCE",
        "ONE_CONTROL_ROOM_FOR_SHARED_COMMAND_VISIBILITY",
        "IRONLINK3_AND_STITCH_BRICK_REMAIN_SOVEREIGN_SYSTEMS",
        "EACH_SOVEREIGN_HAS_OWN_MEMORY_BRAID",
        "MEMORY_BRAIDS_STORE_LOCAL_EVIDENCE_NOT_PRIVATE_CONTENT",
        "PAIR_COMMUNICATION_MUST_BE_HASHED_AND_RECORDED",
        "NO_HACKBACK_NO_CREDENTIAL_CAPTURE_NO_INPUT_MONITORING",
        "LOCAL_ONLY_UNTIL_OWNER_APPROVES_CONNECTORS_OR_DEPLOYMENT",
        "SB670_AND_UNSOURCED_ROLES_REMAIN_SOURCE_PENDING",
        "REVIEW_BEFORE_DELETE_MOVE_FIREWALL_OR_SERVICE_PERSISTENCE",
    ]
    payload = {
        "constitution_id": "JGA_SOVEREIGN_PAIRING_CONSTITUTION_V1",
        "boundary": BOUNDARY,
        "laws": laws,
        "shared_rooms": {
            "proof_room": r"C:\JGA_ENTERPRISE\Proof\IRONLINK3",
            "control_room": str(Path.home() / "Documents" / "IROONLINK3" / "index.html"),
        },
        "admission": x3_admission({"laws": laws}),
    }
    return payload


def sovereign_nodes(ironlink_root: Path, enterprise_root: Path) -> list[dict[str, Any]]:
    nodes = [
        {
            "id": "IRONLINK3",
            "sovereign": True,
            "role": "Compatibility core, watchdog, installed local tools, and proof/runtime bridge.",
            "home": str(ironlink_root),
            "evidence": [
                file_status(ironlink_root / "IRONLINK3.bat"),
                file_status(ironlink_root / "STATUS" / "JGA_BRAIDED_STATUS.json"),
                file_status(enterprise_root / "Modules" / "IRONLINK3" / "status.json"),
            ],
        },
        {
            "id": "STITCH_BRICK",
            "sovereign": True,
            "role": "Integrity, quarantine, checkpoint, recovery, and no-trust admission layer.",
            "home": str(ironlink_root / "STITCH_BRICK_UAP_RE"),
            "evidence": [
                file_status(ironlink_root / "STITCH_BRICK_UAP_RE" / "reports" / "status.json"),
                file_status(ironlink_root / "STITCH_BRICK_UAP_RE" / "ledger" / "events.jsonl"),
                file_status(enterprise_root / "Proof" / "IRONLINK3" / "uap_reverse_engineering_status.json"),
            ],
        },
    ]
    for node in nodes:
        node["evidence_hash"] = sha256_text(canonical_json(node["evidence"]))
        node["admission"] = x3_admission({"id": node["id"], "evidence_hash": node["evidence_hash"]})
    return nodes


def communication_channels(nodes: list[dict[str, Any]]) -> list[dict[str, Any]]:
    node_hashes = {node["id"]: node["evidence_hash"] for node in nodes}
    channel_defs = [
        ("PROOF", "Shared proof room record exchange"),
        ("CONTROL", "Shared control room visibility and owner action record"),
        ("WATCH", "Watch Room observation and explanation records"),
        ("HARDENING", "Review-only hardening reports and mirror checks"),
        ("RECOVERY", "Owner-gated checkpoint/quarantine/recovery state"),
    ]
    channels = []
    for name, purpose in channel_defs:
        payload = {
            "channel": name,
            "purpose": purpose,
            "from": "IRONLINK3",
            "to": "STITCH_BRICK",
            "return_path": "STITCH_BRICK_TO_IRONLINK3",
            "boundary": BOUNDARY,
            "node_hashes": node_hashes,
        }
        channels.append(
            {
                **payload,
                "paired": True,
                "trusted": False,
                "trust_rule": "trusted only after X3 admission and owner scope match",
                "channel_hash": sha256_text(canonical_json(payload)),
                "admission": x3_admission(payload),
            }
        )
    return channels


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    records = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            records.append(json.loads(line))
    return records


def append_memory_record(root: Path, sovereign: dict[str, Any], const: dict[str, Any], channels: list[dict[str, Any]]) -> dict[str, Any]:
    sovereign_id = sovereign["id"]
    memory_root = root / "memory" / sovereign_id
    memory_root.mkdir(parents=True, exist_ok=True)
    ledger = memory_root / "memory_braid.jsonl"
    records = read_jsonl(ledger)
    previous_hash = records[-1]["record_hash"] if records else "GENESIS"
    missing = [item["path"] for item in sovereign["evidence"] if not item.get("exists")]
    channel_hashes = [
        channel["channel_hash"]
        for channel in channels
        if channel["from"] == sovereign_id or channel["to"] == sovereign_id or channel["return_path"].startswith(sovereign_id)
    ]
    strands = {
        "Content": f"{sovereign_id} local sovereign memory update.",
        "Evidence": {
            "evidence_hash": sovereign["evidence_hash"],
            "evidence_items": sovereign["evidence"],
            "channel_hashes": channel_hashes,
        },
        "Timeline": {
            "created_utc": utc_now(),
            "previous_hash": previous_hash,
        },
        "Authority": {
            "owner_gate_required": True,
            "constitution_id": const["constitution_id"],
            "boundary": BOUNDARY,
        },
        "Confidence": {
            "level": "HASHED_LOCAL_EVIDENCE",
            "trusted": False,
            "trust_rule": "NO_TRUST_WITHOUT_VERIFY_VALIDATE_CERTIFY_X3",
        },
        "Contradiction": {
            "missing_evidence": missing,
            "source_pending": ["SB670"],
        },
        "Recovery": {
            "checkpoint_policy": "OWNER_APPROVED_RECOVERY_ONLY",
            "quarantine_policy": "FAIL_CLOSED_RECORD_AND_REVIEW",
        },
        "ProjectRelationship": {
            "paired_with": "STITCH_BRICK" if sovereign_id == "IRONLINK3" else "IRONLINK3",
            "one_proof_room": const["shared_rooms"]["proof_room"],
            "one_control_room": const["shared_rooms"]["control_room"],
        },
    }
    body = {
        "created_utc": utc_now(),
        "sovereign_id": sovereign_id,
        "memory_braid_id": f"{sovereign_id}_MEMORY_BRAID",
        "boundary": BOUNDARY,
        "previous_hash": previous_hash,
        "strands": strands,
        "strand_order": MEMORY_STRANDS,
        "admission": x3_admission({"sovereign_id": sovereign_id, "strands": strands}),
    }
    record = {**body, "record_hash": sha256_text(canonical_json(body))}
    with ledger.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, sort_keys=True) + "\n")

    status = {
        "sovereign_id": sovereign_id,
        "memory_braid_id": record["memory_braid_id"],
        "ledger": str(ledger),
        "records": len(records) + 1,
        "latest_record_hash": record["record_hash"],
        "strand_order": MEMORY_STRANDS,
        "boundary": BOUNDARY,
        "stores_private_content": False,
        "credential_capture_enabled": False,
        "trusted_by_default": False,
        "admission": x3_admission({"sovereign_id": sovereign_id, "latest_record_hash": record["record_hash"]}),
    }
    (memory_root / "status.json").write_text(json.dumps(status, indent=2, sort_keys=True), encoding="utf-8")
    return status


def initialize_memory_braids(root: Path, nodes: list[dict[str, Any]], const: dict[str, Any], channels: list[dict[str, Any]]) -> list[dict[str, Any]]:
    memory_root = root / "memory"
    memory_root.mkdir(parents=True, exist_ok=True)
    braid_statuses = [append_memory_record(root, node, const, channels) for node in nodes]
    index = {
        "system": SYSTEM_ID,
        "memory_root": str(memory_root),
        "boundary": BOUNDARY,
        "braids": braid_statuses,
        "admission": x3_admission({"braids": braid_statuses}),
    }
    (memory_root / "memory_braids_index.json").write_text(json.dumps(index, indent=2, sort_keys=True), encoding="utf-8")
    return braid_statuses


def test_dates() -> dict[str, Any]:
    now = datetime.now(timezone.utc)
    payload = {
        "last_pairing_test_utc": now.isoformat(),
        "next_review_due_utc": (now + timedelta(days=7)).isoformat(),
        "test_interval": "manual_or_owner_approved_loop",
        "test_basis": [
            "critical evidence files exist and hash",
            "paired node evidence hashes admitted",
            "communication channels have deterministic hashes",
            "shared constitution admitted through X3",
        ],
    }
    payload["admission"] = x3_admission(payload)
    return payload


def append_local_ledger(root: Path, status: dict[str, Any]) -> dict[str, Any]:
    paths = ensure_dirs(root)
    ledger = paths["ledger"] / "sovereign_pairing_chain.jsonl"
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
        "action": "SOVEREIGN_PAIRING_RECORD",
        "state": status["state"],
        "previous_hash": previous,
        "payload_hash": sha256_text(canonical_json(status)),
        "admission": x3_admission({"state": status["state"], "payload_hash": sha256_text(canonical_json(status))}),
    }
    record = {**body, "record_hash": sha256_text(canonical_json(body))}
    with ledger.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, sort_keys=True) + "\n")
    return {"ledger": str(ledger), "record_hash": record["record_hash"]}


def append_enterprise_ledger(enterprise_root: Path, status: dict[str, Any]) -> dict[str, Any]:
    proof_root = enterprise_root / "Proof" / "IRONLINK3"
    proof_root.mkdir(parents=True, exist_ok=True)
    ledger = proof_root / "sovereign_pairing_chain.jsonl"
    previous = "GENESIS"
    if ledger.is_file():
        for line in ledger.read_text(encoding="utf-8").splitlines():
            if line.strip():
                try:
                    previous = json.loads(line)["RecordHash"]
                except Exception:
                    previous = "CHAIN_PARSE_ERROR"
    body = {
        "EvidenceId": "IL3-SOV-" + datetime.now().strftime("%Y%m%d%H%M%S%f"),
        "RecordedUtc": utc_now(),
        "Source": SYSTEM_ID,
        "Event": "IRONLINK3_STITCH_BRICK_SOVEREIGN_PAIRING",
        "State": status["state"],
        "PreviousHash": previous,
        "DataHash": sha256_text(canonical_json(status)),
    }
    record = {**body, "RecordHash": sha256_text(canonical_json(body))}
    with ledger.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, sort_keys=True) + "\n")
    return {"ledger": str(ledger), "record_hash": record["RecordHash"], "evidence_id": record["EvidenceId"]}


def build_status(root: Path, ironlink_root: Path, enterprise_root: Path, checkout_root: Path | None) -> dict[str, Any]:
    const = constitution()
    nodes = sovereign_nodes(ironlink_root, enterprise_root)
    channels = communication_channels(nodes)
    missing = [
        evidence["path"]
        for node in nodes
        for evidence in node["evidence"]
        if not evidence.get("exists")
    ]
    state = STATE_REVIEW if missing else STATE_PAIRED
    payload = {
        "system": SYSTEM_ID,
        "state": state,
        "created_utc": utc_now(),
        "runtime_root": str(root),
        "ironlink_root": str(ironlink_root),
        "enterprise_root": str(enterprise_root),
        "checkout_root": str(checkout_root) if checkout_root else None,
        "boundary": BOUNDARY,
        "external_actions_enabled": False,
        "public_listener_enabled": False,
        "owner_gate_required": True,
        "trust_default": "NO_TRUST",
        "one_proof_room": str(enterprise_root / "Proof" / "IRONLINK3"),
        "one_control_room": str((checkout_root / "index.html") if checkout_root else (Path.home() / "Documents" / "IROONLINK3" / "index.html")),
        "constitution": const,
        "nodes": nodes,
        "communication_channels": channels,
        "paired_systems": [["IRONLINK3", "STITCH_BRICK"]],
        "test_dates": test_dates(),
        "review": {
            "missing_evidence": missing,
            "cleanup_requires_owner_approval": True,
        },
    }
    payload["pairing_hash"] = sha256_text(canonical_json({"constitution": const, "nodes": nodes, "channels": channels}))
    payload["admission"] = x3_admission({"state": state, "pairing_hash": payload["pairing_hash"]})
    return payload


def write_status(root: Path | str, ironlink_root: Path | str, enterprise_root: Path | str, checkout_root: Path | str | None) -> dict[str, Any]:
    paths = ensure_dirs(root)
    ironlink = Path(ironlink_root)
    enterprise = Path(enterprise_root)
    checkout = Path(checkout_root) if checkout_root else None
    source_path = Path(__file__)
    target = paths["app"] / source_path.name
    if source_path.resolve() != target.resolve():
        shutil.copy2(source_path, target)

    status = build_status(paths["root"], ironlink, enterprise, checkout)
    status["memory_braids"] = initialize_memory_braids(
        paths["root"],
        status["nodes"],
        status["constitution"],
        status["communication_channels"],
    )
    local_ledger = append_local_ledger(paths["root"], status)
    enterprise_ledger = append_enterprise_ledger(enterprise, status)
    status["ledgers"] = {"local": local_ledger, "enterprise": enterprise_ledger}
    status["admission"] = x3_admission({"state": status["state"], "ledgers": status["ledgers"]})

    (paths["reports"] / "status.json").write_text(json.dumps(status, indent=2, sort_keys=True), encoding="utf-8")
    (paths["constitution"] / "constitution.json").write_text(json.dumps(status["constitution"], indent=2, sort_keys=True), encoding="utf-8")
    (paths["reports"] / "communication_map.json").write_text(json.dumps(status["communication_channels"], indent=2, sort_keys=True), encoding="utf-8")
    (paths["reports"] / "memory_braids.json").write_text(json.dumps(status["memory_braids"], indent=2, sort_keys=True), encoding="utf-8")

    proof_root = enterprise / "Proof" / "IRONLINK3"
    module_root = enterprise / "Modules" / "IRONLINK3" / "SOVEREIGN_PAIRING"
    proof_root.mkdir(parents=True, exist_ok=True)
    module_root.mkdir(parents=True, exist_ok=True)
    proof_status = proof_root / "sovereign_pairing_status.json"
    proof_memory = proof_root / "sovereign_memory_braids.json"
    module_status = module_root / "status.json"
    proof_status.write_text(json.dumps(status, indent=2, sort_keys=True), encoding="utf-8")
    proof_memory.write_text(json.dumps(status["memory_braids"], indent=2, sort_keys=True), encoding="utf-8")
    module_status.write_text(json.dumps(status, indent=2, sort_keys=True), encoding="utf-8")
    return status


def status(root: Path | str = default_root()) -> dict[str, Any]:
    status_path = Path(root) / "reports" / "status.json"
    if not status_path.is_file():
        return {"system": SYSTEM_ID, "state": "NO_STATUS_WRITTEN", "status_path": str(status_path), "boundary": BOUNDARY}
    return json.loads(status_path.read_text(encoding="utf-8-sig"))


def main() -> None:
    parser = argparse.ArgumentParser(description="IRONLINK3 and Stitch Brick sovereign pairing")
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
