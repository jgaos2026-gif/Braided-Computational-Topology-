import json, tempfile, unittest
from pathlib import Path
from unittest.mock import patch, MagicMock
from bct_computer.rooms_server import build_state
from bct_computer.supabase_sync import sync_ledger

class TestRoomsState(unittest.TestCase):
    def test_three_room_state_is_grounded_and_has_shared_schema(self):
        with tempfile.TemporaryDirectory() as d:
            with patch("bct_computer.rooms_server.sample_system",return_value={"memory":{"available_bytes":123}}):
                state=build_state(Path(d)/"state",Path(d)/"memory")
            self.assertEqual(state["schema"],"bct.rooms.state.v1")
            self.assertEqual(state["host"]["memory"]["available_bytes"],123)
            self.assertIn("proof",state); self.assertIn("memory",state); self.assertIn("events",state)
            self.assertFalse(state["supabase_configured"])

class TestSupabaseSync(unittest.TestCase):
    def test_missing_credentials_fails_closed(self):
        with tempfile.TemporaryDirectory() as d, patch.dict("os.environ",{},clear=True):
            path=Path(d)/"events.jsonl"; path.write_text("")
            with self.assertRaises(RuntimeError): sync_ledger(path)
    def test_sync_posts_hash_chain_records_without_echoing_secret(self):
        with tempfile.TemporaryDirectory() as d, patch.dict("os.environ",{},clear=True):
            path=Path(d)/"events.jsonl"
            path.write_text(json.dumps({"record_hash":"a"*64,"previous_hash":"0"*64,
                "timestamp_utc":"2026-11-21T00:00:00Z","event":"TEST","details":{"ok":True}})+"\n")
            response=MagicMock(); response.status=201
            response.__enter__.return_value=response
            with patch("urllib.request.urlopen",return_value=response) as send:
                result=sync_ledger(path,url="https://example.supabase.co",key="server-secret")
            self.assertEqual(result["submitted"],1); self.assertEqual(result["http_status"],201)
            request=send.call_args.args[0]
            self.assertEqual(request.get_header("Authorization"),"Bearer server-secret")
            self.assertIn("on_conflict=record_hash",request.full_url)
            self.assertNotIn("server-secret",request.data.decode())
if __name__=="__main__":unittest.main()
