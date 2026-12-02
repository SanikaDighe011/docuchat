import threading
import time
from collections import deque

from fastapi import HTTPException


class AttemptLimiter:
    """Allows `limit` recorded attempts per `window` seconds for each key."""

    def __init__(self, limit: int, window: int, message: str):
        self.limit = limit
        self.window = window
        self.message = message
        self._hits = {}
        self._lock = threading.Lock()

    def check(self, key):
        """Raise a 429 error if this key is currently blocked."""
        now = time.monotonic()
        with self._lock:
            q = self._hits.get(key)
            if not q:
                return
            while q and now - q[0] > self.window:
                q.popleft()
            if not q:
                del self._hits[key]
                return
            if len(q) >= self.limit:
                wait = int(self.window - (now - q[0])) + 1
                minutes = max(1, -(-wait // 60))
                raise HTTPException(
                    status_code=429,
                    detail=f"{self.message} Please try again in {minutes} minute(s).",
                    headers={"Retry-After": str(wait)},
                )

    def record(self, key):
        """Remember one attempt."""
        now = time.monotonic()
        with self._lock:
            q = self._hits.setdefault(key, deque())
            q.append(now)
            while len(q) > self.limit:
                q.popleft()

    def reset(self, key):
        with self._lock:
            self._hits.pop(key, None)