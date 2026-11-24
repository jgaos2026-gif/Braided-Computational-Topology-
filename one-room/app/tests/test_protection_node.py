from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = ROOT / "scripts" / "jgaos_protection_node.py"


spec = importlib.util.spec_from_file_location("jgaos_protection_node", MODULE_PATH)
module = importlib.util.module_from_spec(spec)
assert spec.loader is not None
sys.modules[spec.name] = module
spec.loader.exec_module(module)


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def main() -> None:
    state = module.load_state()
    require(state["leader"] == "SB-T-800", "T800 must lead the node system")
    require(state["hack_back"] is False, "hack-back must stay disabled")
    require("SB688" in state["lineage"], "SB688 lineage missing")
    require("SB712" in state["lineage"], "SB712 lineage missing")
    require("IRONCLAW3" in state["lineage"], "IRONCLAW3 lineage missing")
    require(state["phoenix_triad"] == ["TRUTH", "WARRIOR", "PHOENIX"], "Phoenix Triad mismatch")
    require(state["oasis_unity"]["id"] == "OASIS_UNITY_CONTROL_ROOM", "OASIS unity room missing")
    require("OASIS_PRIME" in state["oasis_unity"]["rooms"], "OASIS Prime unity room missing")
    require("AVA_BRICKOS" in state["oasis_unity"]["rooms"], "AVA unity room missing")
    require("PHENOX_TRIO_SYNC" in state["oasis_unity"]["controls"], "Phenox Trio control missing")
    require("STITCHBRIDGE_SYNC" in state["oasis_unity"]["controls"], "StitchBridge control missing")

    source = MODULE_PATH.read_text(encoding="utf-8").lower()
    forbidden_terms = ["socket", "requests", "urllib", "ftplib", "telnetlib"]
    for term in forbidden_terms:
        require(term not in source, f"unexpected network-capable import/string: {term}")

    launcher = ROOT / "Start-ProtectionNode.ps1"
    completed = subprocess.run(
        [
            "powershell",
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(launcher),
            "-Command",
            "status",
            "-Actor",
            "TestHarness",
        ],
        cwd=ROOT,
        text=True,
        capture_output=True,
        timeout=30,
    )
    require(completed.returncode == 0, completed.stderr or completed.stdout)
    require("LOCAL_DEFENSIVE_CONTROL_ONLY" in completed.stdout, "launcher status missing boundary")

    print("JGAOS2026-GIF protection node verification passed.")


if __name__ == "__main__":
    main()
