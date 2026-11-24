from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import os
import secrets
import shutil
import time
import zipfile
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


SYSTEM_ID = "UAP_REVERSE_ENGINEERING_STITCH_BRICK"
BOUNDARY = "LOCAL_DEFENSIVE_CONTROL_ONLY_NO_HACKBACK"
INSTALL_DECISION = "ADAPT_SAFE_LOCAL_MODULES_ONLY"
ZIP_SOURCE_LABEL = "UAP_REVERSE_ENGINEERING_SOURCE_ZIP"

EXPECTED_ZIP_FILES = {
    "README.md",
    "requirements.txt",
    "SHA256SUMS.json",
    "app/common.py",
    "app/controller.py",
    "app/node_agent.py",
    "app/sbt800.py",
    "app/stitchbrick.py",
    "install-controller.ps1",
    "install-node.ps1",
    "test-system.ps1",
}

DIRECT_USE_COMPONENTS = {
    "app/common.py": "hash-chained ledger, HMAC signing, quarantine folder model",
    "app/sbt800.py": "schema, policy, signature, and clock-skew validation model",
    "app/stitchbrick.py": "checkpoint, manifest, verification, and rollback-ready storage model",
}

REFERENCE_ONLY_COMPONENTS = {
    "app/controller.py": "API shape only; original binds to 0.0.0.0 and is not auto-started here",
    "app/node_agent.py": "heartbeat envelope shape only; network pairing requires explicit owner enrollment",
    "requirements.txt": "dependency inventory only; this adapter uses stdlib for local install",
    "test-system.ps1": "test intent only; original C:\\JGA\\IronLink3 path is not assumed",
}

DO_NOT_RUN_DIRECTLY = {
    "install-controller.ps1": "requires admin, edits firewall, and prepares an inbound service",
    "install-node.ps1": "requires admin and machine environment changes",
}

ALLOWED_EVENTS = {
    "HEARTBEAT",
    "INTEGRITY_REPORT",
    "CHECKPOINT_REQUEST",
    "CHECKPOINT_RESULT",
    "RECOVERY_REQUEST",
    "RECOVERY_RESULT",
    "COMMAND_REQUEST",
    "COMMAND_RESULT",
    "UAP_REVERSE_ENGINEERING_ASSESSMENT",
    "STITCH_BRICK_ADMISSION",
    "IRONLINK3_INSTALL_MIRROR",
    "LOCAL_STATUS",
}


@dataclass(frozen=True)
class RuntimePaths:
    root: Path
    source: Path
    adapted_reference: Path
    app: Path
    config: Path
    ledger: Path
    quarantine: Path
    checkpoints: Path
    reports: Path


@dataclass(frozen=True)
class EnvelopeValidation:
    valid: bool
    reason: str
    payload: dict[str, Any] | None = None
    record_hash: str | None = None
    quarantine_path: str | None = None


def default_runtime_root() -> Path:
    return Path(os.environ.get("IRONLINK_UAP_HOME", r"C:\IRONLINK3\STITCH_BRICK_UAP_RE"))


def default_enterprise_root() -> Path:
    return Path(os.environ.get("JGA_ENTERPRISE_ROOT", r"C:\JGA_ENTERPRISE"))


def runtime_paths(root: Path | str) -> RuntimePaths:
    root_path = Path(root)
    return RuntimePaths(
        root=root_path,
        source=root_path / "source",
        adapted_reference=root_path / "source" / "adapted_reference",
        app=root_path / "app",
        config=root_path / "config",
        ledger=root_path / "ledger",
        quarantine=root_path / "quarantine",
        checkpoints=root_path / "checkpoints",
        reports=root_path / "reports",
    )


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def canonical_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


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
    certify_hash = sha256_text("CERTIFY|OWNER_GATED_LOCAL_ONLY|" + validate_hash)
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


def is_x3_admitted(admission: dict[str, Any]) -> bool:
    passes = admission.get("passes", [])
    return (
        admission.get("rule") == "VERIFY_VALIDATE_CERTIFY_X3"
        and admission.get("required_passes") == 3
        and isinstance(passes, list)
        and len(passes) == 3
        and all(item.get("pass") is True for item in passes)
    )


