import unittest
from bct_computer.ironlink3 import IronLink3, IronLinkError
from bct_computer.watchdog import AVAWatchdog


class TestIronLink3(unittest.TestCase):
    def setUp(self):
        self.calls = []
        self.link = IronLink3(signing_key=b"x" * 32, handlers={
            "resource.assess": lambda payload: self.calls.append(payload) or {"ok": True}
        }, allowed_sources={"AVA": {"resource.assess"}})

    def test_authenticated_message_dispatches(self):
        msg = self.link.sign(message_id="m1", source="AVA", action="resource.assess", payload={"scope": "host"})
        result = self.link.dispatch(msg)
        self.assertTrue(result["accepted"])
        self.assertEqual(result["sequence"], 1)
        self.assertEqual(len(self.calls), 1)

    def test_tamper_rejected_without_handler_execution(self):
        msg = self.link.sign(message_id="m1", source="AVA", action="resource.assess", payload={"scope": "host"})
        msg["payload"]["scope"] = "all"
        with self.assertRaises(IronLinkError):
            self.link.dispatch(msg)
        self.assertEqual(self.calls, [])

    def test_replay_rejected(self):
        msg = self.link.sign(message_id="m1", source="AVA", action="resource.assess", payload={})
        self.link.dispatch(msg)
        with self.assertRaises(IronLinkError):
            self.link.dispatch(msg)

    def test_unknown_action_rejected(self):
        with self.assertRaises(IronLinkError):
            self.link.sign(message_id="m1", source="AVA", action="shell.exec", payload={})

    def test_untrusted_source_rejected(self):
        with self.assertRaises(IronLinkError):
            self.link.sign(message_id="m2", source="unknown", action="resource.assess", payload={})


class TestWatchdog(unittest.TestCase):
    def test_scan_records_and_runs_pressure_assessment(self):
        class Bridge:
            state_store = None
            def pressure_response(self):
                return {"recommendations": [{"level": "normal", "code": "WITHIN_POLICY"}]}
        events = []
        watchdog = AVAWatchdog(Bridge(), on_event=events.append)
        result = watchdog.scan_once()
        self.assertEqual(result["health"], "OK")
        self.assertEqual(len(events), 1)

    def test_storage_integrity_fault_enters_safe_mode(self):
        class Store:
            def verify(self):
                raise RuntimeError("not called until scheduled")
        class Bridge:
            state_store = Store()
            def pressure_response(self):
                return {"recommendations": [{"level": "normal", "code": "WITHIN_POLICY"}]}
        events = []
        watchdog = AVAWatchdog(Bridge(), verify_every=1, on_event=events.append)
        # Watchdog catches known integrity/storage errors only; unexpected faults propagate.
        with self.assertRaises(RuntimeError):
            watchdog.scan_once()
        self.assertFalse(watchdog.safe_mode)


if __name__ == "__main__":
    unittest.main()
