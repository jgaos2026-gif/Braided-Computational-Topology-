"""Cross-platform, low-overhead resource observation and AVA workload admission.

This module is deliberately user-mode and observe/recommend-only at the OS level.
It never kills, trims, reprioritizes, or modifies unrelated processes.
"""
from __future__ import annotations

import ctypes
import json
import math
import os
import platform
import time
import threading
from collections import OrderedDict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

_CPU_LOCK = threading.Lock()
_LAST_CPU: dict[str, tuple[int, int]] = {}


def _busy_percent(name: str, idle: int, total: int) -> float | None:
    with _CPU_LOCK:
        previous = _LAST_CPU.get(name)
        _LAST_CPU[name] = (idle, total)
    if previous is None:
        return None
    idle_delta, total_delta = idle - previous[0], total - previous[1]
    if total_delta <= 0:
        return None
    return round(max(0.0, min(100.0, 100.0 * (total_delta - idle_delta) / total_delta)), 2)


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _linux_memory() -> dict[str, int | None]:
    values: dict[str, int] = {}
    try:
        for line in Path("/proc/meminfo").read_text(encoding="ascii").splitlines():
            key, raw = line.split(":", 1)
            parts = raw.strip().split()
            if parts:
                values[key] = int(parts[0]) * (1024 if len(parts) > 1 and parts[1] == "kB" else 1)
    except (OSError, ValueError):
        pass
    total = values.get("MemTotal")
    available = values.get("MemAvailable", values.get("MemFree"))
    commit_limit = values.get("CommitLimit")
    committed = values.get("Committed_AS")
    vm = {}
    try:
        for line in Path("/proc/vmstat").read_text(encoding="ascii").splitlines():
            parts = line.split()
            if len(parts) == 2 and parts[0] in ("pgfault", "pgmajfault", "pswpin", "pswpout"):
                vm[parts[0]] = int(parts[1])
    except (OSError, ValueError):
        pass
    return {
        "total_bytes": total,
        "available_bytes": available,
        "used_bytes": max(0, total - available) if total is not None and available is not None else None,
        "commit_limit_bytes": commit_limit,
        "committed_bytes": committed,
        "page_faults": vm.get("pgfault"),
        "major_page_faults": vm.get("pgmajfault"),
        "swap_in_pages": vm.get("pswpin"),
        "swap_out_pages": vm.get("pswpout"),
    }