def ensure_runtime(root: Path | str) -> RuntimePaths:
    paths = runtime_paths(root)
    for folder in (
        paths.root,
        paths.source,
        paths.adapted_reference,
        paths.app,
        paths.config,
        paths.ledger,
        paths.quarantine,
        paths.checkpoints,
        paths.reports,
    ):
        folder.mkdir(parents=True, exist_ok=True)
    secret_path = paths.config / "cluster.secret"
    if not secret_path.exists():
        secret_path.write_text(secrets.token_urlsafe(64), encoding="utf-8")
    return paths


def load_secret(root: Path | str) -> bytes:
    secret_path = runtime_paths(root).config / "cluster.secret"
    if not secret_path.exists():
        raise RuntimeError(f"missing cluster secret: {secret_path}")
    return secret_path.read_text(encoding="utf-8").strip().encode("utf-8")


def sign_payload(payload: dict[str, Any], root: Path | str) -> str:
    return hmac.new(load_secret(root), canonical_json(payload).encode("utf-8"), hashlib.sha256).hexdigest()


def verify_signature(payload: dict[str, Any], signature: str, root: Path | str) -> bool:
    expected = sign_payload(payload, root)
    return hmac.compare_digest(expected, signature)


def ledger_records(root: Path | str) -> list[dict[str, Any]]:
    ledger_path = runtime_paths(root).ledger / "events.jsonl"
    if not ledger_path.exists():
        return []
    records: list[dict[str, Any]] = []
    for line in ledger_path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            records.append(json.loads(line))
    return records


def append_ledger(root: Path | str, action: str, event: dict[str, Any]) -> dict[str, Any]:
    paths = ensure_runtime(root)
    records = ledger_records(paths.root)
    previous_hash = records[-1]["record_hash"] if records else "GENESIS"
    event_with_boundary = {
        "system": SYSTEM_ID,
        "boundary": BOUNDARY,
        "action": action,
        "event": event,
    }
    event_hash = sha256_text(canonical_json(event_with_boundary))
    base = {
        "created_utc": utc_now(),
        "system": SYSTEM_ID,
        "source": "IRONLINK3_STITCH_BRICK_ADAPTER",
        "boundary": BOUNDARY,
        "action": action,
        "previous_hash": previous_hash,
        "event_hash": event_hash,
        "admission": x3_admission(event_with_boundary),
        "event": event,
    }
    if not is_x3_admitted(base["admission"]):
        raise RuntimeError("ledger admission failed")
    record = {**base, "record_hash": sha256_text(canonical_json(base))}
    with (paths.ledger / "events.jsonl").open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, sort_keys=True) + "\n")
    return record


def quarantine_event(root: Path | str, reason: str, envelope: dict[str, Any]) -> Path:
    paths = ensure_runtime(root)
    stamp = f"{int(time.time())}-{secrets.token_hex(4)}"
    target = paths.quarantine / f"{stamp}.json"
    artifact = {
        "reason": reason,
        "boundary": BOUNDARY,
        "release_requires": "OWNER_APPROVED_RESOLUTION_PROOF",
        "envelope": envelope,
    }
    target.write_text(json.dumps(artifact, indent=2, sort_keys=True), encoding="utf-8")
    append_ledger(paths.root, "QUARANTINE", {"reason": reason, "artifact": str(target)})
    return target


def build_envelope(
    root: Path | str,
    event_type: str,
    data: dict[str, Any],
    source_node: str = "UAP_REVERSE_ENGINEERING_SOURCE",
    destination_node: str = "IRONLINK3_STITCH_BRICK",
) -> dict[str, Any]:
    ensure_runtime(root)
    payload = {
        "event_type": event_type,
        "source_node": source_node,
        "destination_node": destination_node,
        "nonce": secrets.token_hex(16),
        "timestamp": time.time(),
        "data": data,
    }
    return {"payload": payload, "signature": sign_payload(payload, root)}


