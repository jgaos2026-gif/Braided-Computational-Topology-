from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
import zipfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = ROOT / "scripts" / "stitchbrick_sbt800_runtime.py"

spec = importlib.util.spec_from_file_location("stitchbrick_sbt800_runtime", MODULE_PATH)
module = importlib.util.module_from_spec(spec)
assert spec.loader is not None
sys.modules[spec.name] = module
spec.loader.exec_module(module)


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def create_source_zip(path: Path) -> None:
    entries = {
        "README.md": "# local test pack\n",
        "requirements.txt": "fastapi==0.116.1\n",
        "app/common.py": "def ledger(): return 'hash-chain'\n",
        "app/controller.py": "host='0.0.0.0'\n",
        "app/node_agent.py": "def heartbeat(): return True\n",
        "app/sbt800.py": "ALLOWED_EVENTS = []\n",
        "app/stitchbrick.py": "class StitchBrick: pass\n",
        "install-controller.ps1": "New-NetFirewallRule\n",
        "install-node.ps1": "[Environment]::SetEnvironmentVariable('IRONLINK_CONTROLLER','x','Machine')\n",
        "test-system.ps1": "Write-Host ok\n",
    }
    sums = {name: module.sha256_bytes(data.encode("utf-8")) for name, data in entries.items()}
    entries["SHA256SUMS.json"] = json.dumps(sums, sort_keys=True)
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, data in entries.items():
            archive.writestr(name, data)


def main() -> None:
    require(MODULE_PATH.exists(), "runtime module missing")
    source = MODULE_PATH.read_text(encoding="utf-8")
    forbidden_terms = [
        "New-NetFirewallRule",
        "Set-NetFirewallProfile",
        "uvicorn.run(app, host=\"0.0.0.0\"",
        "requests",
        "socket",
        "ftplib",
        "telnetlib",
    ]
    for term in forbidden_terms:
        require(term not in source, f"adapter includes forbidden term: {term}")

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        zip_path = tmp_path / "IronLink3_SBT800_TwoNode.zip"
        runtime_root = tmp_path / "runtime"
        enterprise_root = tmp_path / "enterprise"
        create_source_zip(zip_path)

        assessment = module.assess_zip(zip_path)
        require(assessment["exists"] is True, "assessment did not find zip")
        require(assessment["zip_manifest"]["valid"] is True, "zip manifest should verify")
        require(assessment["origin_claim_status"] == "UNVERIFIED_SOURCE_LABEL_ONLY", "origin boundary missing")
        require(assessment["install_decision"] == "ADAPT_SAFE_LOCAL_MODULES_ONLY", "wrong install decision")
        require(len(assessment["usable_components"]) == 3, "usable component count mismatch")
        require(len(assessment["do_not_run_directly"]) == 2, "installer blocker count mismatch")

        status = module.install(zip_path, runtime_root, enterprise_root)
        require(status["state"] == "INSTALLED_LOCAL_ONLY", "install state mismatch")
        require(status["external_actions_enabled"] is False, "external actions must stay disabled")
        require(status["inbound_api_enabled"] is False, "inbound API must stay disabled")
        require(status["original_installers_executed"] is False, "original installers must not execute")
        require((runtime_root / "reports" / "status.json").exists(), "runtime status missing")
        require((enterprise_root / "Proof" / "IRONLINK3" / "uap_reverse_engineering_status.json").exists(), "proof mirror missing")

        envelope = module.build_envelope(runtime_root, "LOCAL_STATUS", {"ok": True})
        valid = module.validate_envelope(runtime_root, envelope)
        require(valid.valid is True, valid.reason)

        envelope["payload"]["data"]["ok"] = False
        invalid = module.validate_envelope(runtime_root, envelope)
        require(invalid.valid is False, "tampered envelope should fail")
        require(invalid.quarantine_path and Path(invalid.quarantine_path).exists(), "tamper quarantine missing")

        checkpoint = module.checkpoint(runtime_root, zip_path, "test-source")
        verified = module.verify_checkpoint(runtime_root, checkpoint["destination"])
        require(verified["valid"] is True, "checkpoint should verify")

        records = module.ledger_records(runtime_root)
        require(len(records) >= 6, "ledger should contain install, validation, quarantine, and checkpoint records")
        for index, record in enumerate(records):
            expected_previous = "GENESIS" if index == 0 else records[index - 1]["record_hash"]
            require(record["previous_hash"] == expected_previous, "ledger hash chain broken")
            require(record["admission"]["required_passes"] == 3, "ledger record missing X3 admission")

    print("UAP reverse-engineering Stitch Brick runtime verification passed.")


if __name__ == "__main__":
    main()
