import os, tempfile, unittest
from datetime import datetime, timezone
from pathlib import Path
from bct_computer.memory_pipeline import AdmissionRejected, MemoryBraidPipeline

def prov():
    return {"source_id":"source","source_type":"record","captured_at":datetime.now(timezone.utc).isoformat(),
            "authority_id":"operator","policy_id":"memory-v1"}

class TestMemoryPipeline(unittest.TestCase):
    def test_three_gates_required_before_hot(self):
        with tempfile.TemporaryDirectory() as d:
            p=MemoryBraidPipeline(Path(d)); r=p.admit(memory_id="m",payload={"fact":"x"},provenance=prov())
            self.assertTrue(r["admitted"]); self.assertEqual([g["gate"] for g in r["gates"]],["certify","verify","validate"])
            self.assertTrue(all(g["passed"] for g in r["gates"])); self.assertIn("m",p.hot)
            self.assertTrue(p.ledger.verify()["valid"]); self.assertEqual(p.ledger.verify()["records"],3)
    def test_hot_memory_is_detached_from_caller_objects(self):
        with tempfile.TemporaryDirectory() as d:
            p=MemoryBraidPipeline(Path(d))
            payload={"fact":{"value":"original"}}
            provenance=prov()
            p.admit(memory_id="m",payload=payload,provenance=provenance)
            payload["fact"]["value"]="caller-mutated"
            provenance["authority_id"]="caller-mutated"
            self.assertEqual(p.hot["m"]["payload"]["fact"]["value"],"original")
            self.assertEqual(p.hot["m"]["provenance"]["authority_id"],"operator")

    def test_memory_id_cannot_be_rebound_to_different_content(self):
        with tempfile.TemporaryDirectory() as d:
            p=MemoryBraidPipeline(Path(d))
            p.admit(memory_id="stable-id",payload={"version":1},provenance=prov())
            with self.assertRaises(AdmissionRejected):
                p.admit(memory_id="stable-id",payload={"version":2},provenance=prov())

    def test_cold_retrieval_rejects_path_traversal_digest(self):
        with tempfile.TemporaryDirectory() as d:
            p=MemoryBraidPipeline(Path(d))
            with self.assertRaises(AdmissionRejected):
                p.retrieve_cold("m","../outside",provenance=prov())

    def test_missing_provenance_quarantines(self):
        with tempfile.TemporaryDirectory() as d:
            p=MemoryBraidPipeline(Path(d)); r=p.admit(memory_id="m",payload={"x":1},provenance={"source_id":"x"})
            self.assertFalse(r["admitted"]); self.assertEqual(r["failed_gate"],"certify"); self.assertNotIn("m",p.hot)
    def test_bad_digest_never_reaches_hot(self):
        with tempfile.TemporaryDirectory() as d:
            p=MemoryBraidPipeline(Path(d)); r=p.admit(memory_id="m",payload={"x":1},provenance=prov(),expected_sha256="0"*64)
            self.assertEqual(r["failed_gate"],"verify"); self.assertNotIn("m",p.hot)
    def test_stale_memory_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            p=MemoryBraidPipeline(Path(d),max_age_seconds=10)
            old={"source_id":"s","source_type":"record","captured_at":"2000-01-01T00:00:00+00:00","authority_id":"a","policy_id":"p"}
            r=p.admit(memory_id="m",payload={"x":1},provenance=old); self.assertEqual(r["failed_gate"],"validate")
    def test_corrupt_gate_ledger_blocks_later_hot_admission(self):
        with tempfile.TemporaryDirectory() as d:
            p=MemoryBraidPipeline(Path(d))
            p.admit(memory_id="first",payload={"x":1},provenance=prov())
            ledger=p.root/"gate-evidence.jsonl"
            ledger.write_text(ledger.read_text().replace("MEMORY_GATE","ALTERED",1))
            with self.assertRaises(ValueError):
                p.admit(memory_id="second",payload={"x":2},provenance=prov())
            self.assertNotIn("second",p.hot)
            self.assertEqual(len(list(p.quarantine.glob("*.json"))),1)

    @unittest.skipUnless(os.name == "posix", "symlink behavior is platform-specific")
    def test_symlinked_cold_object_is_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            p=MemoryBraidPipeline(Path(d))
            archived=p.archive_verified(memory_id="candidate",payload={"x":1},provenance=prov())
            cold=Path(archived["cold_path"]); outside=Path(d)/"outside.json"
            outside.write_text(cold.read_text())
            cold.unlink(); cold.symlink_to(outside)
            with self.assertRaises(AdmissionRejected):
                p.retrieve_cold("candidate",archived["sha256"],provenance=prov())

    def test_hot_view_cannot_mutate_internal_memory(self):
        with tempfile.TemporaryDirectory() as d:
            p=MemoryBraidPipeline(Path(d))
            p.admit(memory_id="m",payload={"x":1},provenance=prov())
            view=p.hot
            with self.assertRaises(TypeError):
                view["other"]={"payload":{"x":2}}
            view["m"]["payload"]["x"]=99
            self.assertEqual(p.hot["m"]["payload"]["x"],1)

    @unittest.skipUnless(os.name == "posix", "POSIX permission semantics")
    def test_insecure_memory_root_is_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/"insecure"; root.mkdir(); root.chmod(0o755)
            with self.assertRaises(PermissionError): MemoryBraidPipeline(root)

    def test_archive_stays_cold_until_ava_selects_it(self):
        with tempfile.TemporaryDirectory() as d:
            p=MemoryBraidPipeline(Path(d))
            archived=p.archive_verified(memory_id="candidate",payload={"x":1},provenance=prov())
            self.assertTrue(archived["archived"]); self.assertEqual(archived["state"],"COLD")
            self.assertNotIn("candidate",p.hot); self.assertEqual(p.status()["warm_pockets"],0)
            loaded=p.retrieve_cold_by_id("candidate",provenance=prov())
            self.assertTrue(loaded["admitted"]); self.assertIn("candidate",p.hot)

    def test_identical_payloads_with_distinct_ids_keep_distinct_cold_identity(self):
        with tempfile.TemporaryDirectory() as d:
            p=MemoryBraidPipeline(Path(d))
            one=p.admit(memory_id="one",payload={"same":True},provenance=prov())
            two=p.admit(memory_id="two",payload={"same":True},provenance=prov())
            self.assertTrue(p.retrieve_cold("one",one["sha256"],provenance=prov())["admitted"])
            self.assertTrue(p.retrieve_cold("two",two["sha256"],provenance=prov())["admitted"])

    def test_cold_retrieval_reenters_all_gates(self):
        with tempfile.TemporaryDirectory() as d:
            p=MemoryBraidPipeline(Path(d)); first=p.admit(memory_id="m",payload={"x":1},provenance=prov())
            self.assertTrue(p.demote("m")); self.assertEqual(len(p.hot),0)
            second=p.retrieve_cold("m",first["sha256"],provenance=prov())
            self.assertTrue(second["admitted"]); self.assertEqual(len(second["gates"]),3)
if __name__=="__main__": unittest.main()
