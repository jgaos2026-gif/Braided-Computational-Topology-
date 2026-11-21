"""Opt-in OS resource containment for AVA-owned child workloads.

This module never changes limits for unrelated processes. Linux requires an
explicit delegated cgroup-v2 directory. Windows uses a Job Object without
KILL_ON_JOB_CLOSE. Prefer launch() so the child is contained before its
application code runs; attach_pid() is a best-effort late attachment.
"""
from __future__ import annotations

import ctypes
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Mapping, Sequence


class ProcessLimitError(RuntimeError):
    """A requested OS workload boundary could not be established."""


def _validate_limits(memory_high_bytes: int, memory_max_bytes: int, pids_max: int) -> None:
    for name, value in (
        ("memory_high_bytes", memory_high_bytes),
        ("memory_max_bytes", memory_max_bytes),
        ("pids_max", pids_max),
    ):
        if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
            raise ValueError(f"{name} must be a positive integer")
    if memory_high_bytes > memory_max_bytes:
        raise ValueError("memory_high_bytes cannot exceed memory_max_bytes")


class LinuxCgroupV2Scope:
    """Memory/pid/cpu limits inside a caller-provided delegated cgroup-v2 root.

    The caller must provision a user-owned delegated cgroup and enable the
    memory and pids controllers there. This class deliberately does not write
    to /sys/fs/cgroup, alter systemd configuration, or request root privileges.
    """

    def __init__(
        self,
        delegated_root: Path,
        name: str,
        *,
        memory_high_bytes: int,
        memory_max_bytes: int,
        pids_max: int = 64,
        cpu_quota_us: int | None = None,
        cpu_period_us: int = 100_000,
    ) -> None:
        if not sys.platform.startswith("linux"):
            raise ProcessLimitError("Linux cgroup-v2 scopes are available only on Linux")
        _validate_limits(memory_high_bytes, memory_max_bytes, pids_max)
        if not re.fullmatch(r"[A-Za-z0-9_.-]{1,64}", name):
            raise ValueError("scope name must be 1-64 safe filename characters")
        if cpu_quota_us is not None and (
            isinstance(cpu_quota_us, bool) or not isinstance(cpu_quota_us, int) or cpu_quota_us <= 0
        ):
            raise ValueError("cpu_quota_us must be a positive integer when supplied")
        if isinstance(cpu_period_us, bool) or not isinstance(cpu_period_us, int) or cpu_period_us <= 0:
            raise ValueError("cpu_period_us must be a positive integer")

        self.root = Path(delegated_root).expanduser().resolve(strict=True)
        if self.root == Path("/") or self.root == Path("/sys/fs/cgroup") or self._is_cgroup_mountpoint(self.root):
            raise ProcessLimitError("refusing a cgroup mount root; supply an explicitly delegated child")
        controllers_file = self.root / "cgroup.controllers"
        subtree_file = self.root / "cgroup.subtree_control"
        if not controllers_file.is_file() or not subtree_file.is_file():
            raise ProcessLimitError("delegated_root is not a cgroup-v2 directory")
        available = set(controllers_file.read_text(encoding="ascii").split())
        enabled = set(subtree_file.read_text(encoding="ascii").replace("+", "").split())
        missing = {"memory", "pids"} - available
        if missing:
            raise ProcessLimitError("delegated cgroup lacks controllers: " + ", ".join(sorted(missing)))
        missing_enabled = {"memory", "pids"} - enabled
        if missing_enabled:
            raise ProcessLimitError(
                "enable delegated controllers before launch: " + ", ".join(sorted(missing_enabled))
            )

        self.path = self.root / name
        try:
            self.path.mkdir(mode=0o700)
        except FileExistsError as exc:
            raise ProcessLimitError(f"cgroup scope already exists: {self.path}") from exc
        child_controllers = self.path / "cgroup.controllers"
        if not child_controllers.is_file():
            self.path.rmdir()
            raise ProcessLimitError("new cgroup did not expose cgroup-v2 controller files")
        child_available = set(child_controllers.read_text(encoding="ascii").split())
        required_child = {"memory", "pids"} | ({"cpu"} if cpu_quota_us is not None else set())
        if not required_child.issubset(child_available):
            self.path.rmdir()
            raise ProcessLimitError("required controllers are not delegated to this scope: " + ", ".join(sorted(required_child - child_available)))

        try:
            self._write_control("memory.high", str(memory_high_bytes))
            self._write_control("memory.max", str(memory_max_bytes))
            self._write_control("pids.max", str(pids_max))
            if cpu_quota_us is not None:
                self._write_control("cpu.max", f"{cpu_quota_us} {cpu_period_us}")
        except Exception:
            try:
                self.path.rmdir()
            except OSError:
                pass
            raise
        self.closed = False

    @staticmethod
    def _is_cgroup_mountpoint(path: Path) -> bool:
        try:
            for line in Path("/proc/self/mountinfo").read_text(encoding="utf-8").splitlines():
                left, right = line.split(" - ", 1)
                fields = right.split()
                if fields and fields[0] == "cgroup2":
                    mountpoint = left.split()[4].replace("\\040", " ")
                    if Path(mountpoint).resolve() == path:
                        return True
        except (OSError, ValueError, IndexError):
            pass
        return False

    def _write_control(self, name: str, value: str) -> None:
        try:
            (self.path / name).write_text(value, encoding="ascii")
        except OSError as exc:
            raise ProcessLimitError(f"cannot configure cgroup control {name}: {exc}") from exc

    def attach_pid(self, pid: int) -> None:
        """Attach an existing PID. Prefer launch() to avoid a pre-attachment race."""
        if self.closed:
            raise ProcessLimitError("scope is closed")
        if isinstance(pid, bool) or not isinstance(pid, int) or pid <= 0:
            raise ValueError("pid must be a positive integer")
        try:
            (self.path / "cgroup.procs").write_text(str(pid), encoding="ascii")
        except OSError as exc:
            raise ProcessLimitError(f"cannot attach pid {pid} to delegated cgroup: {exc}") from exc

    def launch(
        self,
        argv: Sequence[str],
        *,
        env: Mapping[str, str] | None = None,
        cwd: Path | None = None,
        stdout=None,
        stderr=None,
        stdin=None,
    ) -> subprocess.Popen:
        """Enter the cgroup in a tiny shell wrapper, then exec the requested program."""
        if self.closed:
            raise ProcessLimitError("scope is closed")
        if not argv or any(not isinstance(x, str) or not x for x in argv):
            raise ValueError("argv must contain non-empty strings")
        # The shell moves its own PID into cgroup.procs before exec; the target
        # application therefore starts inside the scope, not outside it.
        script = 'printf "%s\\n" "$$" > "$1"; shift; exec "$@"'
        return subprocess.Popen(
            ["/bin/sh", "-c", script, "bct-cgroup-exec", str(self.path / "cgroup.procs"), *argv],
            env=dict(env) if env is not None else None,
            cwd=str(cwd) if cwd is not None else None,
            stdin=stdin,
            stdout=stdout,
            stderr=stderr,
            close_fds=True,
        )

    def populated(self) -> bool:
        events = self.path / "cgroup.events"
        if not events.is_file():
            raise ProcessLimitError("cgroup.events is unavailable")
        values = dict(
            line.split() for line in events.read_text(encoding="ascii").splitlines()
            if len(line.split()) == 2
        )
        return values.get("populated") == "1"

    def cleanup_if_empty(self) -> bool:
        """Remove only an empty scope. Never kills processes to make cleanup succeed."""
        if self.populated():
            return False
        try:
            self.path.rmdir()
            return True
        except OSError:
            return False

    def close(self) -> None:
        # Limits remain active while processes remain in the cgroup.
        self.closed = True


