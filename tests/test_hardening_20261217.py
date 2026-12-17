"""Regression + software-corruption tests from the 2026-12-17 hardening pass (software only)."""
import hashlib, json, random, shutil, tempfile, unittest
from pathlib import Path
from bct_computer.core import HashChainLedger, IntegrityStore


class ManifestBinding(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp()); self.root = self.d / "root"; self.root.mkdir()
        (self.root / "a.txt").write_text("good"); self.s = IntegrityStore(self.root, self.d / "state"); self.s.enroll()

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def test_clean_scan_ok(self):
        self.assertEqual([r["status"] for r in self.s.scan()], ["OK"])

    def test_tampered_file_detected(self):
        (self.root / "a.txt").write_text("EVIL")
        self.assertEqual([r["status"] for r in self.s.scan()], ["CHANGED"])

    def test_tampered_file_plus_rewritten_manifest_refused(self):
        (self.root / "a.txt").write_text("EVIL")
        m = json.loads(self.s.manifest_path.read_text()); m["files"]["a.txt"] = hashlib.sha256(b"EVIL").hexdigest()
        self.s.manifest_path.write_text(json.dumps(m, sort_keys=True, indent=2))
        with self.assertRaises(ValueError):
            self.s.scan()
        self.assertTrue(self.s.ledger.verify()["valid"])

    def test_re_enroll_rebinds_manifest(self):
        (self.root / "b.txt").write_text("new"); self.s.enroll()
        self.assertEqual(sorted(r["status"] for r in self.s.scan()), ["OK", "OK"])


class LedgerCorruption(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = Path(tempfile.mkdtemp()); p = cls.d / "good.jsonl"; L = HashChainLedger(p)
        for i in range(4):
            L.append("E", {"i": i, "note": "café"})
        cls.raw = p.read_bytes(); cls.lines = cls.raw.splitlines(True)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.d, ignore_errors=True)

    def _accepts(self, data):
        p = self.d / "c.jsonl"; p.write_bytes(data)
        try:
            return HashChainLedger(p).verify()["valid"]
        except Exception:
            return False

    def test_every_bit_flip_in_first_record_detected(self):
        for i in range(len(self.lines[0]) - 1):
            for bit in range(8):
                b = bytearray(self.raw); b[i] ^= 1 << bit
                if b[i] in (10, 13):
                    continue
                self.assertFalse(self._accepts(bytes(b)), (i, bit))

    def test_random_bytes_whitespace_and_mid_record_truncation_detected(self):
        rng = random.Random(20261217)
        for _ in range(300):
            b = bytearray(self.raw); i = rng.randrange(len(b)); v = rng.choice([9, 32, rng.randrange(256)])
            if b[i] == 10 or v in (10, 13) or v == b[i]:
                continue
            b[i] = v; self.assertFalse(self._accepts(bytes(b)), i)
        self.assertFalse(self._accepts(self.raw.replace(b'":', b'": ', 1)))  # parse-identical whitespace edit
        bounds = {i + 1 for i, c in enumerate(self.raw) if c == 10}
        for cut in range(1, len(self.raw)):
            if cut in bounds or cut + 1 in bounds:
                continue
            self.assertFalse(self._accepts(self.raw[:cut]), cut)

    def test_reordered_duplicate_missing_detected(self):
        L = self.lines
        for bad in (L[1] + L[0] + b"".join(L[2:]), b"".join(L[:2]) + L[1] + b"".join(L[2:]), L[0] + b"".join(L[2:]), b"".join(L[1:])):
            self.assertFalse(self._accepts(bad))

    def test_whole_record_tail_truncation_is_known_limitation(self):
        # records_at() documents anchor_status NOT_CONFIGURED; trailing removal is not detectable without one.
        self.assertTrue(self._accepts(b"".join(self.lines[:-1])))


if __name__ == "__main__":
    unittest.main()
