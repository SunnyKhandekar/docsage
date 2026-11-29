import time
import logging
from collections import deque

logger = logging.getLogger(__name__)


class SlidingWindowRateLimiter:
    """Guarantees no more than `limit` calls occur within any `window_seconds`."""

    def __init__(self, limit: int, window_seconds: float = 60.0):
        self.limit = limit
        self.window_seconds = window_seconds
        self._call_times: deque = deque()

    def wait_if_needed(self) -> None:
        """
        Block (sleep) if calling now would exceed the rate limit.
        Call this immediately before making the rate-limited request.
        """
        now = time.monotonic()

        # Drop timestamps that have aged out of the window.
        while self._call_times and now - self._call_times[0] > self.window_seconds:
            self._call_times.popleft()

        if len(self._call_times) >= self.limit:
            # We're at the limit. Sleep until the oldest call ages out.
            oldest = self._call_times[0]
            sleep_for = self.window_seconds - (now - oldest) + 0.05  # small buffer
            if sleep_for > 0:
                logger.info(
                    f"  Rate limit reached ({self.limit}/{self.window_seconds:.0f}s) — "
                    f"waiting {sleep_for:.1f}s before next call"
                )
                time.sleep(sleep_for)
            now = time.monotonic()
            while self._call_times and now - self._call_times[0] > self.window_seconds:
                self._call_times.popleft()

        self._call_times.append(time.monotonic())