class _JobBasicLimitInformation(ctypes.Structure):
    _fields_ = [
        ("PerProcessUserTimeLimit", ctypes.c_longlong),
        ("PerJobUserTimeLimit", ctypes.c_longlong),
        ("LimitFlags", ctypes.c_ulong),
        ("MinimumWorkingSetSize", ctypes.c_size_t),
        ("MaximumWorkingSetSize", ctypes.c_size_t),
        ("ActiveProcessLimit", ctypes.c_ulong),
        ("Affinity", ctypes.c_size_t),
        ("PriorityClass", ctypes.c_ulong),
        ("SchedulingClass", ctypes.c_ulong),
    ]


class _JobIoCounters(ctypes.Structure):
    _fields_ = [
        ("ReadOperationCount", ctypes.c_ulonglong),
        ("WriteOperationCount", ctypes.c_ulonglong),
        ("OtherOperationCount", ctypes.c_ulonglong),
        ("ReadTransferCount", ctypes.c_ulonglong),
        ("WriteTransferCount", ctypes.c_ulonglong),
        ("OtherTransferCount", ctypes.c_ulonglong),
    ]


class _JobExtendedLimitInformation(ctypes.Structure):
    _fields_ = [
        ("BasicLimitInformation", _JobBasicLimitInformation),
        ("IoInfo", _JobIoCounters),
        ("ProcessMemoryLimit", ctypes.c_size_t),
        ("JobMemoryLimit", ctypes.c_size_t),
        ("PeakProcessMemoryUsed", ctypes.c_size_t),
        ("PeakJobMemoryUsed", ctypes.c_size_t),
    ]