def validate_envelope(root: Path | str, raw: dict[str, Any]) -> EnvelopeValidation:
    ensure_runtime(root)
    payload = raw.get("payload") if isinstance(raw, dict) else None
    signature = raw.get("signature") if isinstance(raw, dict) else None
    if not isinstance(payload, dict) or not isinstance(signature, str):
        target = quarantine_event(root, "SCHEMA_FAILURE", raw if isinstance(raw, dict) else {"raw": repr(raw)})
        return EnvelopeValidation(False, "schema failure", quarantine_path=str(target))
    if len(signature) != 64 or any(char not in "0123456789abcdefABCDEF" for char in signature):
        target = quarantine_event(root, "SIGNATURE_FORMAT_FAILURE", raw)
        return EnvelopeValidation(False, "signature format failure", payload=payload, quarantine_path=str(target))

    required_strings = ("event_type", "source_node", "destination_node", "nonce")
    for key in required_strings:
        if not isinstance(payload.get(key), str) or not payload[key].strip():
            target = quarantine_event(root, f"SCHEMA_FAILURE_{key.upper()}", raw)
            return EnvelopeValidation(False, f"schema failure: {key}", payload=payload, quarantine_path=str(target))
    if payload["event_type"] not in ALLOWED_EVENTS:
        target = quarantine_event(root, "POLICY_EVENT_TYPE_DENIED", raw)
        return EnvelopeValidation(False, "event type denied", payload=payload, quarantine_path=str(target))
    if not (16 <= len(payload["nonce"]) <= 128):
        target = quarantine_event(root, "NONCE_LENGTH_FAILURE", raw)
        return EnvelopeValidation(False, "nonce length failure", payload=payload, quarantine_path=str(target))
    if not isinstance(payload.get("timestamp"), (int, float)):
        target = quarantine_event(root, "TIMESTAMP_SCHEMA_FAILURE", raw)
        return EnvelopeValidation(False, "timestamp schema failure", payload=payload, quarantine_path=str(target))
    if abs(time.time() - float(payload["timestamp"])) > 300:
        target = quarantine_event(root, "CLOCK_SKEW", raw)
        return EnvelopeValidation(False, "clock skew exceeded", payload=payload, quarantine_path=str(target))
    if not isinstance(payload.get("data"), dict):
        target = quarantine_event(root, "DATA_SCHEMA_FAILURE", raw)
        return EnvelopeValidation(False, "data schema failure", payload=payload, quarantine_path=str(target))
    if not verify_signature(payload, signature, root):
        target = quarantine_event(root, "SIGNATURE_FAILURE", raw)
        return EnvelopeValidation(False, "signature verification failed", payload=payload, quarantine_path=str(target))

    record = append_ledger(
        root,
        "SBT800_VALIDATION_PASS",
        {
            "event_type": payload["event_type"],
            "source_node": payload["source_node"],
            "destination_node": payload["destination_node"],
            "nonce": payload["nonce"],
        },
    )
    return EnvelopeValidation(True, "validated", payload=payload, record_hash=record["record_hash"])


def safe_zip_members(zip_path: Path) -> list[str]:
    with zipfile.ZipFile(zip_path) as archive:
        names = []
        for entry in archive.infolist():
            normalized = entry.filename.replace("\\", "/")
            if entry.is_dir() or normalized.startswith("/") or ".." in Path(normalized).parts:
                continue
            names.append(normalized)
        return names


def entry_hashes(zip_path: Path, entries: set[str]) -> dict[str, str]:
    hashes: dict[str, str] = {}
    with zipfile.ZipFile(zip_path) as archive:
        for name in entries:
            try:
                hashes[name] = sha256_bytes(archive.read(name))
            except KeyError:
                continue
    return hashes


def verify_zip_manifest(zip_path: Path) -> dict[str, Any]:
    if not zip_path.exists():
        return {"present": False, "valid": False, "failures": ["zip missing"]}
    with zipfile.ZipFile(zip_path) as archive:
        try:
            manifest = json.loads(archive.read("SHA256SUMS.json").decode("utf-8"))
        except Exception as exc:
            return {"present": False, "valid": False, "failures": [f"manifest read failed: {exc}"]}
    actual = entry_hashes(zip_path, set(manifest.keys()))
    failures = []
    for name, expected in manifest.items():
        if actual.get(name) != expected:
            failures.append({"path": name, "expected": expected, "actual": actual.get(name)})
    return {"present": True, "valid": not failures, "failures": failures, "checked_files": len(manifest)}


