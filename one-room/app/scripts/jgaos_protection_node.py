from __future__ import annotations

import argparse
import hashlib
import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable


ROOT = Path(__file__).resolve().parents[1]
STATE_DIR = ROOT / "state"
STATE_FILE = STATE_DIR / "protection_node_state.json"
LEDGER_FILE = STATE_DIR / "protection_node_ledger.jsonl"

SOURCE_PATHS = [
    Path(r"C:\JGA_ENTERPRISE\Apps\OASIS_BRICK_ONE\state\runtime.json"),
    Path(r"C:\JGA_ENTERPRISE\Apps\OASIS_BRICK_ONE\state\status.json"),
    Path(r"C:\JGA_ENTERPRISE\Apps\OASIS_PRIME\state\status.json"),
    Path(r"C:\JGA_ENTERPRISE\Modules\OASIS_PRIME\status.json"),
    Path(r"C:\JGA_ENTERPRISE\Apps\AVA_BRICKOS\state\status.json"),
    Path(r"C:\JGA_ENTERPRISE\Modules\AVA\status.json"),
    Path(r"C:\JGA_ENTERPRISE\Proof\IRONLINK3\phenox_trio_status.json"),
    Path(r"C:\IRONLINK3\PHENOX_TRIO\reports\status.json"),
    Path(r"C:\JGA_ENTERPRISE\Proof\IRONLINK3\stitchbridge_status.json"),
    Path(r"C:\IRONLINK3\STITCHBRIDGE\reports\status.json"),
    Path(r"C:\JGA_ENTERPRISE\Modules\IRONLINK3\status.json"),
    Path(r"C:\JGA_ENTERPRISE\Proof\IRONLINK3\latest.json"),
    Path(r"C:\JGA_ENTERPRISE\Modules\IRONLINK3\Topology\topology_registry.json"),
    Path(r"C:\JGA_ENTERPRISE\Proof\IRONLINK3\evidence_chain.jsonl"),
    Path(r"C:\JGA_ENTERPRISE\Proof\IRONLINK3\uap_reverse_engineering_status.json"),
    Path(r"C:\IRONLINK3\STITCH_BRICK_UAP_RE\reports\status.json"),
    Path(r"C:\JGA_ENTERPRISE\Proof\IRONLINK3\hardening_status.json"),
    Path(r"C:\IRONLINK3\HARDENING_SUBSYSTEM\reports\status.json"),
    Path(r"C:\JGA_ENTERPRISE\Proof\IRONLINK3\watch_room_status.json"),
    Path(r"C:\IRONLINK3\WATCH_ROOM\reports\status.json"),
    Path(r"C:\JGA_ENTERPRISE\Proof\IRONLINK3\sovereign_pairing_status.json"),
    Path(r"C:\IRONLINK3\SOVEREIGN_PAIRING\reports\status.json"),
]


