#!/usr/bin/env python3
"""Unit tests for the audit-integrity check in offline_runner.py."""

import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import offline_runner


class AuditTests(unittest.TestCase):
    def test_sha256_file_matches_hashlib(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "f.txt"
            p.write_bytes(b"hello offline\n")
            expected = hashlib.sha256(b"hello offline\n").hexdigest()
            self.assertEqual(offline_runner.sha256_file(p), expected)

    def test_audit_flags_missing_evidence(self):
        pieces = [{
            "piece": "linux_hardening",
            "passed": False,
            "evidence": {},
            "evidence_files": ["/nonexistent/evidence.json"],
        }]
        with tempfile.TemporaryDirectory() as d:
            snap = Path(d) / "snap"
            snap.mkdir()
            res = offline_runner.audit_check(Path(d), pieces, snap)
            self.assertFalse(res["passed"])
            self.assertTrue(any("missing" in c["detail"] for c in res["checks"]))

    def test_audit_flags_empty_evidence(self):
        with tempfile.TemporaryDirectory() as d:
            empty = Path(d) / "empty.json"
            empty.write_bytes(b"")
            pieces = [{
                "piece": "ai_grounding",
                "passed": False,
                "evidence": {},
                "evidence_files": [str(empty)],
            }]
            snap = Path(d) / "snap"
            snap.mkdir()
            res = offline_runner.audit_check(Path(d), pieces, snap)
            self.assertFalse(res["passed"])
            self.assertTrue(any("empty" in c["detail"] for c in res["checks"]))

    def test_audit_passes_on_complete_good_evidence(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            # Fabricate a complete, well-formed evidence set.
            h_json = root / "h.json"
            h_json.write_text(json.dumps({
                "score_before": 76, "score_after": 88,
                "verification_after": {"regression_passed": True},
                "rollback": {"all_match": True},
            }), encoding="utf-8")
            h_md = root / "h.md"
            h_md.write_text("# evidence\n", encoding="utf-8")
            g_json = root / "g.json"
            g_json.write_text(json.dumps({"total": 19, "passed": 19, "summary": {}}), encoding="utf-8")
            g_md = root / "g.md"
            g_md.write_text("# evidence\n", encoding="utf-8")
            scen = root / "scenario.json"
            scen.write_text(json.dumps({"passed": True, "failed_steps": [], "steps": []}), encoding="utf-8")
            pieces = [
                {"piece": "linux_hardening", "passed": True,
                 "evidence": {"score_before": 76, "score_after": 88, "regression_passed": True},
                 "evidence_files": [str(h_json), str(h_md)]},
                {"piece": "ai_grounding", "passed": True,
                 "evidence": {"total": 19, "passed": 19},
                 "evidence_files": [str(g_json), str(g_md)]},
                {"piece": "castle_integrity", "passed": True,
                 "evidence": {"passed": True, "failed_steps": []},
                 "evidence_files": [str(scen)], "home": str(root / "no-such-home")},
            ]
            snap = root / "snap"
            snap.mkdir()
            res = offline_runner.audit_check(root, pieces, snap)
            # The castle ledger check will fail (no home dir), so overall is
            # False -- but every evidence-file check must pass.
            file_checks = [c for c in res["checks"] if c["check"].startswith("evidence")]
            self.assertTrue(all(c["ok"] for c in file_checks), file_checks)
            self.assertTrue(any("castle ledger" in c["check"] and not c["ok"] for c in res["checks"]))


if __name__ == "__main__":
    unittest.main()
