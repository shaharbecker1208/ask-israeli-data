"""A site-wide limit on LLM questions.

The per-visitor quota (MAX_QUESTIONS_PER_SESSION) resets whenever someone reloads
the page, so on its own it does not protect the API key's quota. This limiter is
shared by every visitor of the running server: at most `limit` questions in any
`window` seconds.
"""

import threading
import time
from collections import deque


class SlidingWindowLimiter:
    def __init__(self, limit: int, window: float, clock=time.monotonic):
        self.limit = limit
        self.window = window
        self._clock = clock
        self._hits: deque[float] = deque()
        self._lock = threading.Lock()  # Streamlit serves visitors from several threads

    def try_acquire(self) -> bool:
        """Count one question and return True, or return False if the limit is reached."""
        with self._lock:
            now = self._clock()
            while self._hits and now - self._hits[0] >= self.window:
                self._hits.popleft()
            if len(self._hits) >= self.limit:
                return False
            self._hits.append(now)
            return True
