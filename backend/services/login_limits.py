import hmac
from threading import Lock
from time import monotonic

from fastapi import HTTPException, Request

from backend.core.config import get_settings
from shared.bridge import peer_signature

settings = get_settings()
lock = Lock()
attempts: dict[str, list[float]] = {}
next_cleanup = 0.0


def client_ip(request: Request) -> str:
    peer = request.headers.get("x-jt-peer", "")
    if peer and hmac.compare_digest(
        peer_signature(peer).encode(), request.headers.get("x-jt-signature", "").encode()
    ):
        return peer
    return request.client.host if request.client else "unknown"


def reserve(identifier: str, peer: str) -> tuple[str, str, float]:
    global next_cleanup
    account = "user:" + identifier.casefold()
    address = "ip:" + peer
    with lock:
        now = monotonic()
        cutoff = now - settings.login_window_seconds
        if now >= next_cleanup:
            for key in list(attempts):
                if not attempts[key] or attempts[key][-1] <= cutoff:
                    del attempts[key]
            next_cleanup = now + 30
        for key, limit in (
            (address, settings.login_ip_limit),
            (account, settings.login_account_limit),
        ):
            recent = [t for t in attempts.get(key, []) if t > cutoff]
            if len(recent) >= limit:
                raise HTTPException(
                    429,
                    "Too many login attempts",
                    headers={"Retry-After": str(settings.login_window_seconds)},
                )
            attempts[key] = recent
        for key in (address, account):
            attempts[key].append(now)
        return account, address, now


def release(account: str, address: str, stamp: float) -> None:
    with lock:
        for key in (account, address):
            if stamp in attempts.get(key, []):
                attempts[key].remove(stamp)
