import json
from pathlib import Path
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor

from bct_computer.qsm_spine import LedgerIntegrityError, MobiusGate, QuantumSilenceMeshSpine


class MobiusGateTests(unittest.TestCase):
    def test_accepts_valid_payload_and_provenance(self):
        ok, status, _ = MobiusGate().evaluate(
            b"mission data",
            {"source": "approved-doc", "created_at": 1, "approval": "operator-ticket-7"},
        )
        self.assertTrue(ok)
        self.assertEqual(status, "ADMITTED")

    def test_rejects_non_bytes(self):
        ok, status, _ = MobiusGate().evaluate(
            "not bytes", {"source": "x", "created_at": 1, "approval": "y"}
        )
        self.assertFalse(ok)
        self.assertEqual(status, "VERIFY_FAILED")

    def test_rejects_oversized_payload(self):
        ok, status, _ = MobiusGate(max_bytes=2).evaluate(
            b"abc", {"source": "x", "created_at": 1, "approval": "y"}
        )
        self.assertFalse(ok)
        self.assertEqual(status, "VERIFY_FAILED")

    def test_requires_source(self):
        ok, status, _ = MobiusGate().evaluate(b"x", {"created_at": 1, "approval": "y"})
        self.assertFalse(ok)
        self.assertEqual(status, "VALIDATE_FAILED")

    def test_requires_timestamp(self):
        ok, status, _ = MobiusGate().evaluate(
            b"x", {"source": "x", "created_at": True, "approval": "y"}
        )
        self.assertFalse(ok)
        self.assertEqual(status, "VALIDATE_FAILED")

    def test_rejects_non_finite_timestamp(self):
        ok, status, _ = MobiusGate().evaluate(
            b"x", {"source": "x", "created_at": float("nan"), "approval": "y"}
        )
        self.assertFalse(ok)
        self.assertEqual(status, "VALIDATE_FAILED")

    def test_requires_explicit_approval(self):
        ok, status, _ = MobiusGate().evaluate(b"x", {"source": "x", "created_at": 1})
        self.assertFalse(ok)
        self.assertEqual(status, "CERTIFY_FAILED")

    def test_rejects_invalid_max_bytes(self):
        with self.assertRaises(ValueError):
            MobiusGate(max_bytes=0)


class SpineTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.ledger = root / "ledger.jsonl"
        self.quarantine = root / "quarantine"
        self.spine = QuantumSilenceMeshSpine(self.ledger, self.quarantine)

    def tearDown(self):
        self.tmp.cleanup()

    def meta(self):
        return {"source": "approved-doc", "created_at": 1, "approval": "operator-ticket-7"}

    def test_admits_valid_payload_and_verifies_chain(self):
        result = self.spine.admit(b"good", self.meta())
        self.assertTrue(result.admitted)
        self.assertEqual(result.ledger_sequence, 1)
        self.assertTrue(self.spine.verify_ledger()[0])

    def test_quarantines_missing_approval(self):
        result = self.spine.admit(b"bad", {"source": "approved-doc", "created_at": 1})
        self.assertFalse(result.admitted)
        self.assertEqual(result.status, "CERTIFY_FAILED")
        self.assertTrue(Path(result.quarantine_path).exists())
        self.assertEqual(Path(result.quarantine_path).read_bytes(), b"bad")

    def test_quarantine_is_append_only_and_distinct(self):
        first = self.spine.admit(b"same", {})
        second = self.spine.admit(b"same", {})
        self.assertNotEqual(first.quarantine_path, second.quarantine_path)
        self.assertEqual(len(list(self.quarantine.iterdir())), 2)

    def test_detects_ledger_tampering(self):
        self.spine.admit(b"good", self.meta())
        records = self.ledger.read_text().splitlines()
        record = json.loads(records[0])
        record["source"] = "rewritten"
        records[0] = json.dumps(record)
        self.ledger.write_text("\n".join(records) + "\n")
        ok, count, reason = self.spine.verify_ledger()
        self.assertFalse(ok)
        self.assertEqual(count, 0)
        self.assertIn("hash mismatch", reason)

    def test_refuses_admission_after_ledger_tampering(self):
        self.spine.admit(b"good", self.meta())
        self.ledger.write_text("{}\n")
        with self.assertRaises(LedgerIntegrityError):
            self.spine.admit(b"next", self.meta())

    def test_detects_predecessor_reordering(self):
        self.spine.admit(b"one", self.meta())
        self.spine.admit(b"two", self.meta())
        lines = self.ledger.read_text().splitlines()
        self.ledger.write_text(lines[1] + "\n" + lines[0] + "\n")
        ok, _, reason = self.spine.verify_ledger()
        self.assertFalse(ok)
        self.assertIn("sequence or predecessor", reason)

    def test_ledger_file_is_private_on_posix(self):
        import os
        import stat
        if os.name == "posix":
            self.assertEqual(stat.S_IMODE(self.ledger.stat().st_mode), 0o600)

    def test_threaded_admissions_keep_a_contiguous_ledger(self):
        def submit(i):
            return self.spine.admit(f"payload-{i}".encode(), self.meta()).admitted
        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(submit, range(24)))
        self.assertTrue(all(results))
        ok, count, _ = self.spine.verify_ledger()
        self.assertTrue(ok)
        self.assertEqual(count, 24)

    def test_empty_ledger_has_genesis_head(self):
        ok, count, head = self.spine.verify_ledger()
        self.assertTrue(ok)
        self.assertEqual(count, 0)
        self.assertEqual(head, self.spine.GENESIS)


if __name__ == "__main__":
    unittest.main()
