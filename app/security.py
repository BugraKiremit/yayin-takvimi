"""Editör parolası denetimi ve giriş denemesi sınırı."""

from __future__ import annotations

import hmac
import time
from collections import defaultdict, deque


def same_secret(given: str, expected: str) -> bool:
    """Karşılaştırma süresi, kaç karakterin tuttuğunu ele vermez."""
    return hmac.compare_digest(given.encode(), expected.encode())


class LoginThrottle:
    """Aynı anahtar için pencere süresinde en fazla `limit` hatalı denemeye izin verir."""

    def __init__(self, limit: int = 5, window_seconds: int = 60) -> None:
        self.limit = limit
        self.window = window_seconds
        self._failures: dict[str, deque[float]] = defaultdict(deque)

    def blocked(self, key: str, now: float | None = None) -> bool:
        now = time.monotonic() if now is None else now
        attempts = self._failures[key]
        while attempts and now - attempts[0] > self.window:
            attempts.popleft()
        return len(attempts) >= self.limit

    def fail(self, key: str, now: float | None = None) -> None:
        self._failures[key].append(time.monotonic() if now is None else now)

    def reset(self, key: str) -> None:
        self._failures.pop(key, None)
