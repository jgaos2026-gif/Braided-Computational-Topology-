from __future__ import annotations

import json
import subprocess
import time
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "WATCHDOG.ps1"


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def main() -> None:
    require(SCRIPT.exists(), "WATCHDOG.ps1 missing")

    source = SCRIPT.read_text(encoding="utf-8")
    forbidden_terms = [
        "git pull",
        "Invoke-WebRequest",
        "Invoke-RestMethod",
        "Start-BitsTransfer",
        "curl ",
        "wget ",
        "System.Net.WebClient",
        "repo_pulls_enabled = $true",
        "hack_back = $true",
        "external_actions_enabled = $true",
    ]
    for term in forbidden_terms:
        require(term not in source, f"watchdog includes forbidden term: {term}")

    output_root = ROOT / "state" / f"watchdog-test-{int(time.time())}"
    command = [
        "powershell",
        "-NoProfile",
        "-ExecutionPolicy",
        "Bypass",
        "-File",
        str(SCRIPT),
        "-Once",
        "-OutputRoot",
        str(output_root),
        "-Actor",
        "TestHarness",
    ]
    completed = subprocess.run(command, cwd=ROOT, text=True, capture_output=True, timeout=30)
    require(completed.returncode == 0, completed.stderr or completed.stdout)

    status_path = output_root / "reports" / "WatchdogStatus.json"
    log_path = output_root / "logs" / "Heartbeat.log"
    ledger_path = output_root / "proof" / "watchdog_ledger.jsonl"
    require(status_path.exists(), "status JSON was not created")
    require(log_path.exists(), "heartbeat log was not created")
    require(ledger_path.exists(), "proof ledger was not created")

    status = json.loads(status_path.read_text(encoding="utf-8-sig"))
    require(status["system"] == "IRONLINK3", "wrong system identity")
    require(status["public_label"] == "IRONCLAW3 Watchdog", "wrong public label")
    require(status["boundary"] == "LOCAL_DEFENSIVE_CONTROL_ONLY_NO_HACKBACK", "boundary mismatch")
    require(status["repo_pulls_enabled"] is False, "repo pulls must stay disabled")
    require(status["external_actions_enabled"] is False, "external actions must stay disabled")
    require(status["hack_back"] is False, "hack-back must stay disabled")
    require(status["admission"]["required_passes"] == 3, "X3 admission missing")
    require(len(status["source_paths"]) >= 4, "source snapshot should include IRONLINK3 proof paths")
    require(
        all(item["admission"]["required_passes"] == 3 for item in status["source_paths"]),
        "source paths must include X3 admission",
    )

    nodes = {node["id"]: node for node in status["nodes"]}
    require("OASIS" in nodes and "OASIS_PRIME" in nodes and "AVA_BRICKOS" in nodes, "OASIS unity nodes incomplete")
    require("PHENOX_TRIO" in nodes and "STITCHBRIDGE" in nodes, "Phenox/StitchBridge nodes incomplete")
    require(nodes["SB670"]["state"] == "SOURCE_PENDING", "SB670 must remain source-pending")
    require("SB688" in nodes and "SB689" in nodes and "SB712" in nodes and "SBT800" in nodes, "SB node set incomplete")

    topology = status["topology"]
    require(status["oasis_unity"]["state"] == "LOCAL_UNITY_WIRED", "OASIS unity state missing")
    require("OASIS_PRIME_SYNC" in status["oasis_unity"]["controls"], "OASIS Prime control missing")
    require("STITCHBRIDGE" in topology["room_unity"]["rooms"], "StitchBridge room missing from topology")
    require(topology["bct_doctrine"]["name"] == "Braided Computational Topology", "BCT doctrine missing")
    require(topology["stitch_brick_family"]["source_boundary"] == "SB670_REMAINS_OWNER_NAMED_SOURCE_PENDING", "Stitch Brick boundary mismatch")
    require(topology["recovery_triad"]["state"] == "OWNER_GATED_STANDBY", "recovery triad must stay owner-gated")
    require("STITCH_BRICK" in topology["stitch_brick_family"]["members"], "Stitch Brick family member missing")
    require(
        status["phoenix_master_patrol"]["stitch_brick_family_recovery"]["source_boundary"]
        == "SB670_REMAINS_OWNER_NAMED_SOURCE_PENDING",
        "Phoenix/Stitch recovery must keep SB670 source-pending",
    )

    ledger_lines = [line for line in ledger_path.read_text(encoding="utf-8-sig").splitlines() if line.strip()]
    require(len(ledger_lines) == 1, "one heartbeat should create one ledger record")
    record = json.loads(ledger_lines[0])
    require(record["action"] == "WATCHDOG_HEARTBEAT", "wrong ledger action")
    require(record["prev_hash"] == "GENESIS", "first ledger hash must begin at GENESIS")
    require(record["record_hash"] == status["latest_record_hash"], "status must point to latest ledger record")

    print("JGAOS2026-GIF watchdog verification passed.")


if __name__ == "__main__":
    main()