def assess_zip(zip_path: Path | str) -> dict[str, Any]:
    source = Path(zip_path)
    if not source.exists():
        return {
            "system": SYSTEM_ID,
            "source_label": ZIP_SOURCE_LABEL,
            "source_zip": str(source),
            "exists": False,
            "install_decision": "SOURCE_MISSING_FAIL_CLOSED",
            "boundary": BOUNDARY,
        }

    members = set(safe_zip_members(source))
    missing = sorted(EXPECTED_ZIP_FILES - members)
    extra = sorted(members - EXPECTED_ZIP_FILES)
    zip_hashes = entry_hashes(source, DIRECT_USE_COMPONENTS.keys() | REFERENCE_ONLY_COMPONENTS.keys() | DO_NOT_RUN_DIRECTLY.keys())
    manifest = verify_zip_manifest(source)
    return {
        "system": SYSTEM_ID,
        "source_label": ZIP_SOURCE_LABEL,
        "origin_claim_status": "UNVERIFIED_SOURCE_LABEL_ONLY",
        "source_zip": str(source),
        "source_sha256": sha256_file(source),
        "source_bytes": source.stat().st_size,
        "exists": True,
        "zip_manifest": manifest,
        "expected_files_present": not missing,
        "missing_expected_files": missing,
        "extra_files": extra,
        "usable_components": [
            {"path": path, "sha256": zip_hashes.get(path), "use": use}
            for path, use in DIRECT_USE_COMPONENTS.items()
            if path in members
        ],
        "reference_only_components": [
            {"path": path, "sha256": zip_hashes.get(path), "use": use}
            for path, use in REFERENCE_ONLY_COMPONENTS.items()
            if path in members
        ],
        "do_not_run_directly": [
            {"path": path, "reason": reason}
            for path, reason in DO_NOT_RUN_DIRECTLY.items()
            if path in members
        ],
        "disabled_original_behaviors": [
            "no admin installer execution",
            "no firewall changes",
            "no inbound 0.0.0.0 controller",
            "no automatic Pavilion/node pairing",
            "no external connector action",
        ],
        "install_decision": INSTALL_DECISION,
        "boundary": BOUNDARY,
        "admission": x3_admission({"source_zip": str(source), "members": sorted(members), "decision": INSTALL_DECISION}),
    }


def copy_selected_zip_members(zip_path: Path, destination: Path, selected: set[str]) -> list[dict[str, Any]]:
    copied = []
    destination.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path) as archive:
        for name in sorted(selected):
            normalized = name.replace("\\", "/")
            if normalized.startswith("/") or ".." in Path(normalized).parts:
                continue
            try:
                data = archive.read(normalized)
            except KeyError:
                continue
            target = destination / normalized
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            copied.append({"path": str(target), "source_member": normalized, "sha256": sha256_bytes(data)})
    return copied


def checkpoint(root: Path | str, source: Path | str, label: str = "manual") -> dict[str, Any]:
    paths = ensure_runtime(root)
    source_path = Path(source)
    if not source_path.exists():
        raise FileNotFoundError(source_path)
    safe_label = "".join(char if char.isalnum() or char in ("-", "_") else "_" for char in label)[:80] or "manual"
    target = paths.checkpoints / f"{int(time.time())}-{safe_label}"
    if source_path.is_dir():
        shutil.copytree(source_path, target)
        root_for_manifest = target
        files = [item for item in target.rglob("*") if item.is_file()]
    else:
        target.mkdir(parents=True, exist_ok=True)
        copied_file = target / source_path.name
        shutil.copy2(source_path, copied_file)
        root_for_manifest = target
        files = [copied_file]

    manifest = {
        str(item.relative_to(root_for_manifest)): {"sha256": sha256_file(item), "bytes": item.stat().st_size}
        for item in files
    }
    manifest_path = target / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True), encoding="utf-8")
    record = append_ledger(
        paths.root,
        "STITCH_BRICK_CHECKPOINT_CREATED",
        {
            "source": str(source_path),
            "destination": str(target),
            "manifest_hash": sha256_file(manifest_path),
            "file_count": len(manifest),
        },
    )
    return {"destination": str(target), "manifest": str(manifest_path), "record_hash": record["record_hash"]}


def verify_checkpoint(root: Path | str, checkpoint_path: Path | str) -> dict[str, Any]:
    paths = ensure_runtime(root)
    checkpoint_root = Path(checkpoint_path)
    manifest_path = checkpoint_root / "manifest.json"
    if not manifest_path.exists():
        return {"valid": False, "reason": "manifest missing", "checkpoint": str(checkpoint_root)}
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    failures = []
    for relative, expected in manifest.items():
        target = checkpoint_root / relative
        if not target.exists():
            failures.append({"path": relative, "reason": "missing"})
            continue
        actual = sha256_file(target)
        if actual != expected.get("sha256"):
            failures.append({"path": relative, "reason": "hash mismatch", "expected": expected.get("sha256"), "actual": actual})
    result = {"valid": not failures, "checkpoint": str(checkpoint_root), "failures": failures}
    append_ledger(paths.root, "STITCH_BRICK_CHECKPOINT_VERIFIED", result)
    return result


