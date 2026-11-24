from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = ROOT / "scripts" / "ironlink3_hardening_subsystem.py"

spec = importlib.util.spec_from_file_location("ironlink3_hardening_subsystem", MODULE_PATH)
module = importlib.util.module_from_spec(spec)
assert spec.loader is not None
sys.modules[spec.name] = module
spec.loader.exec_module(module)


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def write(path: Path, text: str = "ok") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def write_chain(path: Path, previous_key: str, hash_key: str, value: str) -> None:
    write(path, json.dumps({previous_key: "GENESIS", hash_key: value}, sort_keys=True) + "\n")


def create_required_files(ironlink: Path, enterprise: Path, checkout: Path) -> None:
    required = module.critical_files(ironlink, enterprise, checkout)
    mirror_payload = json.dumps({"state": "INSTALLED_LOCAL_ONLY"}, sort_keys=True)
    for path in required:
        if path.name == "status.json" and ("UAP_STITCH_BRICK" in str(path) or "STITCH_BRICK_UAP_RE" in str(path)):
            write(path, mirror_payload)
        elif path.name == "events.jsonl":
            write_chain(path, "previous_hash", "record_hash", "local-uap-chain-ok")
        elif path.name == "uap_reverse_engineering_chain.jsonl":
            write_chain(path, "PreviousHash", "RecordHash", "enterprise-uap-chain-ok")
        elif path.suffix == ".jsonl":
            write(path, json.dumps({"state": "ok"}, sort_keys=True) + "\n")
        elif path.suffix == ".json":
            write(path, json.dumps({"state": "ok"}))
        else:
            write(path, "ok")

    write(enterprise / "Proof" / "IRONLINK3" / "uap_reverse_engineering_status.json", mirror_payload)
    write(enterprise / "Modules" / "IRONLINK3" / "UAP_STITCH_BRICK" / "status.json", mirror_payload)
    write(ironlink / "STITCH_BRICK_UAP_RE" / "source" / "adapted_reference" / "app" / "common.py", "expected")


def main() -> None:
    source = MODULE_PATH.read_text(encoding="utf-8")
    forbidden_terms = ["Remove-Item", "shutil.rmtree", "New-NetFirewallRule", "Set-NetFirewallProfile", "Start-Process"]
    for term in forbidden_terms:
        require(term not in source, f"hardening subsystem includes forbidden term: {term}")

    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        runtime = base / "runtime"
        ironlink = base / "IRONLINK3"
        enterprise = base / "JGA_ENTERPRISE"
        checkout = base / "checkout"
        create_required_files(ironlink, enterprise, checkout)

        result = module.install(runtime, ironlink, enterprise, checkout)
        status = result["status"]
        require(status["system"] == module.SYSTEM_ID, "wrong system")
        require(status["boundary"] == module.BOUNDARY, "boundary mismatch")
        require(status["external_actions_enabled"] is False, "external actions must stay disabled")
        require(status["destructive_actions_enabled"] is False, "destructive actions must stay disabled")
        require(status["state"] in {module.STATE_HARDENED, module.STATE_REVIEW}, "unexpected hardening state")
        require((runtime / "reports" / "status.json").exists(), "local status missing")
        require((runtime / "ledger" / "hardening_chain.jsonl").exists(), "local ledger missing")
        require((enterprise / "Proof" / "IRONLINK3" / "hardening_status.json").exists(), "enterprise proof missing")
        require((enterprise / "Modules" / "IRONLINK3" / "HARDENING" / "status.json").exists(), "enterprise module missing")
        require(status["admission"]["required_passes"] == 3, "X3 admission missing")

        ledger = module.validate_jsonl_chain(runtime / "ledger" / "hardening_chain.jsonl", "previous_hash", "record_hash")
        require(ledger["state"] == "PASS", "local hardening ledger should validate")

    print("IRONLINK3 hardening subsystem verification passed.")


if __name__ == "__main__":
    main()
