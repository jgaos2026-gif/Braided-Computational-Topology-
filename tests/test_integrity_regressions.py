import json
import tempfile
import unittest
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path

from bct_computer.core import HashChainLedger, IntegrityStore

def _append_ledger_batch(args):
    path, worker = args
    ledger = HashChainLedger(Path(path))
    for index in range(8):
        ledger.append("PROCESS_CONCURRENT", {"worker": worker, "index": index})
    return 8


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


    def test_rebaseline_requires_approval_and_reason(self):
        self.store.enroll()
        (self.root / "a.txt").write_text("changed", encoding="utf-8")
        with self.assertRaises(PermissionError):
            self.store.enroll()
        with self.assertRaises(PermissionError):
            self.store.enroll(approved=True, reason="   ")
        self.assertEqual(json.loads(self.store.manifest_path.read_text(encoding="utf-8"))["files"]["a.txt"],
                         __import__("hashlib").sha256(b"original").hexdigest())

    def test_approved_rebaseline_preserves_history_and_reason(self):
        self.store.enroll()
        old_bytes = self.store.manifest_path.read_bytes()
        (self.root / "a.txt").write_text("changed", encoding="utf-8")
        self.store.enroll(approved=True, reason="Owner-approved software update")
        history = list((self.state / "baseline-history").glob("*.json"))
        self.assertEqual(len(history), 1)
        self.assertEqual(history[0].read_bytes(), old_bytes)
        records = [json.loads(line) for line in (self.state / "evidence.jsonl").read_text(encoding="utf-8").splitlines()]
        self.assertEqual(records[-1]["event"], "BASELINE_REPLACED")
        self.assertEqual(records[-1]["details"]["reason"], "Owner-approved software update")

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

    def test_snapshot_manifest_tampering_is_rejected(self):
        snapshot = self.store.snapshot()
        manifest_path = snapshot / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["files"]["a.txt"] = "0" * 64
        manifest_path.write_text(json.dumps(manifest, sort_keys=True, indent=2), encoding="utf-8")
        (snapshot / "a.txt").write_text("attacker-controlled", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "completion marker|attestation|authentication"):
            self.store.restore_file(snapshot, "a.txt", approved=True)

    def test_snapshot_attestation_is_required(self):
        snapshot = self.store.snapshot()
        (self.store.trust / (snapshot.name + ".attestation.json")).unlink()
        with self.assertRaisesRegex(ValueError, "attestation"):
            self.store.restore_file(snapshot, "a.txt", approved=True)

    def test_snapshot_trust_key_loss_fails_closed(self):
        snapshot = self.store.snapshot()
        self.store.key_path.unlink()
        with self.assertRaisesRegex(ValueError, "trust key"):
            self.store.restore_file(snapshot, "a.txt", approved=True)

    def test_incomplete_snapshot_is_rejected(self):
        snapshot = self.store.snapshot()
        (snapshot / "COMPLETE").write_text("bad", encoding="ascii")
        with self.assertRaisesRegex(ValueError, "completion marker"):
            self.store.restore_file(snapshot, "a.txt", approved=True)

    def test_restore_path_traversal_is_rejected(self):
        snapshot = self.store.snapshot()
        with self.assertRaises(ValueError):
            self.store.restore_file(snapshot, "../outside.txt", approved=True)

    def test_quarantine_path_traversal_is_rejected(self):
        with self.assertRaises(ValueError):
            self.store.quarantine_copy("../outside.txt")

    def test_concurrent_ledger_appends_preserve_chain(self):
        ledger_path = self.state / "concurrent.jsonl"
        def write_batch(worker):
            local = HashChainLedger(ledger_path)
            for index in range(10):
                local.append("CONCURRENT", {"worker": worker, "index": index})
        with ThreadPoolExecutor(max_workers=6) as pool:
            list(pool.map(write_batch, range(6)))
        result = HashChainLedger(ledger_path).verify()
        self.assertTrue(result["valid"])
        self.assertEqual(result["records"], 60)

    def test_multiprocess_ledger_appends_preserve_chain(self):
        ledger_path = self.state / "multiprocess.jsonl"
        with ProcessPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(_append_ledger_batch, [(str(ledger_path), worker) for worker in range(4)]))
        self.assertEqual(sum(results), 32)
        result = HashChainLedger(ledger_path).verify()
        self.assertTrue(result["valid"])
        self.assertEqual(result["records"], 32)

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
