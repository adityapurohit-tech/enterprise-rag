import hmac
import logging
import os

logger = logging.getLogger(__name__)


def _load_keys() -> dict:
    """
    Keys come from the environment (.env locally), never from source code or the frontend.
    Format: API_KEYS="key1:tier1,key2:tier2"
    """
    raw = os.getenv("API_KEYS")
    if not raw:
        # Local development only - a real deployment must set API_KEYS.
        logger.warning("API_KEYS not set - using local demo key. Do not run like this in production.")
        raw = "demo-key-123:demo"
    return dict(pair.strip().split(":", 1) for pair in raw.split(",") if ":" in pair)


VALID_API_KEYS = _load_keys()


def tier_for_key(api_key: str) -> str | None:
    """Returns the key's access tier, or None if invalid."""
    # Constant-time comparison so response timing can't leak key prefixes.
    for key, tier in VALID_API_KEYS.items():
        if hmac.compare_digest(api_key.encode(), key.encode()):
            return tier
    return None
