import hashlib,hmac,json,tempfile,unittest
from pathlib import Path
from bct_computer.memory_braid import GateRejected,MemoryBraid,canonical_json_bytes,prepare_manifest

KEY=b"k"*32
def persist(store,key,value,provenance,signing_key=KEY):
    manifest=prepare_manifest(key,value,provenance)
    certificate=hmac.new(signing_key,canonical_json_bytes(manifest),hashlib.sha256).hexdigest()
    return store.put_cold(key,value,provenance=provenance,manifest=manifest,certificate=certificate)

class MemoryBraidTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(); self.store=MemoryBraid(Path(self.tmp.name)/"state",verification_key=KEY,hot_max_bytes=256)
 def tearDown(self): self.tmp.cleanup()
 def test_three_gates_precede_hot(self):
  persist(self.store,"fact",{"answer":42},{"source":"operator"})
  self.assertEqual(self.store.status()["hot"]["items"],0); result=self.store.admit_hot("fact")
  self.assertEqual([g["gate"] for g in result["gates"]],["certify","verify","validate"])
  self.assertTrue(all(g["passed"] for g in result["gates"])); self.assertEqual(self.store.get("fact"),{"answer":42})
 def test_corruption_quarantines_and_blocks_hot(self):
  persist(self.store,"fact",{"answer":43},{"source":"operator"}); pid=self.store.stage("fact")
  (self.store.pockets/pid/"candidate.json").write_bytes(b'{"answer":999}')
  with self.assertRaises(GateRejected) as e: self.store.admit_hot("fact",pocket_id=pid)
  self.assertFalse(all(g["passed"] for g in e.exception.results)); self.assertEqual(self.store.status()["hot"]["items"],0)
  self.assertEqual(self.store.status()["quarantined_pockets"],1)
 def test_manifest_tamper_fails_certify(self):
  persist(self.store,"fact",{"answer":44},{"source":"operator"}); pid=self.store.stage("fact")
  p=self.store.pockets/pid/"manifest.json"; e=json.loads(p.read_text()); e["manifest"]["provenance"]["source"]="attacker"; p.write_text(json.dumps(e))
  with self.assertRaises(GateRejected) as caught: self.store.admit_hot("fact",pocket_id=pid)
  self.assertFalse(caught.exception.results[0]["passed"]); self.assertEqual(self.store.status()["hot"]["items"],0)
 def test_malformed_manifest_fails_closed(self):
  persist(self.store,"bad-manifest",{"x":1},{"source":"test"}); pid=self.store.stage("bad-manifest")
  (self.store.pockets/pid/"manifest.json").write_text("[]")
  with self.assertRaises(GateRejected): self.store.admit_hot("bad-manifest",pocket_id=pid)
  self.assertEqual(self.store.status()["hot"]["items"],0); self.assertEqual(self.store.status()["quarantined_pockets"],1)
 def test_missing_candidate_is_quarantined(self):
  persist(self.store,"missing",{"x":2},{"source":"test"}); pid=self.store.stage("missing")
  (self.store.pockets/pid/"candidate.json").unlink()
  with self.assertRaises(GateRejected): self.store.admit_hot("missing",pocket_id=pid)
  self.assertEqual(self.store.status()["hot"]["items"],0); self.assertEqual(self.store.status()["quarantined_pockets"],1)
 def test_hot_budget_denies_oversized_object(self):
  persist(self.store,"large",{"payload":"x"*500},{"source":"test"})
  with self.assertRaises(GateRejected): self.store.admit_hot("large")
  self.assertEqual(self.store.status()["hot"]["items"],0)
 def test_return_to_cold_retains_retrievable_copy(self):
  persist(self.store,"fact",{"answer":45},{"source":"test"}); self.store.admit_hot("fact")
  self.assertTrue(self.store.return_to_cold("fact")); self.assertEqual(self.store.get("fact"),{"answer":45})
 def test_invalid_external_certificate_is_rejected_before_cold_write(self):
  manifest=prepare_manifest("reject",{"x":1},{"source":"test"})
  with self.assertRaises(ValueError):
   self.store.put_cold("reject",{"x":1},provenance={"source":"test"},manifest=manifest,certificate="not-a-certificate")
  self.assertEqual(self.store.status()["cold"]["objects"],0)

if __name__=="__main__": unittest.main()
