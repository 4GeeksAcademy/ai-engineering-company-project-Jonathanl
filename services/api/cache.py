"""Small thread-safe in-process TTL cache for derived API responses."""

from copy import deepcopy
from threading import RLock
from time import monotonic
from typing import Generic, TypeVar


T = TypeVar("T")


class TTLCache(Generic[T]):
    """A bounded-by-expiration cache that returns copies of cached values."""

    def __init__(self, ttl_seconds: float):
        if ttl_seconds <= 0:
            raise ValueError("ttl_seconds must be positive")
        self.ttl_seconds = ttl_seconds
        self._entries: dict[str, tuple[float, T]] = {}
        self._lock = RLock()

    def get(self, key: str) -> T | None:
        now = monotonic()
        with self._lock:
            entry = self._entries.get(key)
            if entry is None:
                return None
            expires_at, value = entry
            if expires_at <= now:
                del self._entries[key]
                return None
            return deepcopy(value)

    def set(self, key: str, value: T) -> None:
        with self._lock:
            self._entries[key] = (monotonic() + self.ttl_seconds, deepcopy(value))

    def invalidate(self, key: str | None = None) -> None:
        with self._lock:
            if key is None:
                self._entries.clear()
            else:
                self._entries.pop(key, None)
