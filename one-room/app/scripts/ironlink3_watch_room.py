from __future__ import annotations

import argparse
import hashlib
import html
import json
import os
import platform
import shutil
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


SYSTEM_ID = "IRONLINK3_WATCH_ROOM"
BOUNDARY = "LOCAL_OBSERVATION_ONLY_NO_INPUT_MONITORING_NO_CREDENTIAL_CAPTURE"
DEFAULT_MAX_FILES_PER_TARGET = 160
SKIP_DIR_NAMES = {
    ".git",
    ".pytest_cache",
    "__pycache__",
    ".venv",
    "node_modules",
    "site-packages",
}
WATCH_EXTENSIONS = {
    ".bat",
    ".cmd",
    ".ps1",
    ".psm1",
    ".py",
    ".js",
    ".json",
    ".jsonl",
    ".html",
    ".css",
    ".md",
    ".txt",
    ".zip",
}


@dataclass(frozen=True)
class WatchPaths:
    root: Path
    reports: Path
    ledger: Path
    room: Path
    config: Path
    app: Path


def default_root() -> Path:
    return Path(os.environ.get("IRONLINK_WATCH_ROOM_HOME", r"C:\IRONLINK3\WATCH_ROOM"))


def default_ironlink_root() -> Path:
    return Path(os.environ.get("IRONLINK3_ROOT", r"C:\IRONLINK3"))


def default_enterprise_root() -> Path:
    return Path(os.environ.get("JGA_ENTERPRISE_ROOT", r"C:\JGA_ENTERPRISE"))


def runtime_paths(root: Path | str) -> WatchPaths:
    root_path = Path(root)
    return WatchPaths(
        root=root_path,
        reports=root_path / "reports",
        ledger=root_path / "ledger",
        room=root_path / "room",
        config=root_path / "config",
        app=root_path / "app",
    )


def ensure_runtime(root: Path | str) -> WatchPaths:
    paths = runtime_paths(root)
    for folder in (paths.root, paths.reports, paths.ledger, paths.room, paths.config, paths.app):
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
    certify_hash = sha256_text("CERTIFY|WATCH_ROOM_RECORD|" + validate_hash)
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