class WindowsJobObject:
    """Windows Job Object applying a commit-memory ceiling to explicitly assigned children.

    The job does not use KILL_ON_JOB_CLOSE. launch() creates the child suspended,
    assigns it to the job, then resumes it so application code cannot run first.
    """

    JOB_OBJECT_EXTENDED_LIMIT_INFORMATION = 9
    JOB_OBJECT_LIMIT_JOB_MEMORY = 0x00002000
    CREATE_SUSPENDED = 0x00000004
    PROCESS_SET_QUOTA = 0x0100
    PROCESS_TERMINATE = 0x0001

    def __init__(self, memory_max_bytes: int, *, name: str | None = None) -> None:
        if os.name != "nt":
            raise ProcessLimitError("Windows Job Objects are available only on Windows")
        if isinstance(memory_max_bytes, bool) or not isinstance(memory_max_bytes, int) or memory_max_bytes <= 0:
            raise ValueError("memory_max_bytes must be a positive integer")
        self._kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        self._kernel32.CreateJobObjectW.restype = ctypes.c_void_p
        self._kernel32.CreateJobObjectW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p]
        handle = self._kernel32.CreateJobObjectW(None, name)
        if not handle:
            raise self._win_error("CreateJobObjectW")
        self._handle = handle

        info = _JobExtendedLimitInformation()
        info.BasicLimitInformation.LimitFlags = self.JOB_OBJECT_LIMIT_JOB_MEMORY
        info.JobMemoryLimit = memory_max_bytes
        ok = self._kernel32.SetInformationJobObject(
            ctypes.c_void_p(self._handle),
            self.JOB_OBJECT_EXTENDED_LIMIT_INFORMATION,
            ctypes.byref(info),
            ctypes.sizeof(info),
        )
        if not ok:
            self.close()
            raise self._win_error("SetInformationJobObject")
        self.closed = False

    @staticmethod
    def _win_error(operation: str) -> ProcessLimitError:
        code = ctypes.get_last_error()
        return ProcessLimitError(f"{operation} failed with Windows error {code}")

    def attach_pid(self, pid: int) -> None:
        if self.closed:
            raise ProcessLimitError("job object is closed")
        if isinstance(pid, bool) or not isinstance(pid, int) or pid <= 0:
            raise ValueError("pid must be a positive integer")
        kernel32 = self._kernel32
        kernel32.OpenProcess.restype = ctypes.c_void_p
        kernel32.OpenProcess.argtypes = [ctypes.c_ulong, ctypes.c_int, ctypes.c_ulong]
        process = kernel32.OpenProcess(self.PROCESS_SET_QUOTA | self.PROCESS_TERMINATE, False, pid)
        if not process:
            raise self._win_error("OpenProcess")
        try:
            if not kernel32.AssignProcessToJobObject(ctypes.c_void_p(self._handle), ctypes.c_void_p(process)):
                raise self._win_error("AssignProcessToJobObject")
        finally:
            kernel32.CloseHandle(ctypes.c_void_p(process))

    def _resume_primary_thread(self, pid: int) -> None:
        # CPython does not expose Popen's primary thread handle on every
        # supported version. The process is still suspended, so enumerate its
        # sole initial thread and resume it only after Job Object assignment.
        class THREADENTRY32(ctypes.Structure):
            _fields_ = [
                ("dwSize", ctypes.c_ulong),
                ("cntUsage", ctypes.c_ulong),
                ("th32ThreadID", ctypes.c_ulong),
                ("th32OwnerProcessID", ctypes.c_ulong),
                ("tpBasePri", ctypes.c_long),
                ("tpDeltaPri", ctypes.c_long),
                ("dwFlags", ctypes.c_ulong),
            ]

        kernel32 = self._kernel32
        kernel32.CreateToolhelp32Snapshot.restype = ctypes.c_void_p
        kernel32.CreateToolhelp32Snapshot.argtypes = [ctypes.c_ulong, ctypes.c_ulong]
        snapshot = kernel32.CreateToolhelp32Snapshot(0x00000004, 0)
        invalid = ctypes.c_void_p(-1).value
        if not snapshot or snapshot == invalid:
            raise self._win_error("CreateToolhelp32Snapshot")
        thread_handle = None
        try:
            entry = THREADENTRY32()
            entry.dwSize = ctypes.sizeof(entry)
            kernel32.Thread32First.argtypes = [ctypes.c_void_p, ctypes.POINTER(THREADENTRY32)]
            kernel32.Thread32Next.argtypes = [ctypes.c_void_p, ctypes.POINTER(THREADENTRY32)]
            kernel32.OpenThread.restype = ctypes.c_void_p
            kernel32.OpenThread.argtypes = [ctypes.c_ulong, ctypes.c_int, ctypes.c_ulong]
            kernel32.ResumeThread.argtypes = [ctypes.c_void_p]
            kernel32.ResumeThread.restype = ctypes.c_ulong

            found = kernel32.Thread32First(ctypes.c_void_p(snapshot), ctypes.byref(entry))
            while found:
                if entry.th32OwnerProcessID == pid:
                    thread_handle = kernel32.OpenThread(0x0002, False, entry.th32ThreadID)
                    if not thread_handle:
                        raise self._win_error("OpenThread")
                    if kernel32.ResumeThread(ctypes.c_void_p(thread_handle)) == 0xFFFFFFFF:
                        raise self._win_error("ResumeThread")
                    return
                found = kernel32.Thread32Next(ctypes.c_void_p(snapshot), ctypes.byref(entry))
            raise ProcessLimitError(f"could not locate suspended primary thread for pid {pid}")
        finally:
            if thread_handle:
                kernel32.CloseHandle(ctypes.c_void_p(thread_handle))
            kernel32.CloseHandle(ctypes.c_void_p(snapshot))

    def launch(self, argv: Sequence[str], **popen_kwargs) -> subprocess.Popen:
        if self.closed:
            raise ProcessLimitError("job object is closed")
        if not argv or any(not isinstance(x, str) or not x for x in argv):
            raise ValueError("argv must contain non-empty strings")
        kwargs = dict(popen_kwargs)
        kwargs["creationflags"] = int(kwargs.get("creationflags", 0)) | self.CREATE_SUSPENDED
        process = subprocess.Popen(list(argv), **kwargs)
        try:
            if not self._kernel32.AssignProcessToJobObject(
                ctypes.c_void_p(self._handle), ctypes.c_void_p(int(process._handle))
            ):
                raise self._win_error("AssignProcessToJobObject")
            self._resume_primary_thread(process.pid)
            return process
        except Exception:
            # The process is still suspended if assignment/resume failed.
            try:
                process.kill()
                process.wait(timeout=5)
            except Exception:
                pass
            raise

    def close(self) -> None:
        if getattr(self, "_handle", None):
            # No KILL_ON_JOB_CLOSE flag is set. Closing our handle does not
            # intentionally terminate the assigned workloads.
            self._kernel32.CloseHandle(ctypes.c_void_p(self._handle))
            self._handle = None
        self.closed = True

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.close()


def create_process_scope(
    *,
    memory_max_bytes: int,
    delegated_cgroup_root: Path | None = None,
    name: str = "ava-workload",
    memory_high_bytes: int | None = None,
    pids_max: int = 64,
    cpu_quota_us: int | None = None,
):
    """Create an opt-in process scope for the current host OS."""
    if os.name == "nt":
        return WindowsJobObject(memory_max_bytes, name=name)
    if sys.platform.startswith("linux"):
        if delegated_cgroup_root is None:
            raise ProcessLimitError("Linux requires an explicitly delegated cgroup-v2 root")
        return LinuxCgroupV2Scope(
            delegated_cgroup_root,
            name,
            memory_high_bytes=memory_high_bytes if memory_high_bytes is not None else memory_max_bytes,
            memory_max_bytes=memory_max_bytes,
            pids_max=pids_max,
            cpu_quota_us=cpu_quota_us,
        )
    raise ProcessLimitError(f"unsupported host platform: {sys.platform}")
