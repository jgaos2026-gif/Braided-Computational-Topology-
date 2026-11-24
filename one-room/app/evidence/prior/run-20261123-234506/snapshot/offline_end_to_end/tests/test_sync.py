#!/usr/bin/env python3
"""Unit tests for sync.py (hash-chained ledger + safe reconnection sync)."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sync import GENESIS, Ledger, record_hash, sync_merge


class LedgerTests(unittest.TestCase):
    def test_append_and_verify_intact(self):
        led = Ledger()
        led.append("a", {"x": 1})
        led.append("b", {"x": 2})
        ok, reason, bad = led.verify()
        self.assertTrue(ok)
        self.assertIsNone(bad)
        self.assertEqual(led.records[0]["prev_hash"], GENESIS)
        self.assertEqual(led.records[1]["prev_hash"], led.records[0]["hash"])

    def test_hash_is_deterministic(self):
        self.assertEqual(record_hash("a", {"x": 1}, GENESIS), record_hash("a", {"x": 1}, GENESIS))

    def test_tampered_payload_detected(self):
        led = Ledger()
        led.append("a", {"x": 1})
        led.append("b", {"x": 2})
        led.records[0]["payload"] = {"x": 99}
        ok, _reason, bad = led.verify()
        self.assertFalse(ok)
        self.assertEqual(bad, 0)

    def test_tampered_hash_detected(self):
        led = Ledger()
        led.append("a", {"x": 1})
        led.records[0]["hash"] = "0" * 64
        ok, _reason, bad = led.verify()
        self.assertFalse(ok)
        self.assertEqual(bad, 0)

    def test_trusted_prefix_stops_at_tamper(self):
        led = Ledger()
        led.append("a", {"x": 1})
        led.append("b", {"x": 2})
        led.append("c", {"x": 3})
        led.records[1]["payload"] = {"x": 99}
        trusted, bad = led.trusted_prefix()
        self.assertEqual([r["id"] for r in trusted], ["a"])
        self.assertEqual([r["id"] for r in bad], ["b", "c"])

    def test_round_trip(self):
        led = Ledger()
        led.append("a", {"x": 1})
        led.append("b", {"x": 2})
        led2 = Ledger.from_dict(led.to_dict())
        self.assertEqual([r["hash"] for r in led2.records], [r["hash"] for r in led.records])
        self.assertTrue(led2.verify()[0])


class SyncTests(unittest.TestCase):
    def _base(self):
        led = Ledger()
        led.append("r1", {"event": "baseline"})
        led.append("r2", {"event": "checkpoint"})
        return led

    def test_clean_sync_identical(self):
        base = self._base()
        a = Ledger.from_dict(base.to_dict())
        b = Ledger.from_dict(base.to_dict())
        res = sync_merge(a, b)
        self.assertEqual(res["outcome"], "clean")
        self.assertEqual(res["conflicts"], [])
        self.assertEqual(res["quarantined"], [])
        self.assertEqual(len(res["merged"]), 2)
        self.assertTrue(res["merged"].verify()[0])

    def test_fast_forward_one_side_appends(self):
        base = self._base()
        a = Ledger.from_dict(base.to_dict())
        b = Ledger.from_dict(base.to_dict())
        a.append("r3", {"event": "score", "score": 88})
        res = sync_merge(a, b)
        self.assertEqual(res["outcome"], "fast_forward")
        self.assertEqual(res["conflicts"], [])
        self.assertEqual([r["id"] for r in res["merged"].records], ["r1", "r2", "r3"])
        self.assertTrue(res["merged"].verify()[0])

    def test_divergent_both_preserved_and_conflict_recorded(self):
        base = self._base()
        a = Ledger.from_dict(base.to_dict())
        b = Ledger.from_dict(base.to_dict())
        a.append("r3-a", {"event": "score", "score": 88})
        b.append("r3-b", {"event": "scan", "healthy": True})
        res = sync_merge(a, b)
        self.assertEqual(res["outcome"], "conflict")
        self.assertEqual(len(res["conflicts"]), 1)
        ids = [r["id"] for r in res["merged"].records]
        self.assertIn("r3-a", ids)
        self.assertIn("r3-b", ids)
        self.assertTrue(any(r["payload"].get("type") == "CONFLICT" for r in res["merged"].records))
        self.assertTrue(res["merged"].verify()[0])
        # Nothing was overwritten: both sides' original records are intact.
        by_id = {r["id"]: r for r in res["merged"].records}
        self.assertEqual(by_id["r3-a"]["payload"], {"event": "score", "score": 88})
        self.assertEqual(by_id["r3-b"]["payload"], {"event": "scan", "healthy": True})

    def test_tampered_record_quarantined_not_merged(self):
        base = self._base()
        a = Ledger.from_dict(base.to_dict())
        b = Ledger.from_dict(base.to_dict())
        b.append("r3", {"event": "score", "score": 88})
        b.records[-1]["payload"] = {"event": "score", "score": 100}  # silent edit, hash stale
        res = sync_merge(a, b)
        self.assertEqual(res["outcome"], "tamper")
        self.assertEqual([r["id"] for r in res["quarantined"]], ["r3"])
        self.assertNotIn("r3", [r["id"] for r in res["merged"].records])
        self.assertEqual(len(res["merged"]), 2)
        self.assertTrue(res["merged"].verify()[0])

    def test_tampered_record_after_good_records(self):
        # Tamper in the middle: the good prefix still merges, the bad tail does not.
        base = self._base()
        a = Ledger.from_dict(base.to_dict())
        b = Ledger.from_dict(base.to_dict())
        b.append("r3", {"event": "score", "score": 88})
        b.append("r4", {"event": "scan", "healthy": True})
        b.records[2]["payload"] = {"event": "score", "score": 100}
        res = sync_merge(a, b)
        self.assertEqual([r["id"] for r in res["quarantined"]], ["r3", "r4"])
        self.assertEqual(len(res["merged"]), 2)
        self.assertTrue(res["merged"].verify()[0])

    def test_merge_is_deterministic(self):
        base = self._base()
        a = Ledger.from_dict(base.to_dict())
        b = Ledger.from_dict(base.to_dict())
        a.append("r3-a", {"event": "score", "score": 88})
        b.append("r3-b", {"event": "scan", "healthy": True})
        h1 = [r["hash"] for r in sync_merge(a, b)["merged"].records]
        h2 = [r["hash"] for r in sync_merge(a, b)["merged"].records]
        self.assertEqual(h1, h2)


if __name__ == "__main__":
    unittest.main()
