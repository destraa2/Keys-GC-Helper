from __future__ import annotations

import base64
import json
from dataclasses import dataclass
from typing import Any, Dict, Optional

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

# ВСТАВЬ СЮДА public key (base64) из бота
# Публичный ключ безопасно хранить в приложении.
PUBLIC_KEY_B64 = "qiUmunlt3Gwi2NkYaOtrK9Quj+6FyRtA5f3DcGYLLuA="


@dataclass
class LicenseState:
    is_activated: bool = False
    token: str = ""

def _b64url_decode(s: str) -> bytes:
    s = (s or "").strip()
    padding = "=" * (-len(s) % 4)
    return base64.urlsafe_b64decode(s + padding)

def _load_pubkey() -> Ed25519PublicKey:
    if not PUBLIC_KEY_B64 or "PASTE_PUBLIC_KEY" in PUBLIC_KEY_B64:
        raise ValueError("PUBLIC_KEY_B64 is not configured")
    pub_bytes = base64.b64decode(PUBLIC_KEY_B64)
    return Ed25519PublicKey.from_public_bytes(pub_bytes)

def parse_token(token: str) -> Optional[Dict[str, Any]]:
    """Return payload dict if token is well-formed and signature is valid, else None."""
    token = (token or "").strip()
    if "." not in token:
        return None
    payload_b64, sig_b64 = token.split(".", 1)
    try:
        payload = _b64url_decode(payload_b64)
        sig = _b64url_decode(sig_b64)
        pub = _load_pubkey()
        pub.verify(sig, payload)
        data = json.loads(payload.decode("utf-8"))
        if not isinstance(data, dict):
            return None
        return data
    except Exception:
        return None

def validate_token(token: str, hwid: str) -> bool:
    data = parse_token(token)
    if not data:
        return False
    return str(data.get("hwid", "")).upper() == str(hwid).upper()

# Backwards-compatible alias for old UI code
def validate_key(key_or_token: str, hwid: str) -> bool:
    return validate_token(key_or_token, hwid)
if __name__ == "__main__":
    print("PUBLIC_KEY_B64 =", PUBLIC_KEY_B64)
