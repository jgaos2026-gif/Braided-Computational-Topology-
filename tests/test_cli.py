import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, MagicMock

from bct_computer import cli


class TestCLI(unittest.TestCase):
    def test_enroll_cli_requires_and_passes_replacement_reason(self):
        with tempfile.TemporaryDirectory() as tmp:
            argv = ["bct-computer", "enroll", "--root", tmp, "--state", str(Path(tmp) / "state"),
                    "--replace", "--reason", "approved maintenance"]
            with patch.object(sys, "argv", argv), patch.object(cli, "IntegrityStore") as store_type:
                store_type.return_value.enroll.return_value = {"files": {"a.txt": "0" * 64}}
                result = cli.main()
        self.assertEqual(result, 0)
        store_type.return_value.enroll.assert_called_once_with(
            approved=True, reason="approved maintenance"
        )

    def test_watchdog_command_constructs_bridge_runs_and_closes(self):
        bridge = MagicMock()
        watchdog = MagicMock()
        watchdog.safe_mode = False
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp) / "state"
            argv = ["bct-computer", "watchdog", "--state-root", str(state), "--scans", "1"]
            with patch.object(sys, "argv", argv), \
                 patch.object(cli.AVAResourceBridge, "for_host", return_value=bridge) as factory, \
                 patch.object(cli, "AVAWatchdog", return_value=watchdog) as watchdog_type:
                result = cli.main()
        self.assertEqual(result, 0)
        factory.assert_called_once_with(state_root=state)
        watchdog_type.assert_called_once()
        watchdog.run.assert_called_once_with(scans=1)
        bridge.close.assert_called_once()

    def test_watchdog_returns_nonzero_when_safe_mode_latches(self):
        bridge = MagicMock()
        watchdog = MagicMock()
        watchdog.safe_mode = True
        with tempfile.TemporaryDirectory() as tmp:
            argv = ["bct-computer", "watchdog", "--state-root", tmp, "--scans", "1"]
            with patch.object(sys, "argv", argv), \
                 patch.object(cli.AVAResourceBridge, "for_host", return_value=bridge), \
                 patch.object(cli, "AVAWatchdog", return_value=watchdog):
                result = cli.main()
        self.assertEqual(result, 2)
        bridge.close.assert_called_once()


if __name__ == "__main__":
    unittest.main()
