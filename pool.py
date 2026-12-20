"""Reusable lightweight object pools for high-churn gameplay entities."""

from __future__ import annotations

from typing import Generic, TypeVar

T = TypeVar("T")


class ObjectPool(Generic[T]):
    """Simple free-list pool that avoids per-frame allocations in frantic combat."""

    def __init__(self, max_size: int = 512) -> None:
        self.max_size = max_size
        self._free: list[T] = []
        self.reused_count = 0
        self.alloc_count = 0

    def acquire(self) -> T | None:
        """Returns a recycled instance if available, otherwise None."""
        if self._free:
            self.reused_count += 1
            return self._free.pop()
        self.alloc_count += 1
        return None

    def release(self, obj: T) -> None:
        """Returns a dead instance to the pool up to max_size."""
        if len(self._free) < self.max_size:
            self._free.append(obj)

    def clear(self) -> None:
        self._free.clear()