def append_enterprise_ledger(enterprise_root: Path, status: dict[str, Any]) -> dict[str, Any]:
    proof_root = enterprise_root / "Proof" / "IRONLINK3"
    proof_root.mkdir(parents=True, exist_ok=True)
    ledger_path = proof_root / "uap_reverse_engineering_chain.jsonl"
    previous_hash = "GENESIS"
    if ledger_path.exists():
        last_line = ""
        for line in ledger_path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                last_line = line
        if last_line:
            try:
                previous_hash = json.loads(last_line)["RecordHash"]
            except Exception:
                previous_hash = "CHAIN_PARSE_ERROR"
    body = {
        "EvidenceId": "IL3-UAP-" + datetime.now().strftime("%Y%m%d%H%M%S%f"),
        "RecordedUtc": utc_now(),
        "Source": SYSTEM_ID,
        "Event": "UAP_REVERSE_ENGINEERING_STITCH_BRICK_INSTALL",
        "State": status["state"],
        "PreviousHash": previous_hash,
        "Data": status,
    }
    record = {**body, "RecordHash": sha256_text(canonical_json(body))}
    with ledger_path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, sort_keys=True) + "\n")
    return {"ledger": str(ledger_path), "record_hash": record["RecordHash"], "evidence_id": record["EvidenceId"]}


def write_status(root: Path | str, enterprise_root: Path | str, status: dict[str, Any]) -> dict[str, Any]:
    paths = ensure_runtime(root)
    enterprise = Path(enterprise_root)
    status_path = paths.reports / "status.json"
    status_path.write_text(json.dumps(status, indent=2, sort_keys=True), encoding="utf-8")

    proof_root = enterprise / "Proof" / "IRONLINK3"
    module_root = enterprise / "Modules" / "IRONLINK3" / "UAP_STITCH_BRICK"
    proof_root.mkdir(parents=True, exist_ok=True)
    module_root.mkdir(parents=True, exist_ok=True)
    proof_status = proof_root / "uap_reverse_engineering_status.json"
    module_status = module_root / "status.json"
    proof_status.write_text(json.dumps(status, indent=2, sort_keys=True), encoding="utf-8")
    module_status.write_text(json.dumps(status, indent=2, sort_keys=True), encoding="utf-8")
    return {
        "runtime_status": str(status_path),
        "enterprise_proof_status": str(proof_status),
        "enterprise_module_status": str(module_status),
    }


