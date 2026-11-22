import json, tempfile, unittest
from pathlib import Path
from bct_computer.memory_pipeline import MemoryBraidPipeline
from bct_computer.core import HashChainLedger
from bct_computer.supabase_memory import (SupabaseAVAMemory, SupabaseNotConfigured,
    MemoryChainDivergence, entry_id_for, entry_hash_for, verify_page, build_entry)

def make_row(seq=1,previous="GENESIS"):
    row={"timestamp_text":"2026-11-21T10:00:00Z","thread_id":"t","cycle_id":"c","division":"MEMORY",
         "role":"ava","text":"hello","evidence_hash":None,"previous_hash":previous,"seq":seq}
    row["timestamp"]=row["timestamp_text"]; row["entry_id"]=entry_id_for(row)
    row["entry_hash"]=entry_hash_for(row); row["source"]="ava-merged"
    return row

class TestSupabaseMemory(unittest.TestCase):
    def test_build_entry_generates_matching_canonical_hashes(self):
        entry=build_entry(thread_id="t",cycle_id="c",division="MEMORY",role="ava",text="hello",previous_hash="GENESIS")
        self.assertEqual(entry["entry_id"],entry_id_for(entry))
        self.assertEqual(entry["entry_hash"],entry_hash_for(entry))
    def test_client_side_entry_hashes_verify(self):
        row=make_row(); result=verify_page([row])
        self.assertEqual(result["last_seq"],1); self.assertEqual(result["head"],row["entry_hash"])
    def test_tampered_payload_fails(self):
        row=make_row(); row["text"]="changed"
        with self.assertRaises(MemoryChainDivergence): verify_page([row])
    def test_wrong_previous_hash_fails(self):
        row=make_row(previous="f"*64)
        with self.assertRaises(MemoryChainDivergence): verify_page([row])
    def test_database_sequence_id_gap_is_allowed_when_hash_chain_links(self):
        row=make_row(seq=7,previous="GENESIS")
        self.assertEqual(verify_page([row])["last_seq"],7)
    def test_non_increasing_sequence_fails(self):
        row=make_row(seq=1)
        with self.assertRaises(MemoryChainDivergence): verify_page([row,row])
    def test_non_supabase_host_is_rejected_before_sending_service_key(self):
        client=SupabaseAVAMemory(url="https://attacker.example",key="server-key")
        with self.assertRaises(SupabaseNotConfigured): client.verify_remote_chain()
    def test_missing_configuration_fails_closed(self):
        client=SupabaseAVAMemory(url="",key="")
        with self.assertRaises(SupabaseNotConfigured): client.verify_remote_chain()
    def test_verified_supabase_page_archives_cold_without_auto_hot(self):
        row=make_row(); client=SupabaseAVAMemory(url="https://example.supabase.co",key="server-key")
        client.verify_remote_chain=lambda:{"ok":True,"certified":False,"entries":1,"head":row["entry_hash"]}
        client.recall_page=lambda after_seq,limit: {"chain":{"ok":True,"certified":False,"entries":1,"head":row["entry_hash"]},"rows":[row] if after_seq==0 else []}
        with tempfile.TemporaryDirectory() as d:
            pipeline=MemoryBraidPipeline(Path(d)/"memory")
            result=client.sync_verified_page(Path(d)/"witness.json",pipeline=pipeline)
            self.assertTrue(result["ok"]); self.assertNotIn(row["entry_id"],pipeline.hot)
            self.assertEqual(pipeline.status()["cold_objects"],1)
            self.assertEqual(pipeline.ledger.verify()["records"],3)
    def test_tampered_local_witness_ledger_fails_closed(self):
        row=make_row(); client=SupabaseAVAMemory(url="https://example.supabase.co",key="server-key")
        client.verify_remote_chain=lambda:{"ok":True,"certified":False,"entries":1,"head":row["entry_hash"]}
        client.recall_page=lambda after_seq,limit:{"chain":{"ok":True,"certified":False,"entries":1,"head":row["entry_hash"]},"rows":[row] if after_seq==0 else []}
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"witness.json"; client.sync_verified_page(path)
            records=path.read_text().splitlines(); record=json.loads(records[0]); record["details"]["head"]="tampered"
            path.write_text(json.dumps(record)+"\n")
            with self.assertRaises(ValueError): client.sync_verified_page(path)
    def test_page_sync_requires_remote_chain_and_advances_witness(self):
        row=make_row(); client=SupabaseAVAMemory(url="https://example.supabase.co",key="server-key")
        client.verify_remote_chain=lambda:{"ok":True,"certified":False,"entries":1,"head":row["entry_hash"]}
        # Current recall_page contract returns a verified snapshot object, not a bare list.
        client.recall_page=lambda after_seq,limit: {
            "chain":{"ok":True,"certified":False,"entries":1,"head":row["entry_hash"]},
            "rows":[row] if after_seq==0 else []
        }
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"witness.json"; result=client.sync_verified_page(path)
            self.assertTrue(result["ok"])
            self.assertEqual(result["state"],"PAGE_VERIFIED_COLD_ARCHIVED")
            self.assertFalse(result["has_more"]); self.assertTrue(result["first_sync"])
            witness=HashChainLedger(path).read_records(1)[-1]["details"]
            self.assertEqual(witness["head"],row["entry_hash"])

if __name__=="__main__":unittest.main()
