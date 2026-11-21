import os
import sys
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from bct_computer.process_limits import (
    LinuxCgroupV2Scope,
    ProcessLimitError,
    WindowsJobObject,
    _validate_limits,
    create_process_scope,
)


class TestLimitValidation(unittest.TestCase):
    def test_rejects_zero_and_negative_limits(self):
        for values in ((0, 10, 1), (1, 0, 1), (1, 10, 0), (-1, 10, 1)):
            with self.subTest(values=values), self.assertRaises(ValueError):
                _validate_limits(*values)

    def test_rejects_high_above_hard_limit(self):
        with self.assertRaises(ValueError):
            _validate_limits(2048, 1024, 10)

    def test_rejects_boolean_limits(self):
        with self.assertRaises(ValueError):
            _validate_limits(True, 1024, 10)

    def test_linux_requires_explicit_delegated_root(self):
        with patch("bct_computer.process_limits.os.name", "posix"), patch(
            "bct_computer.process_limits.sys.platform", "linux"
        ):
            with self.assertRaises(ProcessLimitError):
                create_process_scope(memory_max_bytes=1024 * 1024)

    def test_linux_default_memory_high_is_eighty_percent(self):
        with patch("bct_computer.process_limits.os.name", "posix"), patch(
            "bct_computer.process_limits.sys.platform", "linux"
        ), patch("bct_computer.process_limits.LinuxCgroupV2Scope") as scope:
            create_process_scope(
                memory_max_bytes=1000,
                delegated_cgroup_root=Path("/delegated"),
            )
        self.assertEqual(scope.call_args.kwargs["memory_high_bytes"], 800)

    def test_unsupported_platform_fails_closed(self):
        with patch("bct_computer.process_limits.os.name", "posix"), patch(
            "bct_computer.process_limits.sys.platform", "darwin"
        ):
            with self.assertRaises(ProcessLimitError):
                create_process_scope(memory_max_bytes=1024 * 1024)


@unittest.skipUnless(sys.platform.startswith("linux"), "Linux cgroup-v2 only")
class TestLinuxCgroupV2(unittest.TestCase):
    def test_rejects_non_cgroup_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ProcessLimitError):
                LinuxCgroupV2Scope(
                    Path(tmp), "test-scope",
                    memory_high_bytes=64 * 1024 * 1024,
                    memory_max_bytes=128 * 1024 * 1024,
                )

    def test_rejects_system_cgroup_root(self):
        with self.assertRaises(ProcessLimitError):
            LinuxCgroupV2Scope(
                Path("/sys/fs/cgroup"), "test-scope",
                memory_high_bytes=64 * 1024 * 1024,
                memory_max_bytes=128 * 1024 * 1024,
            )


@unittest.skipUnless(os.name == "nt", "Windows Job Objects only")
class TestWindowsJobObject(unittest.TestCase):
    def test_creates_and_closes_job_without_kill_on_close(self):
        job = WindowsJobObject(512 * 1024 * 1024)
        self.assertFalse(job.closed)
        job.close()
        self.assertTrue(job.closed)

    def test_launches_child_suspended_then_inside_job(self):
        job = WindowsJobObject(512 * 1024 * 1024)
        try:
            child = job.launch(
                [sys.executable, "-c", "print('contained')"],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
            stdout, stderr = child.communicate(timeout=15)
            self.assertEqual(child.returncode, 0, stderr)
            self.assertIn("contained", stdout)
        finally:
            job.close()


if __name__ == "__main__":
    unittest.main()
