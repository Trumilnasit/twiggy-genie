import math
import threading
from collections import defaultdict, deque

from app.clock import get_clock


class RateLimiter:
    """In-memory sliding window: at most `limit` hits per key within `window_seconds`."""

    def __init__(self, limit: int, window_seconds: int = 60, clock=None):
        self.limit = limit
        self.window = window_seconds
        self._clock = clock
        self._hits: dict[str, deque] = defaultdict(deque)
        self._lock = threading.Lock()

    def _now(self) -> float:
        return (self._clock or get_clock()).now().timestamp()

    def _prune(self, key: str, now: float) -> deque:
        hits = self._hits[key]
        while hits and hits[0] <= now - self.window:
            hits.popleft()
        if not hits:
            del self._hits[key]  # keeps memory bounded by active keys
        return hits

    def allow(self, key: str) -> bool:
        with self._lock:
            now = self._now()
            hits = self._prune(key, now)
            if len(hits) >= self.limit:
                return False
            self._hits[key].append(now)  # refused calls are not recorded
            return True

    def retry_after(self, key: str) -> int:
        """Seconds until the next call for `key` would be allowed (0 if allowed now)."""
        with self._lock:
            now = self._now()
            hits = self._prune(key, now)
            if len(hits) < self.limit:
                return 0
            return math.ceil(hits[0] + self.window - now)
