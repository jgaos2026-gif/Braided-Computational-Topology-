import json
import subprocess
import sys
import unittest


class TopologyCliTests(unittest.TestCase):
    def test_valid_topology_command_is_analysis_only(self):
        result = subprocess.run(
            [sys.executable, "-m", "bct_computer.cli", "topology", "--strands", "3",
             "--crossing", "1:1", "--crossing", "2:-1"],
            text=True, capture_output=True, check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout)
        self.assertTrue(payload["artin_relation_checks"]["valid"])
        self.assertIn("analysis-only", payload["mode"])

    def test_invalid_topology_command_fails_closed(self):
        result = subprocess.run(
            [sys.executable, "-m", "bct_computer.cli", "topology", "--strands", "3",
             "--crossing", "3:1"],
            text=True, capture_output=True, check=False,
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("generator index", json.loads(result.stderr)["error"])


if __name__ == "__main__":
    unittest.main()