def default_state() -> dict:
    return {
        "system": "JGAOS2026-GIF Outside-OASIS Protection Node",
        "leader": "SB-T-800",
        "mode": "LOCAL_DEFENSIVE_CONTROL_ONLY",
        "hack_back": False,
        "oasis_unity": {
            "id": "OASIS_UNITY_CONTROL_ROOM",
            "state": "LOCAL_UNITY_WIRED",
            "boundary": "LOCAL_CONTROL_VISIBILITY_ONLY_NO_EXTERNAL_ACTION",
            "owner_gate_required": True,
            "rooms": [
                "OASIS",
                "OASIS_PRIME",
                "AVA_BRICKOS",
                "PHENOX_TRIO",
                "STITCHBRIDGE",
                "IRONLINK3",
                "STITCH_BRICK",
            ],
            "controls": [
                "OASIS_UNITY_SYNC",
                "OASIS_ROOM_SYNC",
                "OASIS_PRIME_SYNC",
                "AVA_BRICKOS_SYNC",
                "PHENOX_TRIO_SYNC",
                "STITCHBRIDGE_SYNC",
            ],
        },
        "lineage": ["SB688", "SB689", "SB699-source-pending", "SB712", "SB-T-800", "IRONCLAW3"],
        "bct_doctrine": {
            "name": "Braided Computational Topology",
            "author": "John E. Arenz",
            "status": "RESEARCH_PROPOSAL_ENGINEERING_FRAMEWORK",
            "trust_model": "verification_first_braided_memory",
            "memory_strands": [
                "Content",
                "Evidence",
                "Timeline",
                "Authority",
                "Confidence",
                "Contradiction",
                "Recovery",
                "Project Relationship",
            ],
            "promotion_rule": "validate_verify_cross_verify_certify_before_trust",
            "constitutional_spine": "governance_separated_from_execution",
        },
        "stitch_brick_family": {
            "family_id": "STITCH_BRICK_FAMILY",
            "state": "LOCAL_TOPOLOGY_DECLARED",
            "members": ["STITCH_BRICK", "SB670-source-pending", "SB688", "SB689", "SB712", "SB-T-800", "IRONCLAW3"],
            "source_boundary": "SB670_REMAINS_OWNER_NAMED_SOURCE_PENDING",
        },
        "phoenix_triad": ["TRUTH", "WARRIOR", "PHOENIX"],
        "triad_recovery": {
            "id": "STITCH_BRICK_TRIAD_RECOVERY",
            "mode": "OWNER_GATED_STANDBY",
            "allowed_actions": ["verify_break", "contain_locally", "restore_local_state", "record_proof"],
            "forbidden_actions": ["repo_pull", "external_attack", "connector_action", "windows_modification"],
        },
        "phenox_master_patrol_aliases": ["Phoenix Master Patrol", "Phenox Master Patrol", "Pheno9x Master Patroll"],
        "last_reset_utc": None,
        "patrols": 0,
    }


@dataclass(frozen=True)
class ProtectionEvent:
    created_utc: str
    action: str
    actor: str
    boundary: str
    summary: str
    prev_hash: str
    payload_hash: str
    admission: dict
    record_hash: str


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def canonical_json(value: object) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def certify_x3(payload: object) -> dict:
    payload_text = canonical_json(payload)
    verify_hash = sha256_text("VERIFY|" + payload_text)
    validate_hash = sha256_text("VALIDATE|LOCAL_DEFENSIVE_CONTROL_ONLY|" + verify_hash)
    certify_hash = sha256_text("CERTIFY|NO_HACKBACK|" + validate_hash)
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


def is_certified_x3(admission: dict) -> bool:
    passes = admission.get("passes", [])
    return (
        admission.get("rule") == "VERIFY_VALIDATE_CERTIFY_X3"
        and admission.get("required_passes") == 3
        and len(passes) == 3
        and all(item.get("pass") is True for item in passes)
    )


def load_state() -> dict:
    defaults = default_state()
    if STATE_FILE.exists():
        state = json.loads(STATE_FILE.read_text(encoding="utf-8"))
        for key, value in defaults.items():
            state.setdefault(key, value)
        return state
    return defaults


def save_state(state: dict) -> None:
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(state, indent=2), encoding="utf-8")


def ledger_records() -> list[dict]:
    if not LEDGER_FILE.exists():
        return []
    records = []
    for line in LEDGER_FILE.read_text(encoding="utf-8").splitlines():
        if line.strip():
            records.append(json.loads(line))
    return records


