import json
import os
from unittest.mock import patch
import tempfile
import unittest
from pathlib import Path

from bct_computer.core import HashChainLedger, IntegrityStore


class IntegrityRegressionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.root = base / "managed"
        self.state = base / "state"
        self.root.mkdir()
        (self.root / "a.txt").write_text("original", encoding="utf-8")
        self.store = IntegrityStore(self.root, self.state)

    def tearDown(self):
        self.tmp.cleanup()

    def test_missing_file_is_reported(self):
        self.store.enroll()
        (self.root / "a.txt").unlink()
        findings = self.store.scan()
        self.assertEqual([(x["path"], x["status"]) for x in findings],
                         [("a.txt", "MISSING")])

    @unittest.skipUnless(os.name == "posix", "symlink behavior is platform-specific")
    def test_scan_reports_symlinks_instead_of_ignoring_them(self):
        self.store.enroll()
        outside = self.root.parent / "outside.txt"
        outside.write_text("outside", encoding="utf-8")
        (self.root / "linked.txt").symlink_to(outside)
        findings = {item["path"]: item["status"] for item in self.store.scan()}
        self.assertEqual(findings["linked.txt"], "SYMLINK")

    @unittest.skipUnless(os.name == "posix", "symlink behavior is platform-specific")
    def test_enrollment_refuses_existing_symlinks(self):
        outside = self.root.parent / "outside.txt"
        outside.write_text("outside", encoding="utf-8")
        (self.root / "linked.txt").symlink_to(outside)
        with self.assertRaises(ValueError):
            self.store.enroll()

    @unittest.skipUnless(os.name == "posix", "symlink behavior is platform-specific")
    def test_restore_rejects_symlinked_snapshot_generation(self):
        snapshot = self.store.snapshot()
        alias = self.store.snapshots / "alias"
        alias.symlink_to(snapshot, target_is_directory=True)
        with self.assertRaises(ValueError):
            self.store.restore_file(alias, "a.txt", approved=True)

    def test_baseline_replacement_requires_approval_and_preserves_history(self):
        original = self.store.enroll()
        original_bytes = (self.state / "manifest.json").read_bytes()
        (self.root / "a.txt").write_text("approved-new-version", encoding="utf-8")
        with self.assertRaises(PermissionError):
            self.store.enroll()
        with self.assertRaises(PermissionError):
            self.store.enroll(approved=True)
        replacement = self.store.enroll(approved=True, reason="approved maintenance baseline")
        self.assertNotEqual(original["files"]["a.txt"], replacement["files"]["a.txt"])
        history = list((self.state / "baseline-history").glob("*.json"))
        self.assertEqual(len(history), 1)
        self.assertEqual(history[0].read_bytes(), original_bytes)
        self.assertEqual(self.store.scan()[0]["status"], "OK")

    def test_failed_baseline_replacement_restores_previous_manifest(self):
        self.store.enroll()
        original_bytes = (self.state / "manifest.json").read_bytes()
        (self.root / "a.txt").write_text("unapproved-change", encoding="utf-8")
        append = self.store.ledger.append

        def fail_replacement_commit(event, details=None):
            if event == "BASELINE_ENROLLED" and details and details.get("replacement"):
                raise OSError("simulated baseline commit failure")
            return append(event, details)

        with patch.object(self.store.ledger, "append", side_effect=fail_replacement_commit):
            with self.assertRaises(OSError):
                self.store.enroll(approved=True, reason="test rollback")
        self.assertEqual((self.state / "manifest.json").read_bytes(), original_bytes)
        self.assertEqual(self.store.scan()[0]["status"], "CHANGED")
        events = [row["event"] for row in self.store.ledger.read_all_records()]
        self.assertIn("BASELINE_REPLACEMENT_PREPARED", events)
        self.assertIn("BASELINE_REPLACEMENT_ROLLED_BACK", events)

    def test_tampered_enrollment_manifest_is_rejected(self):
        self.store.enroll()
        manifest_path = self.state / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["files"]["a.txt"] = "0" * 64
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
        with self.assertRaises(ValueError):
            self.store.scan()

    def test_symlinked_ledger_path_is_rejected_after_initialization(self):
        if os.name != "posix":
            self.skipTest("symlink behavior is platform-specific")
        self.store.ledger.path.unlink(missing_ok=True)
        outside = self.root.parent / "outside-ledger.jsonl"
        outside.write_text("", encoding="utf-8")
        self.store.ledger.path.symlink_to(outside)
        with self.assertRaises(ValueError):
            self.store.ledger.append("SHOULD_NOT_WRITE")
        self.assertEqual(outside.read_text(encoding="utf-8"), "")

    def test_unexpected_file_is_reported(self):
        self.store.enroll()
        (self.root / "new.txt").write_text("new", encoding="utf-8")
        findings = {x["path"]: x["status"] for x in self.store.scan()}
        self.assertEqual(findings["new.txt"], "UNEXPECTED")

    def test_scan_does_not_modify_changed_source(self):
        self.store.enroll()
        source = self.root / "a.txt"
        source.write_text("changed", encoding="utf-8")
        self.assertEqual(self.store.scan()[0]["status"], "CHANGED")
        self.assertEqual(source.read_text(encoding="utf-8"), "changed")

    def test_snapshot_round_trip_contains_expected_bytes(self):
        snapshot = self.store.snapshot()
        self.assertEqual((snapshot / "a.txt").read_bytes(), b"original")
        manifest = json.loads((snapshot / "manifest.json").read_text(encoding="utf-8"))
        self.assertIn("a.txt", manifest["files"])

    def test_tampered_snapshot_is_rejected(self):
        snapshot = self.store.snapshot()
        (snapshot / "a.txt").write_text("tampered", encoding="utf-8")
        with self.assertRaises(ValueError):
            self.store.restore_file(snapshot, "a.txt", approved=True)


    def test_tampered_snapshot_manifest_is_rejected_before_target_write(self):
        snapshot = self.store.snapshot()
        (self.root / "a.txt").write_text("keep-this-target", encoding="utf-8")
        manifest_path = snapshot / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["files"]["a.txt"] = __import__("hashlib").sha256(b"attacker-content").hexdigest()
        manifest_path.write_text(json.dumps(manifest, sort_keys=True, indent=2), encoding="utf-8")
        (snapshot / "a.txt").write_text("attacker-content", encoding="utf-8")
        with self.assertRaises(ValueError):
            self.store.restore_file(snapshot, "a.txt", approved=True)
        self.assertEqual((self.root / "a.txt").read_text(encoding="utf-8"), "keep-this-target")

    def test_snapshot_from_another_store_is_rejected(self):
        snapshot = self.store.snapshot()
        other_root = self.root.parent / "other-managed"
        other_state = self.root.parent / "other-state"
        other_root.mkdir()
        other = IntegrityStore(other_root, other_state)
        with self.assertRaises(ValueError):
            other.restore_file(snapshot, "a.txt", approved=True)

    def test_restore_rolls_back_when_final_evidence_commit_fails(self):
        snapshot = self.store.snapshot()
        target = self.root / "a.txt"
        target.write_text("preserve-current", encoding="utf-8")
        append = self.store.ledger.append

        def fail_verified(event, details=None):
            if event == "RESTORE_VERIFIED":
                raise OSError("simulated evidence commit failure")
            return append(event, details)

        with patch.object(self.store.ledger, "append", side_effect=fail_verified):
            with self.assertRaises(OSError):
                self.store.restore_file(snapshot, "a.txt", approved=True)
        self.assertEqual(target.read_text(encoding="utf-8"), "preserve-current")
        events = [row["event"] for row in self.store.ledger.read_all_records()]
        self.assertIn("RESTORE_PREPARED", events)
        self.assertIn("RESTORE_ROLLED_BACK", events)

    def test_restore_path_traversal_is_rejected(self):
        snapshot = self.store.snapshot()
        with self.assertRaises(ValueError):
            self.store.restore_file(snapshot, "../outside.txt", approved=True)

    def test_quarantine_path_traversal_is_rejected(self):
        with self.assertRaises(ValueError):
            self.store.quarantine_copy("../outside.txt")

    def test_ledger_truncation_breaks_chain(self):
        ledger = HashChainLedger(self.state / "evidence.jsonl")
        ledger.append("FIRST")
        ledger.append("SECOND")
        lines = ledger.path.read_text(encoding="utf-8").splitlines()
        ledger.path.write_text(lines[1] + "\n", encoding="utf-8")
        with self.assertRaises(ValueError):
            ledger.verify()

    def test_malformed_ledger_is_rejected(self):
        ledger = HashChainLedger(self.state / "evidence.jsonl")
        ledger.path.write_text("{not-json}\n", encoding="utf-8")
        if os.name == "posix":
            ledger.path.chmod(0o600)
        with self.assertRaises((ValueError, json.JSONDecodeError)):
            ledger.verify()

    def test_ledger_detects_record_edit(self):
        ledger = HashChainLedger(self.state / "evidence.jsonl")
        ledger.append("ORIGINAL", {"n": 1})
        row = json.loads(ledger.path.read_text(encoding="utf-8"))
        row["event"] = "ALTERED"
        ledger.path.write_text(json.dumps(row) + "\n", encoding="utf-8")
        with self.assertRaises(ValueError):
            ledger.verify()


if __name__ == "__main__":
    unittest.main()
