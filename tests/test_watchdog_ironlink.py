import json
import os
import tempfile
import unittest
from pathlib import Path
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

    def test_dispatch_rejects_unsigned_extra_envelope_fields(self):
        msg = self.link.sign(message_id="extra", source="AVA", action="resource.assess", payload={})
        msg["admin"] = True
        with self.assertRaises(IronLinkError):
            self.link.dispatch(msg)
        self.assertEqual(self.calls, [])

    def test_sign_detaches_caller_owned_payload(self):
        payload = {"nested": {"value": 1}}
        msg = self.link.sign(message_id="detached", source="AVA", action="resource.assess", payload=payload)
        payload["nested"]["value"] = 2
        self.link.dispatch(msg)
        self.assertEqual(self.calls[-1], {"nested": {"value": 1}})

    def test_replay_window_exhaustion_does_not_evict_history(self):
        calls = []
        link = IronLink3(
            signing_key=b"y" * 32,
            handlers={"resource.assess": lambda payload: calls.append(payload)},
            allowed_sources={"AVA": {"resource.assess"}},
            max_seen_messages=1,
        )
        first = link.sign(message_id="first", source="AVA", action="resource.assess", payload={})
        second = link.sign(message_id="second", source="AVA", action="resource.assess", payload={})
        link.dispatch(first)
        with self.assertRaises(IronLinkError):
            link.dispatch(second)
        with self.assertRaises(IronLinkError):
            link.dispatch(first)
        self.assertEqual(len(calls), 1)


class TestWatchdog(unittest.TestCase):
    def test_scan_records_and_runs_pressure_assessment(self):
        class Bridge:
            state_store = None
            def pressure_response(self):
                return {"recommendations": [{"level": "normal", "code": "WITHIN_POLICY"}]}
        events = []
        watchdog = AVAWatchdog(Bridge(), on_event=events.append)
        result = watchdog.scan_once()
        self.assertEqual(result["health"], "EVIDENCE_UNAVAILABLE")
        self.assertTrue(result["safe_mode"])
        self.assertFalse(result["evidence_persisted"])
        self.assertEqual(len(events), 1)

    def test_safe_mode_latch_survives_watchdog_restart(self):
        class Bridge:
            state_store = None
            def pressure_response(self):
                return {"recommendations": [{"level": "normal", "code": "WITHIN_POLICY"}]}
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "events.jsonl"
            log.write_text(json.dumps({"health": "WATCHDOG_FAULT", "safe_mode": True}) + "\n", encoding="utf-8")
            if os.name == "posix":
                log.chmod(0o600)
            watchdog = AVAWatchdog(Bridge(), event_log=log)
            self.assertTrue(watchdog.safe_mode)
            result = watchdog.scan_once()
            self.assertEqual(result["health"], "SAFE_MODE")
            self.assertTrue(result["safe_mode"])

    def test_malformed_watchdog_log_latches_safe_mode(self):
        class Bridge:
            state_store = None
            def pressure_response(self):
                return {"recommendations": [{"level": "normal", "code": "WITHIN_POLICY"}]}
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "events.jsonl"
            log.write_text("{not-json}\n", encoding="utf-8")
            if os.name == "posix":
                log.chmod(0o600)
            watchdog = AVAWatchdog(Bridge(), event_log=log)
            self.assertTrue(watchdog.safe_mode)

    def test_watchdog_without_any_evidence_sink_fails_closed(self):
        class Bridge:
            state_store = None
            def pressure_response(self):
                return {"recommendations": [{"level": "normal", "code": "WITHIN_POLICY"}]}
        result = AVAWatchdog(Bridge()).scan_once()
        self.assertEqual(result["health"], "EVIDENCE_UNAVAILABLE")
        self.assertTrue(result["safe_mode"])
        self.assertFalse(result["evidence_persisted"])

    def test_unexpected_monitor_fault_enters_sticky_safe_mode(self):
        class Store:
            def verify(self):
                raise RuntimeError("unexpected storage fault")
        class Bridge:
            state_store = Store()
            def pressure_response(self):
                return {"recommendations": [{"level": "normal", "code": "WITHIN_POLICY"}]}
        events = []
        watchdog = AVAWatchdog(Bridge(), verify_every=1, on_event=events.append)
        result = watchdog.scan_once()
        self.assertEqual(result["health"], "WATCHDOG_FAULT")
        self.assertTrue(watchdog.safe_mode)
        self.assertTrue(events[0]["safe_mode"])
        # A later clean observation cannot silently clear a latched safe mode.
        class CleanBridge:
            state_store = None
            def pressure_response(self):
                return {"recommendations": [{"level": "normal", "code": "WITHIN_POLICY"}]}
        watchdog.bridge = CleanBridge()
        self.assertEqual(watchdog.scan_once()["health"], "SAFE_MODE")
        self.assertTrue(watchdog.safe_mode)

    def test_event_log_failure_cannot_be_reported_healthy(self):
        class Bridge:
            state_store = None
            def pressure_response(self):
                return {"recommendations": [{"level": "normal", "code": "WITHIN_POLICY"}]}
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "events.jsonl"
            watchdog = AVAWatchdog(Bridge(), event_log=log, max_event_log_bytes=1024)
            first = watchdog.scan_once()
            self.assertTrue(first["evidence_persisted"])
            # Fill the configured evidence budget without deleting/rotating old records.
            log.write_text("x" * 1024, encoding="utf-8")
            second = watchdog.scan_once()
            self.assertEqual(second["health"], "EVIDENCE_OR_NOTIFICATION_FAILURE")
            self.assertTrue(second["safe_mode"])
            self.assertFalse(second["evidence_persisted"])

    def test_notification_callback_failure_enters_safe_mode(self):
        class Bridge:
            state_store = None
            def pressure_response(self):
                return {"recommendations": [{"level": "normal", "code": "WITHIN_POLICY"}]}
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "events.jsonl"
            def broken_callback(_event):
                raise RuntimeError("notification unavailable")
            watchdog = AVAWatchdog(Bridge(), event_log=log, on_event=broken_callback)
            result = watchdog.scan_once()
            self.assertEqual(result["health"], "EVIDENCE_OR_NOTIFICATION_FAILURE")
            self.assertTrue(result["safe_mode"])
            self.assertTrue(result["evidence_persisted"])
            records = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
            self.assertEqual(records[-1]["health"], "NOTIFICATION_FAILURE")


if __name__ == "__main__":
    unittest.main()
