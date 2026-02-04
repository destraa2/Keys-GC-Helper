from __future__ import annotations

import hashlib
import platform
import uuid


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:24].upper()


def _windows_machine_guid() -> str | None:
    try:
        import winreg  # только Windows
        key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Cryptography")
        value, _ = winreg.QueryValueEx(key, "MachineGuid")
        if value and isinstance(value, str):
            return value.strip()
    except Exception:
        return None
    return None


def get_hwid() -> str:
    """
    HWID для лицензии.
    - Windows: MachineGuid (стабильнее, чем platform.release/uuid.getnode)
    - Fallback (кроссплатформенно): system|release|machine|mac
    """
    if platform.system().lower() == "windows":
        guid = _windows_machine_guid()
        if guid:
            return _sha(f"win|{guid}")

    raw = f"{platform.system()}|{platform.release()}|{platform.machine()}|{uuid.getnode()}"
    return _sha(raw)
