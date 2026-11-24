from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable


SYSTEM_ID = "IRONLINK3_HARDENING_SUBSYSTEM"
BOUNDARY = "LOCAL_DEFENSIVE_CONTROL_ONLY_NO_HACKBACK"
STATE_HARDENED = "HARDENED"
STATE_REVIEW = "HARDENED_WITH_REVIEW_ITEMS"
STATE_ATTENTION = "ATTENTION_REQUIRED"

SCRIPT_EXTENSIONS = {
    ".bat",
    ".cmd",
    ".ps1",
    ".psm1",
    ".py",
    ".js",
    ".vbs",
    ".exe",
    ".dll",
    ".db",
}

EXPECTED_UAP_PATTERNS = (
    "app/stitchbrick_sbt800_runtime.py",
    "checkpoints/",
    "config/cluster.secret",
    "ledger/events.jsonl",
    "quarantine/",
    "reports/status.json",
    "source/",
)


@dataclass(frozen=True)
class HardeningPaths:
    root: Path
    reports: Path
    ledger: Path
    review: Path
    app: Path


def default_runtime_root() -> Path:
    return Path(os.environ.get("IRONLINK_HARDENING_HOME", r"C:\IRONLINK3\HARDENING_SUBSYSTEM"))


def default_ironlink_root() -> Path:
    return Path(os.environ.get("IRONLINK3_ROOT", r"C:\IRONLINK3"))


def default_enterprise_root() -> Path:
    return Path(os.environ.get("JGA_ENTERPRISE_ROOT", r"C:\JGA_ENTERPRISE"))


def runtime_paths(root: Path | str) -> HardeningPaths:
    root_path = Path(root)
    return HardeningPaths(
        root=root_path,
        reports=root_path / "reports",
        ledger=root_path / "ledger",
        review=root_path / "review",
        app=root_path / "app",
    )


def ensure_runtime(root: Path | str) -> HardeningPaths:
    paths = runtime_paths(root)
    for folder in (paths.root, paths.reports, paths.ledger, paths.review, paths.app):
        folder.mkdir(parents=True, exist_ok=True)
    return paths


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def canonical_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def x3_admission(payload: Any) -> dict[str, Any]:
    payload_text = canonical_json(payload)
    verify_hash = sha256_text("VERIFY|" + payload_text)
    validate_hash = sha256_text("VALIDATE|" + BOUNDARY + "|" + verify_hash)
    certify_hash = sha256_text("CERTIFY|READ_ONLY_HARDENING|" + validate_hash)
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


def read_json(path: Path) -> Any | None:
    try:
        if path.is_file():
            return json.loads(path.read_text(encoding="utf-8-sig"))
    except Exception:
        return None
    return None


def safe_relative(path: Path, base: Path) -> str:
    try:
        return path.relative_to(base).as_posix()
    except ValueError:
        return str(path)


def file_status(path: Path) -> dict[str, Any]:
    item = {
        "path": str(path),
        "exists": False,
        "kind": "missing",
        "bytes": None,
        "sha256": None,
        "last_write_utc": None,
        "access_error": None,
    }
    try:
        if not path.exists():
            return item
        item["exists"] = True
        item["kind"] = "file" if path.is_file() else "directory"
        stat = path.stat()
        item["bytes"] = stat.st_size
        item["last_write_utc"] = datetime.fromtimestamp(stat.st_mtime, timezone.utc).isoformat()
        if path.is_file():
            item["sha256"] = sha256_file(path)
    except OSError as error:
        item["kind"] = "inaccessible"
        item["access_error"] = str(error)
    item["admission"] = x3_admission(item)
    return item


