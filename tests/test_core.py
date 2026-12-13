import json, tempfile, unittest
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
    def test_nested_state_rejected(self):
        with self.assertRaises(ValueError): IntegrityStore(self.root,self.root/".state")


    def test_ledger_records_at_returns_verified_prefix(self):
        ledger=HashChainLedger(self.state/"time.jsonl")
        ledger.append("ADD",{"value":2}); ledger.append("ADD",{"value":3}); ledger.append("ADD",{"value":5})
        before=ledger.path.read_bytes(); current=ledger.verify()
        view=ledger.records_at(2)
        self.assertEqual(view["height"],2)
        self.assertEqual([r["details"]["value"] for r in view["records"]],[2,3])
        self.assertEqual(view["head"],view["records"][-1]["record_hash"])
        self.assertEqual(view["current_head"],current["head"])
        self.assertEqual(view["replay_origin"],"genesis")
        self.assertEqual(view["anchor_status"],"NOT_CONFIGURED")
        self.assertEqual(ledger.path.read_bytes(),before)
        self.assertEqual(ledger.verify(),current)

    def test_ledger_state_at_replays_with_explicit_reducer(self):
        ledger=HashChainLedger(self.state/"state-time.jsonl")
        ledger.append("ADD",{"value":4}); ledger.append("ADD",{"value":6}); ledger.append("SUBTRACT",{"value":3})
        def reducer(state, record):
            amount=record["details"]["value"]
            return state + amount if record["event"]=="ADD" else state - amount
        view=ledger.state_at(2,reducer,0)
        self.assertEqual(view["state"],10)
        self.assertEqual(view["height"],2)
        self.assertEqual(view["state_reconstruction"],"CALLER_REDUCER")
        self.assertNotIn("records",view)

    def test_ledger_historical_view_rejects_invalid_height(self):
        ledger=HashChainLedger(self.state/"height.jsonl")
        ledger.append("A",{})
        for height in (-1,1.5,True,2):
            with self.subTest(height=height), self.assertRaises(ValueError):
                ledger.records_at(height)

    def test_ledger_historical_view_detects_tampered_future_suffix(self):
        ledger=HashChainLedger(self.state/"suffix.jsonl")
        ledger.append("A",{}); ledger.append("B",{})
        lines=ledger.path.read_text(encoding="utf-8").splitlines()
        item=json.loads(lines[1]); item["event"]="tampered"; lines[1]=json.dumps(item)
        ledger.path.write_text("\\n".join(lines)+"\\n",encoding="utf-8")
        with self.assertRaises(ValueError):
            ledger.records_at(1)

if __name__ == "__main__": unittest.main()
