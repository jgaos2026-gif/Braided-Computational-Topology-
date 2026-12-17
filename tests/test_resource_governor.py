import unittest
import os
import stat
import hashlib
import tempfile
import zlib
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

from unittest.mock import patch

from bct_computer.ava_bridge import AVAResourceBridge
from bct_computer.tier_store import BraidStore, TierIntegrityError
from bct_computer.governor import BoundedCache, WorkloadGate, recommendations, resource_profile, sample_system
from bct_computer import governor


class TestResourceGovernor(unittest.TestCase):
    def test_sample_is_read_only_and_well_formed(self):
        sample = sample_system()
        self.assertEqual(sample["schema"], 1)
        self.assertIn(sample["platform"]["system"], ("Windows", "Linux"))
        self.assertEqual(sample["observer"]["mode"], "read-only")
        self.assertFalse(sample["observer"]["external_process_control"])
        self.assertIn("available_bytes", sample["memory"])
        self.assertIn("page_faults", sample["memory"])
        self.assertIn("busy_percent", sample["cpu"])

    def test_linux_cpu_counters_do_not_double_count_guest_time(self):
        with patch("bct_computer.governor.Path.read_text",
                   return_value="cpu 100 0 50 800 50 0 0 0 1000 100"), \
             patch("bct_computer.governor.os.getloadavg", return_value=(0.0, 0.0, 0.0)):
            sample = governor._linux_cpu()
        self.assertEqual(sample["total_ticks"], 1000)
        self.assertEqual(sample["busy_ticks"], 150)

    def test_eight_gb_profile_is_conservative_and_bounded(self):
        profile = resource_profile({"memory": {"total_bytes": 8 * 1024 ** 3}})
        self.assertEqual(profile["profile"], "balanced-8gb")
        self.assertEqual(profile["workload_budget_bytes"], 512 * 1024 ** 2)
        self.assertEqual(profile["host_reserve_bytes"], 2048 * 1024 ** 2)
        self.assertEqual(profile["hot_state_budget_bytes"], 32 * 1024 ** 2)

    def test_profile_fails_to_conservative_defaults_without_total_ram(self):
        profile = resource_profile({"memory": {}})
        self.assertEqual(profile["profile"], "unknown-conservative")
        self.assertEqual(profile["workload_budget_bytes"], 128 * 1024 ** 2)

    def test_critical_memory_recommendation(self):
        sample = {"memory": {"available_ratio": 0.04, "committed_bytes": None, "commit_limit_bytes": None}}
        items = recommendations(sample)
        self.assertEqual(items[0]["level"], "critical")
        self.assertEqual(items[0]["code"], "LOW_AVAILABLE_MEMORY")

    def test_commit_pressure_recommendation(self):
        sample = {"memory": {"available_ratio": 0.5, "committed_bytes": 95, "commit_limit_bytes": 100}}
        items = recommendations(sample)
        self.assertIn("COMMIT_LIMIT_NEAR", {x["code"] for x in items})

    def test_unknown_telemetry_does_not_claim_normal(self):
        items = recommendations({"memory": {}})
        self.assertEqual(items[0]["code"], "MEMORY_TELEMETRY_UNAVAILABLE")

    def test_invalid_memory_ratios_fail_closed_as_unknown(self):
        for ratio in (float("nan"), float("inf"), -0.1, 1.1, True, "0.2"):
            with self.subTest(ratio=ratio):
                items = recommendations({"memory": {"available_ratio": ratio}})
                self.assertEqual(items[0]["level"], "unknown")
                self.assertEqual(items[0]["code"], "MEMORY_TELEMETRY_UNAVAILABLE")

    def test_workload_gate_rejects_non_integer_byte_estimates(self):
        gate = WorkloadGate(1024)
        for requested in (1.5, True, "100"):
            with self.subTest(requested=requested):
                with self.assertRaises(ValueError):
                    gate.admit("job", requested, available_bytes=2048)
        self.assertFalse(gate.admit("job", 100, available_bytes=-1)["admitted"])

    def test_bounded_cache_rejects_non_integer_byte_sizes(self):
        cache = BoundedCache(100)
        with self.assertRaises(ValueError):
            cache.put("bad", "value", 1.5)

    def test_workload_gate_enforces_budget_and_release(self):
        gate = WorkloadGate(1000, reserve_bytes=100)
        accepted = gate.admit("ava-job-1", 500, available_bytes=900)
        self.assertTrue(accepted["admitted"])
        rejected = gate.admit("ava-job-2", 400, available_bytes=900)
        self.assertFalse(rejected["admitted"])
        self.assertEqual(gate.release("ava-job-1"), 500)
        self.assertTrue(gate.admit("ava-job-2", 400, available_bytes=900)["admitted"])

    def test_workload_gate_concurrent_admission_never_exceeds_budget(self):
        gate = WorkloadGate(500)
        def reserve(i):
            return gate.admit(f"job-{i}", 100, available_bytes=500)["admitted"]
        with ThreadPoolExecutor(max_workers=8) as pool:
            outcomes = list(pool.map(reserve, range(8)))
        self.assertEqual(sum(outcomes), 5)
        self.assertEqual(gate.reserved_bytes, 500)

    def test_workload_gate_fails_closed_without_telemetry(self):
        gate = WorkloadGate(1024)
        self.assertFalse(gate.admit("job", 100, available_bytes=None)["admitted"])

    def test_bounded_cache_evicts_oldest_and_stays_bounded(self):
        cache = BoundedCache(max_bytes=10, max_items=2)
        cache.put("a", "A", 4)
        cache.put("b", "B", 4)
        evicted = cache.put("c", "C", 4)
        self.assertEqual(evicted, ["a"])
        self.assertIsNone(cache.get("a"))
        self.assertEqual(cache.get("b"), "B")
        self.assertLessEqual(cache.bytes, 10)
        self.assertLessEqual(len(cache._items), 2)

    def test_braid_store_posix_permissions_are_private(self):
        if os.name != "posix":
            self.skipTest("POSIX permissions only")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "private-state"
            with BraidStore(root) as store:
                self.assertEqual(stat.S_IMODE(root.stat().st_mode), 0o700)
                self.assertEqual(stat.S_IMODE(store.cold_dir.stat().st_mode), 0o700)
                self.assertEqual(stat.S_IMODE(store.db_path.stat().st_mode), 0o600)

    def test_braid_store_hot_warm_cold_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            with BraidStore(Path(tmp), hot_max_bytes=1024, warm_max_bytes=1024) as store:
                store.put("AVA.profile", {"name": "AVA", "version": 1})
                self.assertEqual(store.get("AVA.profile"), {"name": "AVA", "version": 1})
                status = store.status()
                self.assertEqual(status["hot"]["items"], 1)
                self.assertEqual(status["warm"]["items"], 1)
                self.assertEqual(status["cold"]["logical_objects"], 1)
                self.assertTrue(store.verify()["valid"])

    def test_braid_store_returned_hot_value_cannot_mutate_cached_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            with BraidStore(Path(tmp), hot_max_bytes=1024, warm_max_bytes=1024) as store:
                store.put("k", {"safe": True})
                returned = store.get("k")
                returned["safe"] = False
                self.assertEqual(store.get("k"), {"safe": True})

    @unittest.skipUnless(os.name == "posix", "symlink behavior is platform-specific")
    def test_braid_store_rejects_symlinked_cold_blob(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "store"
            with BraidStore(root, warm_max_bytes=0) as store:
                result = store.put("k", {"safe": True})
                digest = result["sha256"]
                blob = root / "cold" / digest[:2] / (digest[2:] + ".z")
                external = Path(tmp) / "external.z"
                external.write_bytes(blob.read_bytes())
                store.hot.clear()
                blob.unlink()
                blob.symlink_to(external)
                with self.assertRaises(TierIntegrityError):
                    store.verify()

    def test_braid_store_oversized_update_does_not_return_stale_hot_value(self):
        with tempfile.TemporaryDirectory() as tmp:
            with BraidStore(Path(tmp), hot_max_bytes=20, warm_max_bytes=0) as store:
                store.put("k", {"v": 1})
                large = {"v": "x" * 100}
                store.put("k", large)
                self.assertEqual(store.get("k"), large)

    def test_braid_store_warm_corruption_falls_back_to_verified_cold(self):
        with tempfile.TemporaryDirectory() as tmp:
            with BraidStore(Path(tmp), hot_max_bytes=1024, warm_max_bytes=1024) as store:
                store.put("k", {"safe": True})
                store.hot.clear()
                store.db.execute("UPDATE warm_cache SET payload=?", (b"corrupt",))
                store.db.commit()
                self.assertEqual(store.get("k"), {"safe": True})
                self.assertTrue(store.verify()["valid"])

    def test_braid_store_rejects_decompression_bomb_size(self):
        raw = b"x" * 17
        digest = hashlib.sha256(raw).hexdigest()
        with tempfile.TemporaryDirectory() as tmp:
            with BraidStore(Path(tmp)) as store:
                with patch("bct_computer.tier_store.MAX_OBJECT_BYTES", 16):
                    with self.assertRaises(TierIntegrityError):
                        store._decode(zlib.compress(raw), digest)

    def test_braid_store_cold_corruption_fails_verification(self):
        with tempfile.TemporaryDirectory() as tmp:
            with BraidStore(Path(tmp), hot_max_bytes=1, warm_max_bytes=0) as store:
                result = store.put("k", {"safe": True})
                digest = result["sha256"]
            blob = Path(tmp) / "cold" / digest[:2] / (digest[2:] + ".z")
            blob.write_bytes(b"tampered")
            with BraidStore(Path(tmp), warm_max_bytes=0) as reopened:
                with self.assertRaises(TierIntegrityError):
                    reopened.verify()

    def test_braid_store_delete_keeps_content_addressed_blob(self):
        with tempfile.TemporaryDirectory() as tmp:
            with BraidStore(Path(tmp)) as store:
                result = store.put("temporary", [1, 2, 3])
                digest = result["sha256"]
                blob = Path(tmp) / "cold" / digest[:2] / (digest[2:] + ".z")
                self.assertTrue(store.delete("temporary"))
                self.assertTrue(blob.exists())
                with self.assertRaises(KeyError):
                    store.get("temporary")

    def test_oversized_cache_entry_is_not_retained(self):
        cache = BoundedCache(max_bytes=4)
        self.assertEqual(cache.put("large", object(), 5), ["large"])
        self.assertEqual(cache.bytes, 0)

    def test_ava_bridge_admission_and_release(self):
        bridge = AVAResourceBridge(
            workload_budget_bytes=1024, host_reserve_bytes=128,
            cache_budget_bytes=256,
        )
        sample = {
            "timestamp_utc": "2026-11-21T00:00:00Z",
            "memory": {"available_bytes": 2048, "available_ratio": 0.5,
                       "committed_bytes": None, "commit_limit_bytes": None},
        }
        with patch("bct_computer.ava_bridge.sample_system", return_value=sample):
            decision = bridge.request_capacity("ava-task", 512)
        self.assertTrue(decision["admitted"])
        self.assertEqual(bridge.complete("ava-task"), 512)

    def test_ava_bridge_persists_memory_through_braid_store(self):
        with tempfile.TemporaryDirectory() as tmp:
            with AVAResourceBridge(
                workload_budget_bytes=1024, host_reserve_bytes=128,
                cache_budget_bytes=256, state_root=Path(tmp),
                hot_state_budget_bytes=64, warm_state_budget_bytes=1024,
            ) as bridge:
                bridge.put_memory("conversation:1", {"summary": "durable state"})
                self.assertEqual(bridge.get_memory("conversation:1"), {"summary": "durable state"})
                self.assertEqual(bridge.braid_status()["cold"]["logical_objects"], 1)

    def test_ava_bridge_selects_profile_from_host_memory(self):
        with tempfile.TemporaryDirectory() as tmp:
            sample = {"memory": {"total_bytes": 8 * 1024 ** 3}}
            with patch("bct_computer.ava_bridge.sample_system", return_value=sample):
                with AVAResourceBridge.for_host(state_root=Path(tmp)) as bridge:
                    self.assertEqual(bridge.profile["profile"], "balanced-8gb")
                    self.assertEqual(bridge.gate.budget_bytes, 512 * 1024 ** 2)

    def test_critical_pressure_releases_only_ava_owned_caches(self):
        with tempfile.TemporaryDirectory() as tmp:
            with AVAResourceBridge(
                workload_budget_bytes=1024, host_reserve_bytes=128,
                cache_budget_bytes=256, state_root=Path(tmp),
            ) as bridge:
                bridge.cache_put("rebuildable-index", {"x": 1}, 32)
                bridge.put_memory("durable-context", {"summary": "keep this"})
                sample = {
                    "timestamp_utc": "2026-11-21T00:00:00Z",
                    "memory": {"available_bytes": 100, "available_ratio": 0.03,
                               "committed_bytes": None, "commit_limit_bytes": None},
                }
                with patch("bct_computer.ava_bridge.sample_system", return_value=sample):
                    result = bridge.pressure_response()
                self.assertTrue(result["cache_released"])
                self.assertEqual(result["cache_evicted_keys"], ["rebuildable-index"])
                self.assertEqual(bridge.cache.bytes, 0)
                self.assertTrue(result["braid_hot_cache_released"])
                self.assertEqual(result["braid_hot_evicted_keys"], ["durable-context"])
                self.assertEqual(bridge.braid_status()["hot"]["items"], 0)
                self.assertEqual(bridge.get_memory("durable-context"), {"summary": "keep this"})


if __name__ == "__main__":
    unittest.main()