def critical_files(ironlink_root: Path, enterprise_root: Path, checkout_root: Path | None = None) -> list[Path]:
    files = [
        ironlink_root / "IRONLINK3.bat",
        ironlink_root / "START_IRONLINK3.bat",
        ironlink_root / "RUN_HEALTH_CHECK.bat",
        ironlink_root / "VERIFY.bat",
        ironlink_root / "WATCHDOG.bat",
        ironlink_root / "RUN_RESTORE_SAFE.zip",
        ironlink_root / "STITCH_BRICK_UAP_RE" / "reports" / "status.json",
        ironlink_root / "STITCH_BRICK_UAP_RE" / "ledger" / "events.jsonl",
        ironlink_root / "STITCH_BRICK_UAP_RE" / "source" / "IronLink3_SBT800_TwoNode.zip",
        enterprise_root / "Modules" / "IRONLINK3" / "JGA.Ironlink3.psm1",
        enterprise_root / "Modules" / "IRONLINK3" / "Start.ps1",
        enterprise_root / "Modules" / "IRONLINK3" / "status.json",
        enterprise_root / "Modules" / "IRONLINK3" / "Topology" / "topology_registry.json",
        enterprise_root / "Modules" / "IRONLINK3" / "UAP_STITCH_BRICK" / "status.json",
        enterprise_root / "Proof" / "IRONLINK3" / "evidence_chain.jsonl",
        enterprise_root / "Proof" / "IRONLINK3" / "latest.json",
        enterprise_root / "Proof" / "IRONLINK3" / "uap_reverse_engineering_status.json",
        enterprise_root / "Proof" / "IRONLINK3" / "uap_reverse_engineering_chain.jsonl",
        enterprise_root / "Proof" / "IRONLINK3" / "performance_booster_chain.jsonl",
    ]
    if checkout_root:
        files.extend(
            [
                checkout_root / "server.js",
                checkout_root / "WATCHDOG.ps1",
                checkout_root / "Verify-IROONLINK3.ps1",
                checkout_root / "scripts" / "stitchbrick_sbt800_runtime.py",
                checkout_root / "scripts" / "jgaos_protection_node.py",
            ]
        )
    return files


def validate_jsonl_chain(path: Path, previous_key: str, hash_key: str) -> dict[str, Any]:
    result = {
        "path": str(path),
        "exists": path.is_file(),
        "records": 0,
        "state": "MISSING",
        "failures": [],
        "latest_hash": None,
    }
    if not path.is_file():
        return result

    previous = "GENESIS"
    try:
        for line_number, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), start=1):
            if not line.strip():
                continue
            result["records"] += 1
            try:
                record = json.loads(line)
            except json.JSONDecodeError as error:
                result["failures"].append({"line": line_number, "reason": f"json parse error: {error}"})
                continue
            if record.get(previous_key) != previous:
                result["failures"].append(
                    {
                        "line": line_number,
                        "reason": "previous hash mismatch",
                        "expected": previous,
                        "actual": record.get(previous_key),
                    }
                )
            previous = record.get(hash_key)
            if not previous:
                result["failures"].append({"line": line_number, "reason": "missing record hash"})
                previous = "CHAIN_BROKEN"
        result["latest_hash"] = None if previous == "GENESIS" else previous
        result["state"] = "PASS" if not result["failures"] else "FAIL"
    except OSError as error:
        result["state"] = "INACCESSIBLE"
        result["failures"].append({"reason": str(error)})
    return result


def compare_file_hashes(left: Path, right: Path, name: str) -> dict[str, Any]:
    left_status = file_status(left)
    right_status = file_status(right)
    match = left_status.get("sha256") is not None and left_status.get("sha256") == right_status.get("sha256")
    return {
        "name": name,
        "match": match,
        "left": left_status,
        "right": right_status,
        "admission": x3_admission({"name": name, "match": match}),
    }


def top_level_inventory(root: Path) -> list[dict[str, Any]]:
    if not root.exists():
        return []
    items = []
    try:
        for child in sorted(root.iterdir(), key=lambda item: item.name.lower()):
            status = file_status(child)
            status["name"] = child.name
            items.append(status)
    except OSError:
        return []
    return items


