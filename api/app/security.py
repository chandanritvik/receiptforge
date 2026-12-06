from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import threading
import time
from collections import defaultdict, deque
from datetime import timedelta
from urllib.parse import urlsplit

from .config import Settings
from .models import Session, User, utcnow

SESSION_COOKIE = "receiptforge_session"

_SCRYPT_N = 2**15
_SCRYPT_R = 8
_SCRYPT_P = 1
_SCRYPT_DKLEN = 64
_SCRYPT_MAXMEM = 64 * 1024 * 1024


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=_SCRYPT_N,
        r=_SCRYPT_R,
        p=_SCRYPT_P,
        dklen=_SCRYPT_DKLEN,
        maxmem=_SCRYPT_MAXMEM,
    )
    return "scrypt${}${}${}${}${}".format(
        _SCRYPT_N,
        _SCRYPT_R,
        _SCRYPT_P,
        base64.b64encode(salt).decode("ascii"),
        base64.b64encode(digest).decode("ascii"),
    )


def verify_password(password: str, encoded: str) -> bool:
    try:
        scheme, n, r, p, salt_b64, digest_b64 = encoded.split("$", 5)
        if scheme != "scrypt":
            return False
        salt = base64.b64decode(salt_b64)
        expected = base64.b64decode(digest_b64)
        actual = hashlib.scrypt(
            password.encode("utf-8"),
            salt=salt,
            n=int(n),
            r=int(r),
            p=int(p),
            dklen=len(expected),
            maxmem=_SCRYPT_MAXMEM,
        )
        return hmac.compare_digest(actual, expected)
    except (ValueError, TypeError):
        return False


def new_session_token() -> str:
    return secrets.token_urlsafe(32)


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_session(db, user: User, settings: Settings) -> str:
    token = new_session_token()
    record = Session(
        user_id=user.id,
        token_hash=token_hash(token),
        expires_at=utcnow() + timedelta(days=settings.session_days),
    )
    db.add(record)
    db.commit()
    return token


def delete_session(db, token: str) -> None:
    record = db.query(Session).filter(Session.token_hash == token_hash(token)).first()
    if record:
        db.delete(record)
        db.commit()


class LoginLimiter:
    """Small in-process failure limiter; deliberately not a distributed service."""

    def __init__(self) -> None:
        self._failures: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def _prune(self, key: str, window: int, now: float) -> deque[float]:
        bucket = self._failures[key]
        cutoff = now - window
        while bucket and bucket[0] < cutoff:
            bucket.popleft()
        if not bucket:
            self._failures.pop(key, None)
        return bucket

    def retry_after(self, key: str, max_failures: int, window: int) -> int:
        now = time.monotonic()
        with self._lock:
            bucket = self._prune(key, window, now)
            if len(bucket) < max_failures:
                return 0
            return max(1, int(window - (now - bucket[0])))

    def register_failure(self, key: str, window: int) -> None:
        now = time.monotonic()
        with self._lock:
            bucket = self._failures[key]
            bucket.append(now)
            self._prune(key, window, now)

    def reset(self, key: str) -> None:
        with self._lock:
            self._failures.pop(key, None)


login_limiter = LoginLimiter()


def origin_is_allowed(origin: str, request_host: str, extra_origins: list[str]) -> bool:
    """Reject cross-site browser mutations while allowing non-browser clients.

    SameSite=Lax already blocks cross-site cookies for POST, but checking Origin
    when the browser supplies one is cheap defence in depth.
    """
    if origin in extra_origins:
        return True
    try:
        parsed = urlsplit(origin)
    except ValueError:
        return False
    if not parsed.scheme or not parsed.netloc:
        return False
    return parsed.netloc == request_host
