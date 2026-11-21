"""Small AVA-facing adapter for governed task admission and bounded memory.

AVA supplies task estimates and calls complete() when work ends. This adapter
does not introspect or control unrelated processes and does not run tasks itself.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from .tier_store import BraidStore
from .governor import BoundedCache, WorkloadGate, recommendations, resource_profile, sample_system


class AVAResourceBridge:
    def __init__(
        self,
        *,
        workload_budget_bytes: int,
        host_reserve_bytes: int,
        cache_budget_bytes: int,
        cache_max_items: int = 128,
        state_root: Path | None = None,
        hot_state_budget_bytes: int = 32 * 1024 * 1024,
        warm_state_budget_bytes: int = 256 * 1024 * 1024,
    ):
        self.gate = WorkloadGate(workload_budget_bytes, reserve_bytes=host_reserve_bytes)
        self.cache = BoundedCache(cache_budget_bytes, max_items=cache_max_items)
        self.state_store = (
            BraidStore(state_root, hot_max_bytes=hot_state_budget_bytes, warm_max_bytes=warm_state_budget_bytes)
            if state_root is not None else None
        )

    @classmethod
    def for_host(cls, *, state_root: Path, cache_max_items: int = 128) -> "AVAResourceBridge":
        sample = sample_system()
        profile = resource_profile(sample)
        bridge = cls(
            workload_budget_bytes=profile["workload_budget_bytes"],
            host_reserve_bytes=profile["host_reserve_bytes"],
            cache_budget_bytes=profile["cache_budget_bytes"],
            cache_max_items=cache_max_items,
            state_root=state_root,
            hot_state_budget_bytes=profile["hot_state_budget_bytes"],
            warm_state_budget_bytes=profile["warm_state_budget_bytes"],
        )
        bridge.profile = profile
        return bridge

    def assess(self) -> dict[str, Any]:
        sample = sample_system()
        return {"sample": sample, "recommendations": recommendations(sample)}

    def request_capacity(self, task_id: str, estimated_peak_bytes: int) -> dict[str, Any]:
        sample = sample_system()
        available = sample["memory"].get("available_bytes")
        decision = self.gate.admit(task_id, estimated_peak_bytes, available)
        return {
            **decision,
            "sampled_at": sample["timestamp_utc"],
            "available_bytes_at_admission": available,
            "policy": "AVA-managed workload admission only; no OS process control",
        }

    def complete(self, task_id: str) -> int:
        return self.gate.release(task_id)

    def cache_get(self, key: str) -> Any | None:
        return self.cache.get(key)

    def cache_put(self, key: str, value: Any, estimated_size_bytes: int) -> list[str]:
        """Store reconstructible data only. Returned keys were evicted or rejected."""
        return self.cache.put(key, value, estimated_size_bytes)

    def put_memory(self, key: str, value: Any) -> dict[str, Any]:
        if self.state_store is None:
            raise RuntimeError("state_root was not configured for this AVA bridge")
        return self.state_store.put(key, value)

    def get_memory(self, key: str) -> Any:
        if self.state_store is None:
            raise RuntimeError("state_root was not configured for this AVA bridge")
        return self.state_store.get(key)

    def delete_memory(self, key: str) -> bool:
        if self.state_store is None:
            raise RuntimeError("state_root was not configured for this AVA bridge")
        return self.state_store.delete(key)

    def braid_status(self) -> dict[str, Any]:
        if self.state_store is None:
            raise RuntimeError("state_root was not configured for this AVA bridge")
        return self.state_store.status()

    def close(self) -> None:
        if self.state_store is not None:
            self.state_store.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.close()

    def pressure_response(self) -> dict[str, Any]:
        sample = sample_system()
        items = recommendations(sample)
        critical = any(x["level"] == "critical" for x in items)
        warning = any(x["level"] == "warning" for x in items)
        evicted = self.cache.clear() if critical else []
        braid_evicted = self.state_store.hot.clear() if critical and self.state_store is not None else []
        return {
            "sample": sample,
            "recommendations": items,
            "optional_work_allowed": not (critical or warning),
            "cache_released": critical,
            "cache_evicted_keys": evicted,
            "braid_hot_cache_released": bool(braid_evicted),
            "braid_hot_evicted_keys": braid_evicted,
            "note": "Only reconstructible caches owned by this AVA bridge are released; COLD state and unrelated processes are untouched.",
        }