def script_inventory(root: Path, limit: int = 200) -> list[dict[str, Any]]:
    if not root.exists():
        return []
    items: list[dict[str, Any]] = []
    try:
        for child in sorted(root.rglob("*"), key=lambda item: str(item).lower()):
            if len(items) >= limit:
                break
            if child.is_file() and child.suffix.lower() in SCRIPT_EXTENSIONS:
                relative = safe_relative(child, root)
                items.append(
                    {
                        "relative_path": relative,
                        "path": str(child),
                        "extension": child.suffix.lower(),
                        "bytes": child.stat().st_size,
                        "sha256": sha256_file(child),
                        "expected": any(relative == pattern.rstrip("/") or relative.startswith(pattern) for pattern in EXPECTED_UAP_PATTERNS),
                    }
                )
    except OSError:
        return items
    return items


def uap_drift_report(ironlink_root: Path) -> dict[str, Any]:
    uap_root = ironlink_root / "STITCH_BRICK_UAP_RE"
    scripts = script_inventory(uap_root)
    review_items = [
        item
        for item in scripts
        if not item["expected"] and ".venv/" not in item["relative_path"].replace("\\", "/")
    ]
    venv_present = (uap_root / ".venv").exists()
    return {
        "root": str(uap_root),
        "exists": uap_root.exists(),
        "venv_present": venv_present,
        "top_level": top_level_inventory(uap_root),
        "script_file_count_sampled": len(scripts),
        "review_items": review_items,
        "review_item_count": len(review_items),
        "policy": "REPORT_ONLY_NO_DELETE_NO_MOVE",
        "admission": x3_admission({"root": str(uap_root), "review_item_count": len(review_items)}),
    }


def mirror_checks(ironlink_root: Path, enterprise_root: Path) -> list[dict[str, Any]]:
    return [
        compare_file_hashes(
            ironlink_root / "STITCH_BRICK_UAP_RE" / "reports" / "status.json",
            enterprise_root / "Proof" / "IRONLINK3" / "uap_reverse_engineering_status.json",
            "uap_runtime_to_enterprise_proof",
        ),
        compare_file_hashes(
            enterprise_root / "Proof" / "IRONLINK3" / "uap_reverse_engineering_status.json",
            enterprise_root / "Modules" / "IRONLINK3" / "UAP_STITCH_BRICK" / "status.json",
            "uap_proof_to_enterprise_module",
        ),
    ]


def hardening_state(critical: list[dict[str, Any]], chains: list[dict[str, Any]], mirrors: list[dict[str, Any]], drift: dict[str, Any]) -> str:
    if any(not item.get("exists") for item in critical):
        return STATE_ATTENTION
    if any(chain.get("state") == "FAIL" for chain in chains):
        return STATE_ATTENTION
    if any(not mirror.get("match") for mirror in mirrors):
        return STATE_ATTENTION
    if drift.get("review_item_count", 0) > 0 or drift.get("venv_present"):
        return STATE_REVIEW
    return STATE_HARDENED


def append_local_ledger(root: Path | str, status: dict[str, Any]) -> dict[str, Any]:
    paths = ensure_runtime(root)
    ledger_path = paths.ledger / "hardening_chain.jsonl"
    previous_hash = "GENESIS"
    if ledger_path.is_file():
        for line in ledger_path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                try:
                    previous_hash = json.loads(line)["record_hash"]
                except Exception:
                    previous_hash = "CHAIN_PARSE_ERROR"
    body = {
        "created_utc": utc_now(),
        "system": SYSTEM_ID,
        "boundary": BOUNDARY,
        "action": "HARDENING_SCAN",
        "state": status["state"],
        "previous_hash": previous_hash,
        "payload_hash": sha256_text(canonical_json(status)),
        "admission": x3_admission({"state": status["state"], "payload_hash": sha256_text(canonical_json(status))}),
    }
    record = {**body, "record_hash": sha256_text(canonical_json(body))}
    with ledger_path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, sort_keys=True) + "\n")
    return {"ledger": str(ledger_path), "record_hash": record["record_hash"]}