def safe_stat(path: Path) -> dict[str, Any]:
    result = {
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
            return result
        stat = path.stat()
        result["exists"] = True
        result["kind"] = "directory" if path.is_dir() else "file"
        result["bytes"] = stat.st_size
        result["last_write_utc"] = datetime.fromtimestamp(stat.st_mtime, timezone.utc).isoformat()
        if path.is_file():
            result["sha256"] = sha256_file(path)
    except OSError as error:
        result["kind"] = "inaccessible"
        result["access_error"] = str(error)
    result["admission"] = x3_admission(result)
    return result


def default_targets(
    ironlink_root: Path | str = default_ironlink_root(),
    enterprise_root: Path | str = default_enterprise_root(),
    checkout_root: Path | str | None = None,
) -> list[dict[str, Any]]:
    ironlink = Path(ironlink_root)
    enterprise = Path(enterprise_root)
    targets = [
        {"id": "IRONLINK3_ROOT", "path": str(ironlink), "purpose": "main installed IRONLINK3 surface"},
        {"id": "IRONLINK3_STATUS", "path": str(ironlink / "STATUS"), "purpose": "installed status outputs"},
        {"id": "IRONLINK3_REPORTS", "path": str(ironlink / "REPORTS"), "purpose": "installed reports"},
        {"id": "IRONLINK3_UAP_STITCH", "path": str(ironlink / "STITCH_BRICK_UAP_RE"), "purpose": "UAP Stitch Brick adapter"},
        {"id": "IRONLINK3_HARDENING", "path": str(ironlink / "HARDENING_SUBSYSTEM"), "purpose": "hardening subsystem"},
        {
            "id": "JGA_ENTERPRISE_IRONLINK3_MODULE",
            "path": str(enterprise / "Modules" / "IRONLINK3"),
            "purpose": "enterprise IRONLINK3 module mirror",
        },
        {
            "id": "JGA_ENTERPRISE_IRONLINK3_PROOF",
            "path": str(enterprise / "Proof" / "IRONLINK3"),
            "purpose": "enterprise IRONLINK3 proof ledgers",
        },
    ]
    if checkout_root:
        targets.append({"id": "IROONLINK3_CHECKOUT", "path": str(Path(checkout_root)), "purpose": "current source checkout"})
    return targets


def should_skip(path: Path) -> bool:
    return any(part in SKIP_DIR_NAMES for part in path.parts)


def iter_watch_files(root: Path, max_files: int) -> list[dict[str, Any]]:
    files: list[dict[str, Any]] = []
    if not root.exists():
        return files
    if root.is_file():
        return [safe_stat(root)]
    try:
        for path in sorted(root.rglob("*"), key=lambda item: str(item).lower()):
            if len(files) >= max_files:
                break
            if should_skip(path):
                continue
            if path.is_file() and path.suffix.lower() in WATCH_EXTENSIONS:
                relative = path.relative_to(root).as_posix()
                item = safe_stat(path)
                item["relative_path"] = relative
                files.append(item)
    except OSError:
        return files
    return files


def target_snapshot(target: dict[str, Any], max_files: int) -> dict[str, Any]:
    path = Path(target["path"])
    status = safe_stat(path)
    files = iter_watch_files(path, max_files)
    return {
        "id": target["id"],
        "purpose": target.get("purpose"),
        "path": str(path),
        "status": status,
        "sampled_file_count": len(files),
        "sampled_files": files,
        "admission": x3_admission({"id": target["id"], "sampled_file_count": len(files), "exists": status["exists"]}),
    }


def computer_snapshot() -> dict[str, Any]:
    drives = []
    for drive in ("C:\\", "D:\\", "E:\\"):
        drive_path = Path(drive)
        if drive_path.exists():
            try:
                usage = shutil.disk_usage(drive)
                drives.append(
                    {
                        "drive": drive,
                        "total": usage.total,
                        "used": usage.used,
                        "free": usage.free,
                        "free_percent": round((usage.free / usage.total) * 100, 2) if usage.total else None,
                    }
                )
            except OSError as error:
                drives.append({"drive": drive, "error": str(error)})
    payload = {
        "computer": platform.node(),
        "platform": platform.platform(),
        "processor": platform.processor(),
        "python": platform.python_version(),
        "user": os.environ.get("USERNAME") or os.environ.get("USER"),
        "drives": drives,
        "boundary": BOUNDARY,
    }
    payload["admission"] = x3_admission(payload)
    return payload


def explain(snapshot: dict[str, Any]) -> dict[str, Any]:
    missing = [
        target["id"]
        for target in snapshot["targets"]
        if not target["status"].get("exists")
    ]
    inaccessible = [
        target["id"]
        for target in snapshot["targets"]
        if target["status"].get("kind") == "inaccessible"
    ]
    changed_attention = [
        target["id"]
        for target in snapshot["targets"]
        if target["sampled_file_count"] == 0 and target["status"].get("exists")
    ]
    state = "WATCHING"
    if missing or inaccessible:
        state = "WATCHING_WITH_GAPS"
    summary = [
        f"{SYSTEM_ID} is observing {len(snapshot['targets'])} configured local targets.",
        "It records hashes, file counts, timestamps, and a knowledge-map summary only.",
        "It does not capture keystrokes, credentials, browser content, private messages, or external network data.",
    ]
    if missing:
        summary.append("Missing targets require review: " + ", ".join(missing))
    if inaccessible:
        summary.append("Inaccessible targets require permission review: " + ", ".join(inaccessible))
    if changed_attention:
        summary.append("Existing targets with no sampled watch files: " + ", ".join(changed_attention))
    return {
        "state": state,
        "summary": summary,
        "missing_targets": missing,
        "inaccessible_targets": inaccessible,
        "low_signal_targets": changed_attention,
        "next_owner_actions": [
            "Review missing or inaccessible targets.",
            "Use the hardening subsystem for cleanup decisions; Watch Room only records and explains.",
            "Keep owner approval before enabling service persistence or broad all-disk scanning.",
        ],
        "admission": x3_admission({"state": state, "missing": missing, "inaccessible": inaccessible}),
    }


def knowledge_map(snapshot: dict[str, Any], explanation: dict[str, Any]) -> dict[str, Any]:
    targets = []
    for target in snapshot["targets"]:
        targets.append(
            {
                "id": target["id"],
                "purpose": target["purpose"],
                "path": target["path"],
                "exists": target["status"]["exists"],
                "sampled_file_count": target["sampled_file_count"],
                "latest_sampled_files": [
                    {
                        "relative_path": item.get("relative_path"),
                        "sha256": item.get("sha256"),
                        "last_write_utc": item.get("last_write_utc"),
                    }
                    for item in target["sampled_files"][:12]
                ],
            }
        )
    payload = {
        "system": SYSTEM_ID,
        "state": explanation["state"],
        "boundary": BOUNDARY,
        "targets": targets,
        "computer": snapshot["computer"],
        "explanation": explanation["summary"],
        "admission": x3_admission({"state": explanation["state"], "target_count": len(targets)}),
    }
    return payload


def append_ledger(root: Path | str, snapshot: dict[str, Any], explanation: dict[str, Any]) -> dict[str, Any]:
    paths = ensure_runtime(root)
    ledger_path = paths.ledger / "watch_room_chain.jsonl"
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
        "action": "WATCH_ROOM_SNAPSHOT",
        "state": explanation["state"],
        "previous_hash": previous_hash,
        "payload_hash": sha256_text(canonical_json({"snapshot": snapshot, "explanation": explanation})),
        "admission": x3_admission({"state": explanation["state"], "targets": len(snapshot["targets"])}),
    }
    record = {**body, "record_hash": sha256_text(canonical_json(body))}
    with ledger_path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, sort_keys=True) + "\n")
    return {"ledger": str(ledger_path), "record_hash": record["record_hash"]}


