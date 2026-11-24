from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = ROOT / "scripts" / "ironlink3_sovereign_pairing.py"

spec = importlib.util.spec_from_file_location("ironlink3_sovereign_pairing", MODULE_PATH)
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


def main() -> None:
    source = MODULE_PATH.read_text(encoding="utf-8").lower()
    forbidden_terms = ["new-netfirewallrule", "set-netfirewallprofile", "remove-item", "shutil.rmtree", "keylog"]
    for term in forbidden_terms:
        require(term not in source, f"sovereign pairing includes forbidden term: {term}")

    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        runtime = base / "SOVEREIGN_PAIRING"
        ironlink = base / "IRONLINK3"
        enterprise = base / "JGA_ENTERPRISE"
        checkout = base / "checkout"

        write(ironlink / "IRONLINK3.bat")
        write(ironlink / "STATUS" / "JGA_BRAIDED_STATUS.json", json.dumps({"state": "ok"}))
        write(ironlink / "STITCH_BRICK_UAP_RE" / "reports" / "status.json", json.dumps({"state": "ok"}))
        write(ironlink / "STITCH_BRICK_UAP_RE" / "ledger" / "events.jsonl", "")
        write(enterprise / "Modules" / "IRONLINK3" / "status.json", json.dumps({"state": "ok"}))
        write(enterprise / "Proof" / "IRONLINK3" / "uap_reverse_engineering_status.json", json.dumps({"state": "ok"}))
        write(checkout / "index.html", "<html></html>")

        status = module.write_status(runtime, ironlink, enterprise, checkout)
        require(status["system"] == module.SYSTEM_ID, "wrong system")
        require(status["state"] == module.STATE_PAIRED, "pairing should be active")
        require(status["trust_default"] == "NO_TRUST", "no-trust default missing")
        require(status["owner_gate_required"] is True, "owner gate missing")
        require(status["external_actions_enabled"] is False, "external actions must stay disabled")
        require(status["public_listener_enabled"] is False, "public listener must stay disabled")
        require(len(status["nodes"]) == 2, "expected two sovereign nodes")
        require(all(node["sovereign"] is True for node in status["nodes"]), "nodes must be sovereign")
        require(status["paired_systems"] == [["IRONLINK3", "STITCH_BRICK"]], "pairing mismatch")
        require(len(status["communication_channels"]) >= 5, "communication channels missing")
        require(all(channel["paired"] is True for channel in status["communication_channels"]), "channels must be paired")
        require("ONE_PROOF_ROOM_FOR_SHARED_EVIDENCE" in status["constitution"]["laws"], "proof law missing")
        require("ONE_CONTROL_ROOM_FOR_SHARED_COMMAND_VISIBILITY" in status["constitution"]["laws"], "control law missing")
        require("EACH_SOVEREIGN_HAS_OWN_MEMORY_BRAID" in status["constitution"]["laws"], "memory braid law missing")
        require(len(status["memory_braids"]) == 2, "expected two memory braids")
        memory_ids = {item["sovereign_id"] for item in status["memory_braids"]}
        require(memory_ids == {"IRONLINK3", "STITCH_BRICK"}, "memory braid ownership mismatch")
        require(all(item["stores_private_content"] is False for item in status["memory_braids"]), "memory braids must not store private content")
        require(all(item["trusted_by_default"] is False for item in status["memory_braids"]), "memory braids must keep no-trust default")
        require(status["admission"]["required_passes"] == 3, "X3 admission missing")
        require((runtime / "reports" / "status.json").exists(), "runtime status missing")
        require((runtime / "constitution" / "constitution.json").exists(), "constitution file missing")
        require((runtime / "reports" / "memory_braids.json").exists(), "memory braid report missing")
        require((runtime / "memory" / "IRONLINK3" / "memory_braid.jsonl").exists(), "IRONLINK3 memory ledger missing")
        require((runtime / "memory" / "STITCH_BRICK" / "memory_braid.jsonl").exists(), "Stitch Brick memory ledger missing")
        require((enterprise / "Proof" / "IRONLINK3" / "sovereign_memory_braids.json").exists(), "enterprise memory proof missing")
        require((enterprise / "Proof" / "IRONLINK3" / "sovereign_pairing_status.json").exists(), "enterprise proof missing")
        require((enterprise / "Modules" / "IRONLINK3" / "SOVEREIGN_PAIRING" / "status.json").exists(), "enterprise module missing")

    print("IRONLINK3 sovereign pairing verification passed.")


if __name__ == "__main__":
    main()
