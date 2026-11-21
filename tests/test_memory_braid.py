import json,tempfile,unittest
from pathlib import Path
from bct_computer.memory_braid import GateRejected,MemoryBraid
class MemoryBraidTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(); self.store=MemoryBraid(Path(self.tmp.name)/"state",signing_key=b"k"*32,hot_max_bytes=256)
 def tearDown(self): self.tmp.cleanup()
 def test_three_gates_precede_hot(self):
  self.store.put_cold("fact",{"answer":42},provenance={"source":"operator"})
  self.assertEqual(self.store.status()["hot"]["items"],0); result=self.store.admit_hot("fact")
  self.assertEqual([g["gate"] for g in result["gates"]],["certify","verify","validate"])
  self.assertTrue(all(g["passed"] for g in result["gates"])); self.assertEqual(self.store.get("fact"),{"answer":42})
 def test_corruption_quarantines_and_blocks_hot(self):
  self.store.put_cold("fact",{"answer":43},provenance={"source":"operator"}); pid=self.store.stage("fact")
  (self.store.pockets/pid/"candidate.json").write_bytes(b'{"answer":999}')
  with self.assertRaises(GateRejected) as e: self.store.admit_hot("fact",pocket_id=pid)
  self.assertFalse(all(g["passed"] for g in e.exception.results)); self.assertEqual(self.store.status()["hot"]["items"],0)
  self.assertEqual(self.store.status()["quarantined_pockets"],1)
 def test_manifest_tamper_fails_certify(self):
  self.store.put_cold("fact",{"answer":44},provenance={"source":"operator"}); pid=self.store.stage("fact")
  p=self.store.pockets/pid/"manifest.json"; e=json.loads(p.read_text()); e["manifest"]["provenance"]["source"]="attacker"; p.write_text(json.dumps(e))
  with self.assertRaises(GateRejected) as caught: self.store.admit_hot("fact",pocket_id=pid)
  self.assertFalse(caught.exception.results[0]["passed"]); self.assertEqual(self.store.status()["hot"]["items"],0)
 def test_malformed_manifest_fails_closed(self):
  self.store.put_cold("bad-manifest",{"x":1},provenance={"source":"test"}); pid=self.store.stage("bad-manifest")
  (self.store.pockets/pid/"manifest.json").write_text("[]")
  with self.assertRaises(GateRejected): self.store.admit_hot("bad-manifest",pocket_id=pid)
  self.assertEqual(self.store.status()["hot"]["items"],0); self.assertEqual(self.store.status()["quarantined_pockets"],1)
 def test_missing_candidate_is_quarantined(self):
  self.store.put_cold("missing",{"x":2},provenance={"source":"test"}); pid=self.store.stage("missing")
  (self.store.pockets/pid/"candidate.json").unlink()
  with self.assertRaises(GateRejected): self.store.admit_hot("missing",pocket_id=pid)
  self.assertEqual(self.store.status()["hot"]["items"],0); self.assertEqual(self.store.status()["quarantined_pockets"],1)
 def test_hot_budget_denies_oversized_object(self):
  self.store.put_cold("large",{"payload":"x"*500},provenance={"source":"test"})
  with self.assertRaises(GateRejected): self.store.admit_hot("large")
  self.assertEqual(self.store.status()["hot"]["items"],0)
 def test_return_to_cold_retains_retrievable_copy(self):
  self.store.put_cold("fact",{"answer":45},provenance={"source":"test"}); self.store.admit_hot("fact")
  self.assertTrue(self.store.return_to_cold("fact")); self.assertEqual(self.store.get("fact"),{"answer":45})
if __name__=="__main__": unittest.main()