def _windows_memory() -> dict[str, int | None]:
    class MEMORYSTATUSEX(ctypes.Structure):
        _fields_ = [
            ("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
            ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
            ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
            ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
            ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
        ]
    status = MEMORYSTATUSEX()
    status.dwLength = ctypes.sizeof(status)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
        raise OSError("GlobalMemoryStatusEx failed")
    committed = status.ullTotalPageFile - status.ullAvailPageFile
    page_faults = None
    class PERFORMANCE_INFORMATION(ctypes.Structure):
        _fields_ = [
            ("cb", ctypes.c_ulong), ("CommitTotal", ctypes.c_size_t),
            ("CommitLimit", ctypes.c_size_t), ("CommitPeak", ctypes.c_size_t),
            ("PhysicalTotal", ctypes.c_size_t), ("PhysicalAvailable", ctypes.c_size_t),
            ("SystemCache", ctypes.c_size_t), ("KernelTotal", ctypes.c_size_t),
            ("KernelPaged", ctypes.c_size_t), ("KernelNonpaged", ctypes.c_size_t),
            ("PageSize", ctypes.c_size_t), ("HandleCount", ctypes.c_ulong),
            ("ProcessCount", ctypes.c_ulong), ("ThreadCount", ctypes.c_ulong),
            ("PageFaultCount", ctypes.c_ulong),
        ]
    perf = PERFORMANCE_INFORMATION()
    perf.cb = ctypes.sizeof(perf)
    try:
        if ctypes.windll.psapi.GetPerformanceInfo(ctypes.byref(perf), perf.cb):
            page_faults = int(perf.PageFaultCount)
    except (AttributeError, OSError):
        pass
    return {
        "total_bytes": int(status.ullTotalPhys),
        "available_bytes": int(status.ullAvailPhys),
        "used_bytes": int(status.ullTotalPhys - status.ullAvailPhys),
        "commit_limit_bytes": int(status.ullTotalPageFile),
        "committed_bytes": int(committed),
        "page_faults": page_faults,
        "major_page_faults": None,
        "swap_in_pages": None,
        "swap_out_pages": None,
    }


def _windows_cpu() -> dict[str, Any]:
    class FILETIME(ctypes.Structure):
        _fields_ = [("low", ctypes.c_ulong), ("high", ctypes.c_ulong)]
    idle, kernel, user = FILETIME(), FILETIME(), FILETIME()
    if not ctypes.windll.kernel32.GetSystemTimes(ctypes.byref(idle), ctypes.byref(kernel), ctypes.byref(user)):
        return {"busy_percent": None, "source": "GetSystemTimes unavailable"}
    idle_value = (idle.high << 32) | idle.low
    kernel_value = (kernel.high << 32) | kernel.low
    user_value = (user.high << 32) | user.low
    total_value = kernel_value + user_value
    return {"busy_percent": _busy_percent("Windows", idle_value, total_value), "source": "GetSystemTimes"}


def _linux_cpu() -> dict[str, Any]:
    try:
        first = Path("/proc/stat").read_text(encoding="ascii").splitlines()[0].split()
        nums = [int(x) for x in first[1:]]
        # Linux guest and guest_nice counters are already included in user/nice.
        # Sum the first eight fields only to avoid double-counting guest time.
        total = sum(nums[:8])
        idle = nums[3] + (nums[4] if len(nums) > 4 else 0)
        return {"load_average_1m_5m_15m": list(os.getloadavg()), "busy_ticks": total - idle, "total_ticks": total, "busy_percent": _busy_percent("Linux", idle, total)}
    except (OSError, ValueError, IndexError):
        return {"load_average_1m_5m_15m": None, "busy_ticks": None, "total_ticks": None, "busy_percent": None}


def _linux_disk() -> dict[str, Any]:
    # Kernel counters only. They are cumulative and are not misrepresented as latency.
    try:
        rows = Path("/proc/diskstats").read_text(encoding="ascii").splitlines()
        devices = []
        for row in rows:
            p = row.split()
            if len(p) >= 14:
                devices.append({
                    "device": p[2], "reads_completed": int(p[3]),
                    "sectors_read": int(p[5]), "writes_completed": int(p[7]),
                    "sectors_written": int(p[9]), "io_in_progress": int(p[11]),
                })
        return {"source": "/proc/diskstats", "devices": devices[:32]}
    except (OSError, ValueError):
        return {"source": "/proc/diskstats", "devices": None}


def sample_system() -> dict[str, Any]:
    """Return one bounded system sample using OS-native read-only interfaces."""
    system = platform.system()
    if system == "Windows":
        memory = _windows_memory()
        cpu = _windows_cpu()
        disk = {"note": "Windows disk latency counters are not yet enabled"}
    elif system == "Linux":
        memory, cpu, disk = _linux_memory(), _linux_cpu(), _linux_disk()
    else:
        raise NotImplementedError("BCT Resource Governor currently supports Windows and Linux")
    total = memory.get("total_bytes")
    available = memory.get("available_bytes")
    memory["available_ratio"] = (available / total) if total and available is not None else None
    return {
        "schema": 1, "timestamp_utc": _utc_now(), "monotonic_ns": time.monotonic_ns(),
        "platform": {"system": system, "release": platform.release(), "machine": platform.machine()},
        "memory": memory, "cpu": cpu, "disk": disk,
        "observer": {"mode": "read-only", "external_process_control": False},
    }


def resource_profile(sample: dict[str, Any]) -> dict[str, Any]:
    """Conservative starting budgets based on physical RAM; operator may tune them."""
    total = sample.get("memory", {}).get("total_bytes")
    if isinstance(total, bool) or not isinstance(total, int) or total <= 0:
        return {
            "profile": "unknown-conservative", "workload_budget_bytes": 128 * 1024 * 1024,
            "host_reserve_bytes": 1024 * 1024 * 1024, "cache_budget_bytes": 32 * 1024 * 1024,
            "hot_state_budget_bytes": 8 * 1024 * 1024, "warm_state_budget_bytes": 64 * 1024 * 1024,
            "basis": "telemetry unavailable; conservative fixed limits",
        }
    gib = 1024 ** 3
    if total <= 6 * gib:
        name, workload, reserve, cache, hot, warm = "low-memory-4gb", 256, 1536, 32, 16, 128
    elif total <= 10 * gib:
        name, workload, reserve, cache, hot, warm = "balanced-8gb", 512, 2048, 128, 32, 256
    elif total <= 20 * gib:
        name, workload, reserve, cache, hot, warm = "balanced-16gb", 1024, 4096, 256, 64, 512
    else:
        name, workload, reserve, cache, hot, warm = "high-memory", 2048, 6144, 512, 128, 1024
    return {
        "profile": name, "workload_budget_bytes": workload * 1024 * 1024,
        "host_reserve_bytes": reserve * 1024 * 1024, "cache_budget_bytes": cache * 1024 * 1024,
        "hot_state_budget_bytes": hot * 1024 * 1024, "warm_state_budget_bytes": warm * 1024 * 1024,
        "basis": f"detected {total} physical bytes; starting policy only, not a measured optimum",
    }


def recommendations(sample: dict[str, Any], *, reserve_ratio: float = 0.20) -> list[dict[str, str]]:
    """Explain pressure and safe AVA-side responses; this function changes nothing."""
    if not 0.05 <= reserve_ratio <= 0.50:
        raise ValueError("reserve_ratio must be between 0.05 and 0.50")
    memory = sample.get("memory", {}) if isinstance(sample, dict) else {}
    if not isinstance(memory, dict):
        memory = {}
    ratio = memory.get("available_ratio")
    out: list[dict[str, str]] = []
    if (isinstance(ratio, bool) or not isinstance(ratio, (int, float))
            or not math.isfinite(ratio) or not 0 <= ratio <= 1):
        out.append({"level": "unknown", "code": "MEMORY_TELEMETRY_UNAVAILABLE", "action": "Keep the governor observe-only; telemetry is missing or outside valid bounds."})
    elif ratio < 0.08:
        out.append({"level": "critical", "code": "LOW_AVAILABLE_MEMORY", "action": "AVA should stop admitting optional work, pause background indexing, and release only reconstructible AVA-owned caches."})
    elif ratio < reserve_ratio:
        out.append({"level": "warning", "code": "MEMORY_RESERVE_LOW", "action": "AVA should defer noncritical work and reduce its own bounded caches."})
    committed = memory.get("committed_bytes")
    limit = memory.get("commit_limit_bytes")
    if (isinstance(committed, (int, float)) and not isinstance(committed, bool)
            and isinstance(limit, (int, float)) and not isinstance(limit, bool)
            and math.isfinite(committed) and math.isfinite(limit) and committed >= 0 and limit > 0):
        commit_ratio = committed / limit
        if commit_ratio >= 0.90:
            out.append({"level": "critical", "code": "COMMIT_LIMIT_NEAR", "action": "Do not start additional memory-heavy AVA jobs; investigate commit consumers and preserve OS headroom."})
        elif commit_ratio >= 0.80:
            out.append({"level": "warning", "code": "COMMIT_PRESSURE", "action": "Queue optional AVA jobs until commit headroom recovers."})
    if not out:
        out.append({"level": "normal", "code": "WITHIN_POLICY", "action": "Continue bounded AVA workloads; keep observing."})
    return out


class WorkloadGate:
    """In-process admission budget for AVA/BCT-owned tasks, not an OS memory limit."""
    def __init__(self, budget_bytes: int, *, reserve_bytes: int = 0):
        if (isinstance(budget_bytes, bool) or not isinstance(budget_bytes, int)
                or isinstance(reserve_bytes, bool) or not isinstance(reserve_bytes, int)
                or budget_bytes <= 0 or reserve_bytes < 0):
            raise ValueError("workload and reserve budgets must be non-negative integer bytes")
        self.budget_bytes = int(budget_bytes)
        self.reserve_bytes = int(reserve_bytes)
        self._active: dict[str, int] = {}
        self._lock = threading.RLock()

    @property
    def reserved_bytes(self) -> int:
        with self._lock:
            return sum(self._active.values())

    def admit(self, task_id: str, requested_bytes: int, available_bytes: int | None) -> dict[str, Any]:
        if (not isinstance(task_id, str) or not task_id
                or isinstance(requested_bytes, bool) or not isinstance(requested_bytes, int)
                or requested_bytes <= 0):
            raise ValueError("task_id and positive integer requested_bytes are required")
        if available_bytes is None:
            return {"admitted": False, "reason": "telemetry_unavailable", "task_id": task_id}
        if isinstance(available_bytes, bool) or not isinstance(available_bytes, int) or available_bytes < 0:
            return {"admitted": False, "reason": "invalid_telemetry", "task_id": task_id}
        with self._lock:
            if task_id in self._active:
                raise ValueError("task already admitted")
            reserved = sum(self._active.values())
            host_cap = min(self.budget_bytes, max(0, int(available_bytes) - self.reserve_bytes))
            # Conservative reservation: count admitted estimates until AVA calls release(),
            # even if the OS has not yet reflected a task's allocation in available RAM.
            if reserved + requested_bytes > host_cap:
                return {"admitted": False, "reason": "budget_or_host_headroom", "task_id": task_id, "reserved_bytes": reserved, "requested_bytes": requested_bytes, "effective_cap_bytes": host_cap}
            self._active[task_id] = int(requested_bytes)
            return {"admitted": True, "reason": "within_budget", "task_id": task_id, "reserved_bytes": reserved + requested_bytes, "effective_cap_bytes": host_cap}

    def release(self, task_id: str) -> int:
        with self._lock:
            try:
                return self._active.pop(task_id)
            except KeyError as exc:
                raise KeyError("task is not admitted: " + task_id) from exc


class BoundedCache:
    """Byte- and item-bounded LRU for reconstructible AVA data only."""
    def __init__(self, max_bytes: int, max_items: int = 256):
        if (isinstance(max_bytes, bool) or not isinstance(max_bytes, int)
                or isinstance(max_items, bool) or not isinstance(max_items, int)
                or max_bytes <= 0 or max_items <= 0):
            raise ValueError("cache limits must be positive integer values")
        self.max_bytes, self.max_items = int(max_bytes), int(max_items)
        self._items: OrderedDict[str, tuple[Any, int]] = OrderedDict()
        self.bytes = 0
        self._lock = threading.RLock()

    def get(self, key: str) -> Any | None:
        with self._lock:
            item = self._items.get(key)
            if item is None:
                return None
            self._items.move_to_end(key)
            return item[0]

    def put(self, key: str, value: Any, size_bytes: int) -> list[str]:
        if (not isinstance(key, str) or not key
                or isinstance(size_bytes, bool) or not isinstance(size_bytes, int)
                or size_bytes < 0):
            raise ValueError("cache key and non-negative integer size are required")
        with self._lock:
            old = self._items.pop(key, None)
            if size_bytes > self.max_bytes:
                if old:
                    self.bytes -= old[1]
                return [key]
            if old:
                self.bytes -= old[1]
            evicted: list[str] = []
            while self._items and (self.bytes + size_bytes > self.max_bytes or len(self._items) >= self.max_items):
                victim, (_, nbytes) = self._items.popitem(last=False)
                self.bytes -= nbytes
                evicted.append(victim)
            self._items[key] = (value, int(size_bytes))
            self.bytes += int(size_bytes)
            return evicted

    @property
    def item_count(self) -> int:
        with self._lock:
            return len(self._items)

    @property
    def byte_count(self) -> int:
        with self._lock:
            return self.bytes

    def delete(self, key: str) -> bool:
        with self._lock:
            item = self._items.pop(key, None)
            if item is None:
                return False
            self.bytes -= item[1]
            return True

    def clear(self) -> list[str]:
        with self._lock:
            released = list(self._items.keys())
            self._items.clear()
            self.bytes = 0
            return released
