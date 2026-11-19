import gc, json, tempfile, unittest, warnings
from pathlib import Path
from bct_computer.core import HashChainLedger, IntegrityStore

class CoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); base=Path(self.tmp.name); self.root=base/"managed"; self.state=base/"state"; self.root.mkdir(); (self.root/"a.txt").write_text("original", encoding="utf-8"); self.store=IntegrityStore(self.root,self.state)
    def tearDown(self): self.tmp.cleanup()
    def test_enroll_and_scan(self):
        self.store.enroll(); self.assertEqual(self.store.scan()[0]["status"],"OK")
    def test_scan_detects_change_without_repair(self):
        self.store.enroll(); f=self.root/"a.txt"; f.write_text("changed",encoding="utf-8"); self.assertEqual(self.store.scan()[0]["status"],"CHANGED"); self.assertEqual(f.read_text(encoding="utf-8"),"changed")
    def test_quarantine_copies_not_deletes(self):
        self.store.enroll(); f=self.root/"a.txt"; f.write_text("bad",encoding="utf-8"); q=self.store.quarantine_copy("a.txt"); self.assertEqual(q.read_text(encoding="utf-8"),"bad"); self.assertTrue(f.exists())
    def test_restore_requires_approval_and_verifies(self):
        snap=self.store.snapshot(); (self.root/"a.txt").write_text("bad",encoding="utf-8")
        with self.assertRaises(PermissionError): self.store.restore_file(snap,"a.txt")
        self.store.restore_file(snap,"a.txt",approved=True); self.assertEqual((self.root/"a.txt").read_text(encoding="utf-8"),"original")
    def test_ledger_tampering_detected(self):
        l=HashChainLedger(self.state/"ledger.jsonl"); l.append("A",{"x":1}); self.assertTrue(l.verify()["valid"])
        lines=(self.state/"ledger.jsonl").read_text(encoding="utf-8").splitlines(); item=json.loads(lines[0]); item["event"]="changed"; lines[0]=json.dumps(item); l.path.write_text("\n".join(lines)+"\n",encoding="utf-8")
        with self.assertRaises(ValueError): l.verify()
    def test_verify_closes_ledger_file(self):
        ledger = HashChainLedger(self.state / "close-check.jsonl")
        ledger.append("CHECK")
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always", ResourceWarning)
            ledger.verify()
            gc.collect()
        self.assertFalse(any(issubclass(item.category, ResourceWarning) for item in caught))

    def test_nested_state_rejected(self):
        with self.assertRaises(ValueError): IntegrityStore(self.root,self.root/".state")

if __name__ == "__main__": unittest.main()
