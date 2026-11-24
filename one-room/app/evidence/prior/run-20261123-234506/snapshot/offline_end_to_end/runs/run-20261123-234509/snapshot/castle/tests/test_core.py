import tempfile, unittest
from pathlib import Path
from ava_bct.core import BCTSystem

class CoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.s=BCTSystem(Path(self.tmp.name)/"home")
    def tearDown(self): self.tmp.cleanup()
    def test_cold_warm_hot_and_ledger(self):
        self.s.put_cold("demo","a.txt",b"hello")
        self.s.stage_warm("demo","a.txt")
        self.s.load_hot("demo","a.txt")
        self.assertTrue(self.s.ledger.verify()[0])
    def test_quarantine_blocks_write(self):
        self.s.quarantine("demo","test")
        with self.assertRaises(RuntimeError): self.s.put_cold("demo","a.txt",b"x")
    def test_quorum_requires_two(self):
        with self.assertRaises(PermissionError): self.s.sb712_authorize("demo",["castle_alpha"])
        self.assertTrue(self.s.sb712_authorize("demo",["castle_alpha","castle_beta"])["authorized"])
    def test_checkpoint_and_scan(self):
        self.s.put_cold("demo","a.txt",b"healthy")
        self.s.checkpoint("demo")
        self.assertTrue(self.s.scan_section("demo")["healthy"])
    def test_phoenix_restore_from_castle_payload(self):
        self.s.put_cold("demo","a.txt",b"healthy")
        self.s.checkpoint("demo")
        self.s.inject_corruption("demo","a.txt")
        self.s.quarantine("demo","test corruption")
        result=self.s.restore_section("demo")
        self.assertTrue(result["restored"])
        self.assertEqual((self.s.paths.cold/"demo"/"a.txt").read_bytes(),b"healthy")
        self.assertNotIn("demo",self.s.quarantined)

    def test_corruption_detected_and_quarantined(self):
        self.s.put_cold("demo","a.txt",b"healthy")
        self.s.checkpoint("demo")
        self.s.inject_corruption("demo","a.txt")
        result=self.s.scan_section("demo")
        self.assertFalse(result["healthy"])
        self.assertIn("demo",self.s.quarantined)

    def test_verify_fails_closed_on_malformed_json(self):
        import sqlite3
        self.s.put_cold("demo","a.txt",b"healthy")
        c = sqlite3.connect(self.s.paths.db)
        c.execute("UPDATE events SET payload_json=? WHERE event_type='COLD_WRITE'", ('{not valid json',))
        c.commit(); c.close()
        ok, reason = self.s.ledger.verify()
        self.assertFalse(ok)
        self.assertIn("corrupt", reason.lower())

    def test_verify_catches_valid_json_tamper(self):
        import sqlite3, json
        self.s.put_cold("demo","a.txt",b"healthy")
        bad = json.dumps({"name":"a.txt","sha256":"0"*64,"bytes":7}, sort_keys=True)
        c = sqlite3.connect(self.s.paths.db)
        c.execute("UPDATE events SET payload_json=? WHERE event_type='COLD_WRITE'", (bad,))
        c.commit(); c.close()
        ok, reason = self.s.ledger.verify()
        self.assertFalse(ok)
        self.assertIn("mismatch", reason.lower())

    def test_canonical_hash_matches_braid_form(self):
        import hashlib, json
        from ava_bct.core import canonical_hash
        v = {"b": "x", "a": 1}
        expected = hashlib.sha256(json.dumps(v, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()
        self.assertEqual(canonical_hash(v), expected)

    def test_to_braid_entry_verifies(self):
        import hashlib, json
        from ava_bct.core import to_braid_entry, verify_braid_entry, BRAID_GENESIS
        self.s.put_cold("demo","a.txt",b"healthy")
        event = self.s.ledger.recent(limit=1)[0]
        entry = to_braid_entry(event, BRAID_GENESIS)
        self.assertEqual(entry["evidence_hash"], event["event_hash"])
        self.assertEqual(entry["division"], "EVIDENCE")
        self.assertEqual(entry["role"], "system")
        ok, reason = verify_braid_entry(entry)
        self.assertTrue(ok, reason)
        pre = {"cycle_id": entry["cycle_id"], "division": entry["division"], "role": entry["role"],
               "text": entry["text"], "thread_id": entry["thread_id"], "timestamp": entry["timestamp"]}
        self.assertEqual(entry["entry_id"], hashlib.sha256(json.dumps(pre, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest())
        full = {"cycle_id": entry["cycle_id"], "division": entry["division"], "entry_id": entry["entry_id"],
                "evidence_hash": entry["evidence_hash"], "previous_hash": entry["previous_hash"],
                "role": entry["role"], "self_certified": False, "stage": "WARM", "text": entry["text"],
                "thread_id": entry["thread_id"], "timestamp": entry["timestamp"], "trust_state": "PROVISIONAL"}
        self.assertEqual(entry["entry_hash"], hashlib.sha256(json.dumps(full, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest())

    def test_verify_braid_entry_catches_tamper(self):
        from ava_bct.core import to_braid_entry, verify_braid_entry, BRAID_GENESIS
        self.s.put_cold("demo","a.txt",b"healthy")
        event = self.s.ledger.recent(limit=1)[0]
        entry = to_braid_entry(event, BRAID_GENESIS)
        tampered = dict(entry)
        tampered["text"] = entry["text"] + " "
        ok, _ = verify_braid_entry(tampered)
        self.assertFalse(ok)
        bad_hash = dict(entry)
        bad_hash["entry_hash"] = "0"*64
        ok2, _ = verify_braid_entry(bad_hash)
        self.assertFalse(ok2)
        ok3, _ = verify_braid_entry(None)
        self.assertFalse(ok3)
        ok4, _ = verify_braid_entry({"text": "x"})
        self.assertFalse(ok4)

    def test_checkpoint_manifest_is_complete_and_atomic(self):
        import json
        self.s.put_cold("demo","a.txt",b"healthy")
        result = self.s.checkpoint("demo")
        manifest_path = Path(result["manifest"])
        m = json.loads(manifest_path.read_text("utf-8"))
        self.assertTrue(m.get("complete"))
        self.assertIn("manifest_sha256", m)
        # A truncated manifest is rejected.
        bad = manifest_path.with_suffix(".bad")
        bad.write_text('{"checkpoint_id": "x", "files": [', "utf-8")
        with self.assertRaises(Exception):
            self.s._verify_manifest(bad)
        # A manifest with complete=False is rejected.
        tampered = dict(m)
        tampered["complete"] = False
        tampered["manifest_sha256"] = __import__("ava_bct.core", fromlist=["canonical_hash"]).canonical_hash({k: v for k, v in tampered.items() if k != "manifest_sha256"})
        bad2 = manifest_path.with_suffix(".bad2")
        bad2.write_text(json.dumps(tampered), "utf-8")
        with self.assertRaises(ValueError):
            self.s._verify_manifest(bad2)

    def test_manifest_signature_signed_and_verified(self):
        import json, os
        key = os.urandom(32).hex()
        old = os.environ.get("AVA_BCT_MANIFEST_KEY")
        os.environ["AVA_BCT_MANIFEST_KEY"] = key
        try:
            self.s.put_cold("demo","a.txt",b"healthy")
            result = self.s.checkpoint("demo")
            self.assertTrue(result["signed"])
            m, status = self.s._verify_manifest(Path(result["manifest"]))
            self.assertEqual(status, "signed")
            # Tamper with a file hash inside the manifest -> hash fails.
            tampered = json.loads(Path(result["manifest"]).read_text("utf-8"))
            tampered["files"][0]["sha256"] = "0"*64
            bad = Path(result["manifest"]).with_suffix(".bad")
            bad.write_text(json.dumps(tampered), "utf-8")
            with self.assertRaises(ValueError):
                self.s._verify_manifest(bad)
        finally:
            if old is None:
                os.environ.pop("AVA_BCT_MANIFEST_KEY", None)
            else:
                os.environ["AVA_BCT_MANIFEST_KEY"] = old

    def test_signed_manifest_refused_without_key(self):
        import json, os
        key = os.urandom(32).hex()
        old = os.environ.get("AVA_BCT_MANIFEST_KEY")
        os.environ["AVA_BCT_MANIFEST_KEY"] = key
        try:
            self.s.put_cold("demo","a.txt",b"healthy")
            result = self.s.checkpoint("demo")
            manifest_path = Path(result["manifest"])
        finally:
            if old is None:
                os.environ.pop("AVA_BCT_MANIFEST_KEY", None)
            else:
                os.environ["AVA_BCT_MANIFEST_KEY"] = old
        # No key now: a signed manifest cannot be verified -> refused.
        with self.assertRaises(ValueError):
            self.s._verify_manifest(manifest_path)

    def test_unsigned_manifest_when_no_key(self):
        import os
        old = os.environ.pop("AVA_BCT_MANIFEST_KEY", None)
        try:
            self.s.put_cold("demo","a.txt",b"healthy")
            result = self.s.checkpoint("demo")
            self.assertFalse(result["signed"])
            m, status = self.s._verify_manifest(Path(result["manifest"]))
            self.assertEqual(status, "unsigned")
        finally:
            if old is not None:
                os.environ["AVA_BCT_MANIFEST_KEY"] = old

    def test_ledger_concurrent_appends_do_not_fork(self):
        import threading
        from ava_bct.core import Ledger
        ledger = Ledger(self.s.paths.db)
        errors = []
        def worker(n):
            try:
                for i in range(10):
                    ledger.append("CONCURRENT_TEST", "demo", {"n": n, "i": i})
            except Exception as e:
                errors.append(e)
        threads = [threading.Thread(target=worker, args=(n,)) for n in range(4)]
        for t in threads: t.start()
        for t in threads: t.join()
        self.assertEqual(errors, [])
        ok, reason = ledger.verify()
        self.assertTrue(ok, reason)
        events = ledger.recent(limit=100)
        self.assertGreaterEqual(len(events), 40)

    def test_ledger_two_instances_concurrent_appends(self):
        import threading
        from ava_bct.core import Ledger
        a = Ledger(self.s.paths.db)
        b = Ledger(self.s.paths.db)
        errors = []
        def append_to(ledger, tag):
            try:
                for i in range(10):
                    ledger.append("CONCURRENT_TEST", "demo", {"tag": tag, "i": i})
            except Exception as e:
                errors.append(e)
        ta = threading.Thread(target=append_to, args=(a, "a"))
        tb = threading.Thread(target=append_to, args=(b, "b"))
        ta.start(); tb.start(); ta.join(); tb.join()
        self.assertEqual(errors, [])
        ok, reason = a.verify()
        self.assertTrue(ok, reason)

    def test_put_cold_refuses_symlinked_section(self):
        import os
        folder = self.s.paths.cold / "demo"
        folder.mkdir(parents=True, exist_ok=True)
        outside = Path(self.tmp.name) / "outside"
        outside.mkdir(exist_ok=True)
        # Replace the section dir with a symlink to outside.
        import shutil
        shutil.rmtree(folder)
        os.symlink(outside, folder)
        with self.assertRaises(ValueError):
            self.s.put_cold("demo", "a.txt", b"healthy")

    def test_checkpoint_refuses_symlinked_file(self):
        import os
        self.s.put_cold("demo","a.txt",b"healthy")
        target = self.s.paths.cold / "demo" / "a.txt"
        outside = Path(self.tmp.name) / "outside.txt"
        outside.write_bytes(b"outside")
        target.unlink()
        os.symlink(outside, target)
        with self.assertRaises(ValueError):
            self.s.checkpoint("demo")

    def test_scan_flags_symlinked_file(self):
        import os
        self.s.put_cold("demo","a.txt",b"healthy")
        self.s.checkpoint("demo")
        target = self.s.paths.cold / "demo" / "a.txt"
        outside = Path(self.tmp.name) / "outside.txt"
        outside.write_bytes(b"outside")
        target.unlink()
        os.symlink(outside, target)
        result = self.s.scan_section("demo")
        self.assertFalse(result["healthy"])
        self.assertIn("demo", self.s.quarantined)

    def test_recover_section_full_state_machine(self):
        self.s.put_cold("demo","a.txt",b"healthy")
        self.s.checkpoint("demo")
        self.s.inject_corruption("demo","a.txt")
        result = self.s.recover_section("demo", ["castle_alpha", "castle_beta"])
        self.assertTrue(result["recovered"])
        self.assertEqual([s["step"] for s in result["steps"]],
                         ["detect", "verify_evidence", "contain", "authorize", "restore", "validate"])
        self.assertEqual((self.s.paths.cold / "demo" / "a.txt").read_bytes(), b"healthy")
        self.assertNotIn("demo", self.s.quarantined)
        self.assertTrue(self.s.scan_section("demo")["healthy"])

    def test_recover_section_healthy_is_noop(self):
        self.s.put_cold("demo","a.txt",b"healthy")
        self.s.checkpoint("demo")
        result = self.s.recover_section("demo", ["castle_alpha", "castle_beta"])
        self.assertFalse(result["recovered"])
        self.assertEqual(result["action"], "none")

    def test_recover_section_requires_quorum(self):
        self.s.put_cold("demo","a.txt",b"healthy")
        self.s.checkpoint("demo")
        self.s.inject_corruption("demo","a.txt")
        with self.assertRaises(PermissionError):
            self.s.recover_section("demo", ["castle_alpha"])

    def test_checkpoint_history_preserved_after_restore(self):
        import json
        self.s.put_cold("demo","a.txt",b"v1")
        first = self.s.checkpoint("demo", label="v1")
        self.s.put_cold("demo","a.txt",b"v2")
        second = self.s.checkpoint("demo", label="v2")
        first_path = Path(first["manifest"])
        second_path = Path(second["manifest"])
        self.assertTrue(first_path.exists())
        self.assertTrue(second_path.exists())
        self.s.restore_section("demo")
        # Neither manifest is deleted by a restore.
        self.assertTrue(first_path.exists())
        self.assertTrue(second_path.exists())
        self.assertEqual((self.s.paths.cold / "demo" / "a.txt").read_bytes(), b"v2")

if __name__=="__main__": unittest.main()
