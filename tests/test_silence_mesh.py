import random
import tempfile
import time
import unittest
from pathlib import Path

from bct_computer.silence_mesh import Ledger, Membrane, SilenceMesh, SilenceMeshError


class SilenceMeshTests(unittest.TestCase):
    def test_honest_message_and_silent_mac_rejection(self):
        mesh = SilenceMesh.grid(1, 2, reject_threshold=20)
        mesh.send("n0_0", "n0_1", {"hello": "world"})
        self.assertEqual(mesh.nodes["n0_1"].inbox, [("n0_0", {"hello": "world"})])
        membrane = mesh.membranes[("n0_0", "n0_1")]
        bad = membrane.seal({"x": 1})
        bad["mac"] = "0" * 64
        before = len(mesh.nodes["n0_1"].inbox)
        mesh._deliver(membrane, bad)
        self.assertEqual(len(mesh.nodes["n0_1"].inbox), before)
        self.assertEqual(mesh.ledger.of_kind("DROP")[-1]["data"]["reason"], "mac")

    def test_payload_tampering_route_schema_and_stale_rejected(self):
        mesh = SilenceMesh.grid(1, 2, reject_threshold=100)
        membrane = mesh.membranes[("n0_0", "n0_1")]
        env = membrane.seal({"x": 1})
        env["payload"] = {"x": 2}
        mesh._deliver(membrane, env)
        self.assertEqual(mesh.ledger.of_kind("DROP")[-1]["data"]["reason"], "mac")
        wrong = mesh.membranes[("n0_1", "n0_0")]
        mesh._deliver(wrong, membrane.seal({"x": 3}))
        self.assertEqual(mesh.ledger.of_kind("DROP")[-1]["data"]["reason"], "route")
        mesh._deliver(membrane, "garbage")
        self.assertEqual(mesh.ledger.of_kind("DROP")[-1]["data"]["reason"], "schema")
        stale = membrane.seal({"x": 4}, now=time.time() - 3600)
        mesh._deliver(membrane, stale)
        self.assertEqual(mesh.ledger.of_kind("DROP")[-1]["data"]["reason"], "stale")

    def test_nan_infinity_bool_and_bad_nonce_rejected(self):
        mesh = SilenceMesh.grid(1, 2, reject_threshold=100)
        membrane = mesh.membranes[("n0_0", "n0_1")]
        for bad_ts in (float("nan"), float("inf"), True):
            env = membrane.seal({"ok": 1})
            env["ts"] = bad_ts
            mesh._deliver(membrane, env)
            self.assertIn(mesh.ledger.of_kind("DROP")[-1]["data"]["reason"], {"timestamp", "malformed"})
        env = membrane.seal({"ok": 1})
        env["nonce"] = []
        mesh._deliver(membrane, env)
        self.assertEqual(mesh.ledger.of_kind("DROP")[-1]["data"]["reason"], "nonce")

    def test_replay_cache_fails_closed_instead_of_evicting_live_nonces(self):
        mesh = SilenceMesh.grid(1, 2, nonce_cache=2, reject_threshold=100)
        membrane = mesh.membranes[("n0_0", "n0_1")]
        first = membrane.seal({"n": 1}, nonce="one")
        second = membrane.seal({"n": 2}, nonce="two")
        third = membrane.seal({"n": 3}, nonce="three")
        mesh._deliver(membrane, first)
        mesh._deliver(membrane, second)
        mesh._deliver(membrane, third)
        mesh._deliver(membrane, first)
        self.assertEqual(mesh.ledger.of_kind("DROP")[-1]["data"]["reason"], "replay")
        self.assertEqual(len(mesh.nodes["n0_1"].inbox), 2)

    def test_directional_keys_differ(self):
        mesh = SilenceMesh.grid(1, 2)
        self.assertNotEqual(mesh.membranes[("n0_0", "n0_1")].key,
                            mesh.membranes[("n0_1", "n0_0")].key)

    def test_corrupted_membrane_key_blocks_authenticated_messages(self):
        mesh = SilenceMesh.grid(1, 2)
        membrane = mesh.membranes[("n0_0", "n0_1")]
        membrane.key = b"corrupted-verifier-key"
        mesh.send("n0_0", "n0_1", {"command": "must-not-arrive"})
        self.assertEqual(mesh.nodes["n0_1"].inbox, [])
        self.assertEqual(mesh.ledger.of_kind("DROP")[-1]["data"]["reason"], "mac")
        self.assertTrue(mesh.ledger.verify())

    def test_bad_membrane_key_blocks_liquid_transfer(self):
        mesh = SilenceMesh.grid(1, 2)
        mesh.nodes["n0_0"].level = 80
        mesh.membranes[("n0_0", "n0_1")].key = b"corrupted"
        mesh.flow_step()
        self.assertEqual(mesh.nodes["n0_1"].level, 0)
        self.assertEqual(mesh.nodes["n0_0"].level, 80)

    def test_quarantine_is_edge_scoped_and_flood_ledger_bounded(self):
        mesh = SilenceMesh.grid(3, 3, reject_threshold=5)
        victim = "n1_1"
        membrane = mesh.membranes[(victim, "n1_2")]
        for i in range(20):
            mesh._deliver(membrane, {"src": victim, "dst": "n1_2",
                "ts": time.time(), "nonce": f"attack-{i}", "payload": {}, "mac": "0" * 64})
        self.assertEqual(mesh.nodes[victim].state, "ACTIVE")
        self.assertIn((victim, "n1_2"), mesh._quar)
        ledger_count = len(mesh.ledger.entries)
        for i in range(50):
            mesh._deliver(membrane, {"src": victim, "dst": "n1_2",
                "ts": time.time(), "nonce": f"flood-{i}", "payload": {}, "mac": "0" * 64})
        self.assertEqual(len(mesh.ledger.entries), ledger_count)
        self.assertTrue(mesh.nodes[victim].state == "ACTIVE")
        self.assertTrue(mesh.flow_step() >= 0)
        future = time.time() + 100
        mesh.route(victim, "n1_2", now=future)
        self.assertNotIn((victim, "n1_2"), mesh._quar)

    def test_quarantined_node_remains_live_on_other_edges(self):
        mesh = SilenceMesh.grid(3, 3, reject_threshold=5)
        victim = "n1_1"
        mesh.nodes[victim].level = 50
        membrane = mesh.membranes[(victim, "n1_2")]
        for i in range(5):
            mesh._deliver(membrane, {"src": victim, "dst": "n1_2",
                "ts": time.time(), "nonce": f"forged-{i}", "payload": {}, "mac": "0" * 64})
        self.assertEqual(mesh.nodes[victim].state, "ACTIVE")
        self.assertIn((victim, "n1_2"), mesh._quar)
        mesh.flow_step()
        self.assertLess(mesh.nodes[victim].level, 50)

    def test_route_avoids_quarantined_edges(self):
        mesh = SilenceMesh.grid(2, 2)
        mesh._quar[("n0_0", "n0_1")] = time.time() + 60
        path = mesh.route("n0_0", "n0_1")
        self.assertIsNotNone(path)
        self.assertNotEqual(path, ["n0_0", "n0_1"])

    def test_random_churn_conserves_and_respects_bounds(self):
        random.seed(7)
        mesh = SilenceMesh.grid(6, 6)
        for node in mesh.nodes.values():
            node.level = random.uniform(0, 100)
        initial = mesh.total()
        worst = 0.0
        for _ in range(400):
            r = random.random()
            node_id = random.choice(list(mesh.nodes))
            if r < 0.15:
                mesh.isolate(node_id, "churn")
            elif r < 0.30:
                mesh.rejoin(node_id)
            mesh.flow_step()
            worst = max(worst, abs(mesh.total() - initial))
            self.assertTrue(all(-1e-9 <= n.level <= n.capacity + 1e-9
                                for n in mesh.nodes.values()))
        self.assertLess(worst, 1e-6)
        self.assertTrue(mesh.ledger.verify())

    def test_brigade_does_not_mutate_membrane_keys(self):
        mesh = SilenceMesh.grid(4, 4)
        keys = {edge: membrane.key for edge, membrane in mesh.membranes.items()}
        mesh.nodes["n0_0"].level = 100
        mesh.settle()
        mesh.isolate("n1_1")
        mesh.rejoin("n1_1")
        mesh.settle()
        self.assertEqual(keys, {edge: membrane.key for edge, membrane in mesh.membranes.items()})

    def test_ten_by_ten_point_source_converges(self):
        mesh = SilenceMesh.grid(10, 10)
        mesh.nodes["n0_0"].level = 100
        mesh.settle(max_steps=5000)
        fills = [node.fill for node in mesh.nodes.values()]
        self.assertLess(max(fills) - min(fills), 0.01)

    def test_isolate_midflow_conserves_volume(self):
        mesh = SilenceMesh.grid(5, 5)
        mesh.nodes["n2_2"].level = 100
        before = mesh.total()
        mesh.flow_step()
        mesh.isolate("n2_2")
        mesh.settle()
        self.assertAlmostEqual(mesh.total(), before, places=6)
        self.assertTrue(mesh.assert_invariants(before))

    def test_corrupted_membrane_blocks_isolation_evacuation(self):
        mesh = SilenceMesh.grid(1, 2)
        mesh.nodes["n0_0"].level = 75
        mesh.membranes[("n0_0", "n0_1")].key = b"damaged-key"
        mesh.isolate("n0_0", reason="fault injection")
        self.assertEqual(mesh.nodes["n0_0"].level, 75)
        self.assertEqual(mesh.nodes["n0_1"].level, 0)
        self.assertTrue(mesh.ledger.of_kind("STRANDED"))
        self.assertTrue(mesh.ledger.verify())

    def test_stranded_load_is_recorded(self):
        mesh = SilenceMesh.grid(1, 2)
        mesh.nodes["n0_0"].level = 100
        mesh.nodes["n0_1"].level = 100
        mesh.isolate("n0_0")
        self.assertEqual(mesh.nodes["n0_0"].level, 100)
        self.assertTrue(mesh.ledger.of_kind("STRANDED"))

    def test_durable_ledger_reload_and_tamper_detection(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "events.jsonl"
            ledger = Ledger(path)
            ledger.append("ONE", {"value": 1})
            ledger.append("TWO", {"value": 2})
            loaded = Ledger(path)
            self.assertTrue(loaded.verify())
            self.assertEqual(len(loaded.entries), 2)
            content = path.read_text().replace('"value":1', '"value":9')
            path.write_text(content)
            with self.assertRaises(SilenceMeshError):
                Ledger(path)

    def test_runtime_node_corruption_blocks_flow(self):
        mesh = SilenceMesh.grid(1, 2)
        mesh.nodes["n0_0"].level = 50
        mesh.nodes["n0_0"].capacity = float("nan")
        self.assertEqual(mesh.flow_step(), 0.0)
        self.assertFalse(mesh.assert_invariants())

    def test_invalid_configuration_rejected(self):
        for kwargs in ({"reject_threshold": 0}, {"quarantine_secs": float("nan")},
                       {"max_age": 0}, {"nonce_cache": 0}):
            with self.assertRaises(SilenceMeshError):
                SilenceMesh(**kwargs)
        with self.assertRaises(SilenceMeshError):
            SilenceMesh.grid(0, 2)
        mesh = SilenceMesh()
        with self.assertRaises(SilenceMeshError):
            mesh.add_node("bad", capacity=float("inf"))
        mesh.add_node("good")
        with self.assertRaises(SilenceMeshError):
            mesh.add_node("good")

    def test_accepted_payload_is_detached_from_sender(self):
        mesh = SilenceMesh.grid(1, 2)
        payload = {"nested": {"value": 1}}
        mesh.send("n0_0", "n0_1", payload)
        payload["nested"]["value"] = 999
        self.assertEqual(mesh.nodes["n0_1"].inbox[0][1]["nested"]["value"], 1)

    def test_extra_envelope_fields_are_rejected(self):
        mesh = SilenceMesh.grid(1, 2, reject_threshold=100)
        membrane = mesh.membranes[("n0_0", "n0_1")]
        env = membrane.seal({"ok": True})
        env["untrusted_extension"] = "ambiguous"
        mesh._deliver(membrane, env)
        self.assertEqual(mesh.ledger.of_kind("DROP")[-1]["data"]["reason"], "schema")

    def test_invalid_evidence_chain_blocks_mutations(self):
        mesh = SilenceMesh.grid(1, 2)
        mesh.nodes["n0_0"].level = 80
        mesh.ledger.entries[0]["data"]["id"] = "tampered"
        before = mesh.total()
        self.assertEqual(mesh.flow_step(), 0.0)
        mesh.send("n0_0", "n0_1", {"must": "not arrive"})
        membrane = mesh.membranes[("n0_0", "n0_1")]
        mesh._deliver(membrane, membrane.seal({"also": "blocked"}))
        self.assertEqual(mesh.nodes["n0_1"].inbox, [])
        self.assertEqual(mesh.total(), before)
        with self.assertRaises(RuntimeError):
            mesh.isolate("n0_0")

    def test_concurrent_sends_keep_ledger_valid(self):
        import concurrent.futures
        mesh = SilenceMesh.grid(1, 2, reject_threshold=1000)
        def send(i):
            mesh.send("n0_0", "n0_1", {"i": i})
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            list(pool.map(send, range(200)))
        self.assertEqual(len(mesh.nodes["n0_1"].inbox), 200)
        self.assertTrue(mesh.ledger.verify())

    def test_inbox_is_bounded_and_overflow_is_recorded(self):
        mesh = SilenceMesh.grid(1, 2, max_inbox=2)
        for i in range(3):
            mesh.send("n0_0", "n0_1", {"i": i})
        self.assertEqual(len(mesh.nodes["n0_1"].inbox), 2)
        self.assertEqual(mesh.ledger.of_kind("DROP")[-1]["data"]["reason"], "inbox_full")
        self.assertTrue(mesh.ledger.verify())

    def test_oversized_payload_is_rejected(self):
        mesh = SilenceMesh.grid(1, 2, max_payload_bytes=64)
        mesh.send("n0_0", "n0_1", {"blob": "x" * 100})
        self.assertEqual(mesh.nodes["n0_1"].inbox, [])
        self.assertEqual(mesh.ledger.of_kind("DROP")[-1]["data"]["reason"], "payload_too_large")
        self.assertTrue(mesh.ledger.verify())

    def test_invalid_queue_and_payload_limits_rejected(self):
        for kwargs in ({"max_inbox": 0}, {"max_inbox": True},
                       {"max_payload_bytes": 0}, {"max_payload_bytes": False}):
            with self.assertRaises(SilenceMeshError):
                SilenceMesh(**kwargs)

    def test_oversized_payload_rejected_before_mac_serialization(self):
        mesh = SilenceMesh.grid(1, 2, max_payload_bytes=64)
        membrane = mesh.membranes[("n0_0", "n0_1")]
        with self.assertRaises(SilenceMeshError):
            membrane.seal({"blob": "x" * 100})
        inbound = {
            "src": "n0_0", "dst": "n0_1", "ts": time.time(),
            "nonce": "oversized", "payload": {"blob": "x" * 100}, "mac": "0" * 64,
        }
        self.assertIsNone(membrane.admit(inbound))
        self.assertEqual(mesh.ledger.of_kind("DROP")[-1]["data"]["reason"], "payload_too_large")

    def test_payload_depth_and_cycles_rejected(self):
        mesh = SilenceMesh.grid(1, 2)
        cyclic = {}
        cyclic["self"] = cyclic
        with self.assertRaises(SilenceMeshError):
            mesh.membranes[("n0_0", "n0_1")].seal(cyclic)
        nested = value = {}
        for _ in range(34):
            child = {}
            value["next"] = child
            value = child
        with self.assertRaises(SilenceMeshError):
            mesh.membranes[("n0_0", "n0_1")].seal(nested)


if __name__ == "__main__":
    unittest.main()