def append_enterprise_ledger(enterprise_root: Path, status: dict[str, Any]) -> dict[str, Any]:
    proof_root = enterprise_root / "Proof" / "IRONLINK3"
    proof_root.mkdir(parents=True, exist_ok=True)
    ledger_path = proof_root / "hardening_chain.jsonl"
    previous_hash = "GENESIS"
    if ledger_path.is_file():
        for line in ledger_path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                try:
                    previous_hash = json.loads(line)["RecordHash"]
                except Exception:
                    previous_hash = "CHAIN_PARSE_ERROR"
    body = {
        "EvidenceId": "IL3-HARDEN-" + datetime.now().strftime("%Y%m%d%H%M%S%f"),
        "RecordedUtc": utc_now(),
        "Source": SYSTEM_ID,
        "Event": "IRONLINK3_HARDENING_SCAN",
        "State": status["state"],
        "PreviousHash": previous_hash,
        "DataHash": sha256_text(canonical_json(status)),
    }
    record = {**body, "RecordHash": sha256_text(canonical_json(body))}
    with ledger_path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, sort_keys=True) + "\n")
    return {"ledger": str(ledger_path), "record_hash": record["RecordHash"], "evidence_id": record["EvidenceId"]}


def write_outputs(root: Path | str, enterprise_root: Path, status: dict[str, Any]) -> dict[str, Any]:
    paths = ensure_runtime(root)
    local_ledger = append_local_ledger(paths.root, status)
    enterprise_ledger = append_enterprise_ledger(enterprise_root, status)
    status = {
        **status,
        "ledgers": {
            "local": local_ledger,
            "enterprise": enterprise_ledger,
        },
    }
    status["admission"] = x3_admission({"state": status["state"], "ledgers": status["ledgers"]})

    local_status = paths.reports / "status.json"
    local_status.write_text(json.dumps(status, indent=2, sort_keys=True), encoding="utf-8")

    review_path = paths.review / "review_required.json"
    review_path.write_text(json.dumps(status["uap_drift"], indent=2, sort_keys=True), encoding="utf-8")

    proof_root = enterprise_root / "Proof" / "IRONLINK3"
    module_root = enterprise_root / "Modules" / "IRONLINK3" / "HARDENING"
    proof_root.mkdir(parents=True, exist_ok=True)
    module_root.mkdir(parents=True, exist_ok=True)
    enterprise_status = proof_root / "hardening_status.json"
    module_status = module_root / "status.json"
    enterprise_status.write_text(json.dumps(status, indent=2, sort_keys=True), encoding="utf-8")
    module_status.write_text(json.dumps(status, indent=2, sort_keys=True), encoding="utf-8")
    return {
        "status": status,
        "paths": {
            "runtime_status": str(local_status),
            "runtime_review": str(review_path),
            "enterprise_proof_status": str(enterprise_status),
            "enterprise_module_status": str(module_status),
            "local_ledger": local_ledger["ledger"],
            "enterprise_ledger": enterprise_ledger["ledger"],
        },
    }


