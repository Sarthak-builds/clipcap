"""Signed links, per-IP rate limit and upload sniffing (architecture §8). No web framework here."""

import hashlib
import hmac
import time
from collections import defaultdict, deque
from collections.abc import Callable

ALLOWED_EXTENSIONS = frozenset({".mp4", ".mov"})
# ISO base media files (mp4, mov) carry "ftyp" at byte offset 4.
_FTYP = b"ftyp"


def _mac(secret: str, project_id: str, fmt: str, expires: int) -> str:
    msg = f"{project_id}:{fmt}:{expires}".encode()
    return hmac.new(secret.encode(), msg, hashlib.sha256).hexdigest()


def sign(secret: str, project_id: str, fmt: str, expires: int) -> str:
    return _mac(secret, project_id, fmt, expires)


def verify(secret: str, project_id: str, fmt: str, expires: int, sig: str, now: float) -> bool:
    if now > expires:
        return False
    # compare_digest runs in constant time, so timing leaks nothing about the signature.
    return hmac.compare_digest(_mac(secret, project_id, fmt, expires), sig)


def sniff_video(ext: str, head: bytes) -> bool:
    """Extension AND magic bytes must both match. The client file name is never trusted."""
    return ext.lower() in ALLOWED_EXTENSIONS and head[4:8] == _FTYP


class RateLimiter:
    """Sliding-window counter per key. In-memory: one API process (documented limit)."""

    def __init__(
        self, limit: int, window_s: float = 60.0, clock: Callable[[], float] = time.monotonic
    ) -> None:
        self._limit = limit
        self._window = window_s
        self._clock = clock
        self._hits: defaultdict[str, deque[float]] = defaultdict(deque)

    def allow(self, key: str) -> bool:
        now = self._clock()
        hits = self._hits[key]
        while hits and hits[0] <= now - self._window:
            hits.popleft()
        if len(hits) >= self._limit:
            return False
        hits.append(now)
        return True
