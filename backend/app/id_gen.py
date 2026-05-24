import secrets
import string

_ALPHABET = string.ascii_uppercase + string.digits
_ID_LEN = 5


def generate_short_id(prefix: str) -> str:
    """Generate a short prefixed ID like 'npc_7K2F9'."""
    suffix = "".join(secrets.choice(_ALPHABET) for _ in range(_ID_LEN))
    return f"{prefix}_{suffix}"