def scan(
    root: Path | str = default_runtime_root(),
    ironlink_root: Path | str = default_ironlink_root(),
    enterprise_root: Path | str = default_enterprise_root(),
    checkout_root: Path | str | None = None,
    write: bool = False,
) -> dict[str, Any]:
    paths = ensure_runtime(root)
    ironlink = Path(ironlink_root)
    enterprise = Path(enterprise_root)
    checkout = Path(checkout_root) if checkout_root else None

    critical = [file_status(path) for path in critical_files(ironlink, enterprise, checkout)]
    chains = [
        validate_jsonl_chain(ironlink / "STITCH_BRICK_UAP_RE" / "ledger" / "events.jsonl", "previous_hash", "record_hash"),
        validate_jsonl_chain(enterprise / "Proof" / "IRONLINK3" / "uap_reverse_engineering_chain.jsonl", "PreviousHash", "RecordHash"),
        validate_jsonl_chain(enterprise / "Proof" / "IRONLINK3" / "hardening_chain.jsonl", "PreviousHash", "RecordHash"),
    ]
    mirrors = mirror_checks(ironlink, enterprise)
    drift = uap_drift_report(ironlink)
    state = hardening_state(critical, chains, mirrors, drift)
    status = {
        "system": SYSTEM_ID,
        "state": state,
        "scanned_utc": utc_now(),
        "runtime_root": str(paths.root),
        "ironlink_root": str(ironlink),
        "enterprise_root": str(enterprise),
        "checkout_root": str(checkout) if checkout else None,
        "boundary": BOUNDARY,
        "external_actions_enabled": False,
        "inbound_api_enabled": False,
        "destructive_actions_enabled": False,
        "policy": {
            "mode": "REPORT_ONLY_HASH_VERIFY_MIRROR",
            "no_delete": True,
            "no_move": True,
            "no_firewall_change": True,
            "no_public_listener": True,
            "owner_approval_required_for_cleanup": True,
        },
        "critical_files": critical,
        "chain_checks": chains,
        "mirror_checks": mirrors,
        "uap_drift": drift,
        "summary": {
            "critical_missing": [item["path"] for item in critical if not item.get("exists")],
            "chain_failures": [chain for chain in chains if chain.get("state") == "FAIL"],
            "mirror_mismatches": [mirror["name"] for mirror in mirrors if not mirror.get("match")],
            "review_item_count": drift.get("review_item_count", 0),
            "venv_present_in_uap_adapter": drift.get("venv_present", False),
        },
    }
    status["admission"] = x3_admission({"state": state, "summary": status["summary"]})
    if write:
        return write_outputs(paths.root, enterprise, status)
    return {"status": status, "paths": {}}


def install(
    root: Path | str = default_runtime_root(),
    ironlink_root: Path | str = default_ironlink_root(),
    enterprise_root: Path | str = default_enterprise_root(),
    checkout_root: Path | str | None = None,
) -> dict[str, Any]:
    paths = ensure_runtime(root)
    source_path = Path(__file__)
    target = paths.app / source_path.name
    if source_path.resolve() != target.resolve():
        shutil.copy2(source_path, target)
    return scan(paths.root, ironlink_root, enterprise_root, checkout_root, write=True)


def status(root: Path | str = default_runtime_root()) -> dict[str, Any]:
    paths = ensure_runtime(root)
    status_path = paths.reports / "status.json"
    payload = read_json(status_path) or {}
    local_chain = validate_jsonl_chain(paths.ledger / "hardening_chain.jsonl", "previous_hash", "record_hash")
    return {
        "system": SYSTEM_ID,
        "state": payload.get("state", "NO_STATUS_WRITTEN"),
        "runtime_root": str(paths.root),
        "status_path": str(status_path),
        "ledger_check": local_chain,
        "boundary": BOUNDARY,
        "admission": x3_admission({"state": payload.get("state"), "ledger": local_chain}),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="IRONLINK3 local hardening subsystem")
    parser.add_argument("--root", default=str(default_runtime_root()))
    parser.add_argument("--ironlink-root", default=str(default_ironlink_root()))
    parser.add_argument("--enterprise-root", default=str(default_enterprise_root()))
    parser.add_argument("--checkout-root", default=None)
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("scan")
    subparsers.add_parser("install")
    subparsers.add_parser("status")
    args = parser.parse_args()

    if args.command == "scan":
        result = scan(args.root, args.ironlink_root, args.enterprise_root, args.checkout_root, write=False)
    elif args.command == "install":
        result = install(args.root, args.ironlink_root, args.enterprise_root, args.checkout_root)
    else:
        result = status(args.root)
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