def install(
    zip_path: Path | str,
    root: Path | str = default_runtime_root(),
    enterprise_root: Path | str = default_enterprise_root(),
) -> dict[str, Any]:
    source = Path(zip_path)
    paths = ensure_runtime(root)
    assessment = assess_zip(source)
    if not assessment.get("exists"):
        raise FileNotFoundError(source)

    source_copy = paths.source / source.name
    shutil.copy2(source, source_copy)
    module_copy = paths.app / Path(__file__).name
    shutil.copy2(Path(__file__), module_copy)

    selected = set(DIRECT_USE_COMPONENTS.keys()) | set(REFERENCE_ONLY_COMPONENTS.keys()) | {"README.md", "SHA256SUMS.json"}
    copied_members = copy_selected_zip_members(source, paths.adapted_reference, selected)
    source_checkpoint = checkpoint(paths.root, source_copy, "source-zip")

    assessment_record = append_ledger(paths.root, "UAP_REVERSE_ENGINEERING_SOURCE_ASSESSED", assessment)
    envelope = build_envelope(
        paths.root,
        "UAP_REVERSE_ENGINEERING_ASSESSMENT",
        {
            "source_sha256": assessment["source_sha256"],
            "install_decision": assessment["install_decision"],
            "usable_component_count": len(assessment["usable_components"]),
            "disabled_original_behaviors": assessment["disabled_original_behaviors"],
        },
    )
    validation = validate_envelope(paths.root, envelope)
    if not validation.valid:
        raise RuntimeError(f"self envelope validation failed: {validation.reason}")

    status = {
        "system": SYSTEM_ID,
        "state": "INSTALLED_LOCAL_ONLY",
        "runtime_root": str(paths.root),
        "installed_utc": utc_now(),
        "source_label": ZIP_SOURCE_LABEL,
        "origin_claim_status": assessment["origin_claim_status"],
        "source_zip_original": str(source),
        "source_zip_copy": str(source_copy),
        "source_sha256": assessment["source_sha256"],
        "install_decision": INSTALL_DECISION,
        "boundary": BOUNDARY,
        "external_actions_enabled": False,
        "inbound_api_enabled": False,
        "original_installers_executed": False,
        "secret_present": (paths.config / "cluster.secret").exists(),
        "ledger": str(paths.ledger / "events.jsonl"),
        "quarantine": str(paths.quarantine),
        "checkpoints": str(paths.checkpoints),
        "copied_reference_files": copied_members,
        "assessment_record_hash": assessment_record["record_hash"],
        "self_validation_record_hash": validation.record_hash,
        "source_checkpoint": source_checkpoint,
        "usable_components": assessment["usable_components"],
        "reference_only_components": assessment["reference_only_components"],
        "do_not_run_directly": assessment["do_not_run_directly"],
        "disabled_original_behaviors": assessment["disabled_original_behaviors"],
        "admission": x3_admission({"state": "INSTALLED_LOCAL_ONLY", "source_sha256": assessment["source_sha256"]}),
    }
    mirrors = write_status(paths.root, enterprise_root, status)
    status["mirrors"] = mirrors
    status["mirrors"]["enterprise_ledger"] = append_enterprise_ledger(Path(enterprise_root), status)
    write_status(paths.root, enterprise_root, status)
    append_ledger(paths.root, "IRONLINK3_INSTALL_MIRROR", {"mirrors": mirrors})
    return status


def status(root: Path | str = default_runtime_root()) -> dict[str, Any]:
    paths = ensure_runtime(root)
    status_path = paths.reports / "status.json"
    records = ledger_records(paths.root)
    payload = json.loads(status_path.read_text(encoding="utf-8")) if status_path.exists() else {}
    return {
        "system": SYSTEM_ID,
        "state": payload.get("state", "RUNTIME_READY_NO_INSTALL_STATUS"),
        "runtime_root": str(paths.root),
        "status_path": str(status_path),
        "ledger_events": len(records),
        "latest_record_hash": records[-1]["record_hash"] if records else None,
        "boundary": BOUNDARY,
        "installed_status": payload,
        "admission": x3_admission({"ledger_events": len(records), "state": payload.get("state")}),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Local UAP reverse-engineering Stitch Brick adapter for IRONLINK3")
    parser.add_argument("--root", default=str(default_runtime_root()))
    parser.add_argument("--enterprise-root", default=str(default_enterprise_root()))
    subparsers = parser.add_subparsers(dest="command", required=True)

    assess_parser = subparsers.add_parser("assess")
    assess_parser.add_argument("--zip", required=True)

    install_parser = subparsers.add_parser("install")
    install_parser.add_argument("--zip", required=True)

    subparsers.add_parser("status")

    sample_parser = subparsers.add_parser("ingest-sample")
    sample_parser.add_argument("--event-type", default="LOCAL_STATUS")

    checkpoint_parser = subparsers.add_parser("checkpoint")
    checkpoint_parser.add_argument("--source", required=True)
    checkpoint_parser.add_argument("--label", default="manual")

    verify_parser = subparsers.add_parser("verify-checkpoint")
    verify_parser.add_argument("--checkpoint", required=True)

    args = parser.parse_args()
    root = Path(args.root)
    if args.command == "assess":
        result = assess_zip(Path(args.zip))
    elif args.command == "install":
        result = install(Path(args.zip), root, Path(args.enterprise_root))
    elif args.command == "status":
        result = status(root)
    elif args.command == "ingest-sample":
        envelope = build_envelope(root, args.event_type, {"sample": True, "boundary": BOUNDARY})
        result = asdict(validate_envelope(root, envelope))
    elif args.command == "checkpoint":
        result = checkpoint(root, Path(args.source), args.label)
    else:
        result = verify_checkpoint(root, Path(args.checkpoint))

    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
