import hmac

from backend.core.config import get_settings


def peer_signature(peer: str) -> str:
    return hmac.digest(
        get_settings().secret_key.get_secret_value().encode(),
        f"jobtracker-peer:{peer}".encode(),
        "sha256",
    ).hex()