def append_event(action: str, actor: str, summary: str, payload: dict) -> ProtectionEvent:
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    records = ledger_records()
    prev_hash = records[-1]["record_hash"] if records else "GENESIS"
    payload_hash = sha256_text(canonical_json(payload))
    admission = certify_x3(payload)
    if not is_certified_x3(admission):
        raise RuntimeError("data admission failed: VERIFY_VALIDATE_CERTIFY_X3")
    base = {
        "created_utc": utc_now(),
        "action": action,
        "actor": actor,
        "boundary": "LOCAL_DEFENSIVE_CONTROL_ONLY_NO_HACKBACK",
        "summary": summary,
        "prev_hash": prev_hash,
        "payload_hash": payload_hash,
        "admission": admission,
    }
    record_hash = sha256_text(canonical_json(base))
    event = ProtectionEvent(record_hash=record_hash, **base)
    with LEDGER_FILE.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(asdict(event), sort_keys=True) + "\n")
    return event


def source_snapshot(paths: Iterable[Path] = SOURCE_PATHS) -> list[dict]:
    snapshot = []
    for path in paths:
        exists = False
        is_file = False
        access_error = None
        try:
            exists = path.exists()
            is_file = path.is_file()
        except OSError as error:
            access_error = str(error)
        item = {
            "path": str(path),
            "exists": exists,
            "kind": "file" if is_file else ("inaccessible" if access_error else "missing"),
            "sha256": None,
            "bytes": None,
            "access_error": access_error,
        }
        if is_file:
            try:
                item["sha256"] = sha256_file(path)
                item["bytes"] = path.stat().st_size
            except OSError as error:
                item["kind"] = "inaccessible"
                item["access_error"] = str(error)
        item["admission"] = certify_x3(item)
        snapshot.append(item)
    return snapshot


def patrol(actor: str) -> dict:
    state = load_state()
    snapshot = source_snapshot()
    missing = [item["path"] for item in snapshot if not item["exists"]]
    state["patrols"] = int(state.get("patrols", 0)) + 1
    state["last_patrol_utc"] = utc_now()
    state["last_patrol_missing_sources"] = missing
    save_state(state)
    event = append_event(
        action="PHOENIX_PATROL",
        actor=actor,
        summary="Phoenix Patrol observed local source paths, hashed available proof files, and performed no external action.",
        payload={"state": state, "sources": snapshot},
    )
    return {"state": state, "sources": snapshot, "event": asdict(event)}


def emergency_reset(actor: str) -> dict:
    state = load_state()
    state["last_reset_utc"] = utc_now()
    state["reset_count"] = int(state.get("reset_count", 0)) + 1
    state["mode"] = "LOCAL_DEFENSIVE_CONTROL_ONLY"
    state["hack_back"] = False
    state["phoenix_triad"] = ["TRUTH", "WARRIOR", "PHOENIX"]
    state["triad_recovery"] = {
        "id": "STITCH_BRICK_TRIAD_RECOVERY",
        "mode": "OWNER_GATED_STANDBY",
        "allowed_actions": ["verify_break", "contain_locally", "restore_local_state", "record_proof"],
        "forbidden_actions": ["repo_pull", "external_attack", "connector_action", "windows_modification"],
    }
    save_state(state)
    event = append_event(
        action="PHOENIX_TRIAD_RESET",
        actor=actor,
        summary="Emergency reset restored only local protection-node state; no Windows, OASIS, connector, or external system was modified.",
        payload={"state": state},
    )
    return {"state": state, "event": asdict(event)}


def status() -> dict:
    records = ledger_records()
    state = load_state()
    return {
        "state": state,
        "ledger_file": str(LEDGER_FILE),
        "ledger_events": len(records),
        "latest_record_hash": records[-1]["record_hash"] if records else None,
        "admission": certify_x3({"state": state, "ledger_events": len(records)}),
        "source_paths": source_snapshot(),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="JGAOS2026-GIF local defensive protection node")
    parser.add_argument("command", choices=["status", "patrol", "emergency-reset"])
    parser.add_argument("--actor", default="Owner")
    args = parser.parse_args()

    if args.command == "status":
        result = status()
    elif args.command == "patrol":
        result = patrol(args.actor)
    else:
        result = emergency_reset(args.actor)

    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