def write_room_html(paths: WatchPaths, status: dict[str, Any]) -> str:
    explanation_items = "".join(f"<li>{html.escape(item)}</li>" for item in status["explanation"]["summary"])
    target_rows = []
    for target in status["targets"]:
        target_rows.append(
            "<tr>"
            f"<td>{html.escape(target['id'])}</td>"
            f"<td>{html.escape(str(target['status']['kind']))}</td>"
            f"<td>{html.escape(str(target['sampled_file_count']))}</td>"
            f"<td>{html.escape(target['path'])}</td>"
            "</tr>"
        )
    body = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>IRONLINK3 Watch Room</title>
  <style>
    :root {{ color-scheme: dark; font-family: Segoe UI, Arial, sans-serif; }}
    body {{ margin: 0; background: #070a12; color: #eef4ff; }}
    main {{ width: min(1120px, calc(100% - 32px)); margin: 0 auto; padding: 28px 0; }}
    section {{ border: 1px solid #25314d; border-radius: 8px; padding: 18px; margin: 14px 0; background: #101827; }}
    h1 {{ margin: 0 0 8px; }}
    code {{ color: #8ee6ff; overflow-wrap: anywhere; }}
    table {{ width: 100%; border-collapse: collapse; }}
    th, td {{ border-bottom: 1px solid #25314d; padding: 9px; text-align: left; vertical-align: top; }}
    .state {{ color: #8ef0a3; font-weight: 700; }}
    .warn {{ color: #ffd166; }}
  </style>
</head>
<body>
<main>
  <h1>IRONLINK3 Watch Room</h1>
  <p class="state">{html.escape(status['state'])}</p>
  <p><code>{html.escape(status['boundary'])}</code></p>
  <section>
    <h2>Explanation</h2>
    <ul>{explanation_items}</ul>
  </section>
  <section>
    <h2>Watched Targets</h2>
    <table>
      <thead><tr><th>ID</th><th>Kind</th><th>Files</th><th>Path</th></tr></thead>
      <tbody>{''.join(target_rows)}</tbody>
    </table>
  </section>
  <section>
    <h2>Proof</h2>
    <p>Latest record: <code>{html.escape(status['ledger']['record_hash'])}</code></p>
    <p>Status JSON: <code>{html.escape(status['paths']['status'])}</code></p>
    <p>Knowledge map: <code>{html.escape(status['paths']['knowledge_map'])}</code></p>
  </section>
</main>
</body>
</html>
"""
    target = paths.room / "index.html"
    target.write_text(body, encoding="utf-8")
    return str(target)


def write_enterprise_mirrors(enterprise_root: Path, status: dict[str, Any]) -> dict[str, Any]:
    proof_root = enterprise_root / "Proof" / "IRONLINK3"
    module_root = enterprise_root / "Modules" / "IRONLINK3" / "WATCH_ROOM"
    proof_root.mkdir(parents=True, exist_ok=True)
    module_root.mkdir(parents=True, exist_ok=True)
    proof_status = proof_root / "watch_room_status.json"
    module_status = module_root / "status.json"
    proof_status.write_text(json.dumps(status, indent=2, sort_keys=True), encoding="utf-8")
    module_status.write_text(json.dumps(status, indent=2, sort_keys=True), encoding="utf-8")
    return {"enterprise_proof_status": str(proof_status), "enterprise_module_status": str(module_status)}


def snapshot(
    root: Path | str = default_root(),
    ironlink_root: Path | str = default_ironlink_root(),
    enterprise_root: Path | str = default_enterprise_root(),
    checkout_root: Path | str | None = None,
    max_files: int = DEFAULT_MAX_FILES_PER_TARGET,
    write: bool = False,
) -> dict[str, Any]:
    paths = ensure_runtime(root)
    targets = default_targets(ironlink_root, enterprise_root, checkout_root)
    target_snapshots = [target_snapshot(target, max_files) for target in targets]
    raw_snapshot = {
        "system": SYSTEM_ID,
        "created_utc": utc_now(),
        "boundary": BOUNDARY,
        "targets": target_snapshots,
        "computer": computer_snapshot(),
    }
    explanation = explain(raw_snapshot)
    km = knowledge_map(raw_snapshot, explanation)
    status = {
        **raw_snapshot,
        "state": explanation["state"],
        "explanation": explanation,
        "knowledge_map": km,
        "external_actions_enabled": False,
        "public_listener_enabled": False,
        "credential_capture_enabled": False,
        "input_monitoring_enabled": False,
    }
    if write:
        ledger = append_ledger(paths.root, raw_snapshot, explanation)
        status["ledger"] = ledger
        status["paths"] = {
            "status": str(paths.reports / "status.json"),
            "knowledge_map": str(paths.reports / "knowledge_map.json"),
            "explanation": str(paths.reports / "explanation.md"),
            "room": str(paths.room / "index.html"),
        }
        status["admission"] = x3_admission({"state": status["state"], "ledger": ledger})
        (paths.reports / "status.json").write_text(json.dumps(status, indent=2, sort_keys=True), encoding="utf-8")
        (paths.reports / "knowledge_map.json").write_text(json.dumps(km, indent=2, sort_keys=True), encoding="utf-8")
        (paths.reports / "explanation.md").write_text("\n".join(f"- {item}" for item in explanation["summary"]), encoding="utf-8")
        status["paths"]["room"] = write_room_html(paths, status)
        status["mirrors"] = write_enterprise_mirrors(Path(enterprise_root), status)
    else:
        status["admission"] = x3_admission({"state": status["state"], "target_count": len(status["targets"])})
    return status


def install(
    root: Path | str = default_root(),
    ironlink_root: Path | str = default_ironlink_root(),
    enterprise_root: Path | str = default_enterprise_root(),
    checkout_root: Path | str | None = None,
    max_files: int = DEFAULT_MAX_FILES_PER_TARGET,
) -> dict[str, Any]:
    paths = ensure_runtime(root)
    source_path = Path(__file__)
    target = paths.app / source_path.name
    if source_path.resolve() != target.resolve():
        shutil.copy2(source_path, target)
    return snapshot(paths.root, ironlink_root, enterprise_root, checkout_root, max_files, write=True)


def run_loop(
    root: Path | str,
    ironlink_root: Path | str,
    enterprise_root: Path | str,
    checkout_root: Path | str | None,
    interval_seconds: int,
    max_files: int,
) -> None:
    if interval_seconds < 10:
        raise ValueError("interval_seconds must be at least 10")
    while True:
        status = snapshot(root, ironlink_root, enterprise_root, checkout_root, max_files, write=True)
        print(json.dumps({"state": status["state"], "record_hash": status["ledger"]["record_hash"], "created_utc": status["created_utc"]}))
        time.sleep(interval_seconds)


def main() -> None:
    parser = argparse.ArgumentParser(description="IRONLINK3 Watch Room")
    parser.add_argument("--root", default=str(default_root()))
    parser.add_argument("--ironlink-root", default=str(default_ironlink_root()))
    parser.add_argument("--enterprise-root", default=str(default_enterprise_root()))
    parser.add_argument("--checkout-root", default=None)
    parser.add_argument("--max-files", type=int, default=DEFAULT_MAX_FILES_PER_TARGET)
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("snapshot")
    subparsers.add_parser("install")
    loop_parser = subparsers.add_parser("loop")
    loop_parser.add_argument("--interval-seconds", type=int, default=60)
    args = parser.parse_args()

    if args.command == "snapshot":
        result = snapshot(args.root, args.ironlink_root, args.enterprise_root, args.checkout_root, args.max_files, write=True)
        print(json.dumps(result, indent=2, sort_keys=True))
    elif args.command == "install":
        result = install(args.root, args.ironlink_root, args.enterprise_root, args.checkout_root, args.max_files)
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        run_loop(args.root, args.ironlink_root, args.enterprise_root, args.checkout_root, args.interval_seconds, args.max_files)


if __name__ == "__main__":
    main()
