from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = ROOT / "scripts" / "ironlink3_watch_room.py"

spec = importlib.util.spec_from_file_location("ironlink3_watch_room", MODULE_PATH)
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
    forbidden_terms = [
        "getasynckeystate",
        "keyboard",
        "keylog",
        "password",
        "remove-item",
        "shutil.rmtree",
        "new-netfirewallrule",
        "socket",
        "requests",
    ]
    for term in forbidden_terms:
        require(term not in source, f"watch room includes forbidden term: {term}")

    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        runtime = base / "WATCH_ROOM"
        ironlink = base / "IRONLINK3"
        enterprise = base / "JGA_ENTERPRISE"
        checkout = base / "checkout"

        write(ironlink / "STATUS" / "JGA_BRAIDED_STATUS.json", json.dumps({"state": "ok"}))
        write(ironlink / "REPORTS" / "status.txt", "ok")
        write(ironlink / "STITCH_BRICK_UAP_RE" / "reports" / "status.json", json.dumps({"state": "ok"}))
        write(ironlink / "HARDENING_SUBSYSTEM" / "reports" / "status.json", json.dumps({"state": "ok"}))
        write(enterprise / "Modules" / "IRONLINK3" / "status.json", json.dumps({"state": "ok"}))
        write(enterprise / "Proof" / "IRONLINK3" / "evidence_chain.jsonl", "")
        write(checkout / "server.js", "module.exports = {};")

        status = module.install(runtime, ironlink, enterprise, checkout, max_files=20)
        require(status["system"] == module.SYSTEM_ID, "wrong system")
        require(status["boundary"] == module.BOUNDARY, "boundary mismatch")
        require(status["external_actions_enabled"] is False, "external actions must stay disabled")
        require(status["public_listener_enabled"] is False, "public listener must stay disabled")
        require(status["input_monitoring_enabled"] is False, "input monitoring must stay disabled")
        require(status["credential_capture_enabled"] is False, "credential capture must stay disabled")
        require((runtime / "room" / "index.html").exists(), "watch room HTML missing")
        require((runtime / "reports" / "status.json").exists(), "watch room status missing")
        require((runtime / "reports" / "knowledge_map.json").exists(), "knowledge map missing")
        require((runtime / "ledger" / "watch_room_chain.jsonl").exists(), "watch ledger missing")
        require((enterprise / "Proof" / "IRONLINK3" / "watch_room_status.json").exists(), "enterprise proof missing")
        require((enterprise / "Modules" / "IRONLINK3" / "WATCH_ROOM" / "status.json").exists(), "enterprise module missing")
        require(status["admission"]["required_passes"] == 3, "X3 admission missing")
        require(len(status["targets"]) >= 7, "expected watch targets missing")

        room_html = (runtime / "room" / "index.html").read_text(encoding="utf-8")
        require("IRONLINK3 Watch Room" in room_html, "room title missing")
        require("WATCHING" in status["state"], "watch state mismatch")

    print("IRONLINK3 Watch Room verification passed.")


if __name__ == "__main__":
    main()
