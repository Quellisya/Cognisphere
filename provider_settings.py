"""Online provider settings, independent of workspace files and exports."""
import ctypes
import json
import os
from pathlib import Path
from threading import RLock
from urllib.parse import urlsplit

from fastapi import HTTPException, Request


class Blob(ctypes.Structure):
    _fields_ = [("size", ctypes.c_uint32), ("data", ctypes.c_void_p)]


def protect(data, decrypt=False):
    source = ctypes.create_string_buffer(data)
    blob = Blob(len(data), ctypes.addressof(source))
    result = Blob()
    crypt = ctypes.windll.crypt32
    operation = crypt.CryptUnprotectData if decrypt else crypt.CryptProtectData
    if not operation(ctypes.byref(blob), None, None, None, None, 1, ctypes.byref(result)):
        raise ctypes.WinError()
    try:
        return ctypes.string_at(result.data, result.size)
    finally:
        ctypes.windll.kernel32.LocalFree(ctypes.c_void_p(result.data))


lock = RLock()
persistent = os.name == "nt"
file = Path(os.getenv("COGNISPHERE_HOME", Path.home() / ".cognisphere")) / "provider.dpapi"
temporary = None


def saved():
    if persistent and file.exists():
        return json.loads(protect(file.read_bytes(), True))
    return temporary


def credentials():
    with lock:
        try:
            return saved() or (os.getenv("COGNISPHERE_AI_URL", "https://api.openai.com/v1"),
                               os.getenv("COGNISPHERE_AI_KEY", ""))
        except (OSError, ValueError):
            raise HTTPException(409, "Cannot read provider settings") from None


def update(action, address, key):
    global temporary
    with lock:
        if action == "clear":
            if persistent:
                file.unlink(missing_ok=True)
            temporary = None
        elif action == "save":
            address = address.strip().rstrip("/")
            url = urlsplit(address)
            if (url.scheme != "https" or not url.hostname or url.username is not None
                    or url.port == 0 or any(c in address for c in "?#\\") or
                    any(c.isspace() for c in address) or address.endswith("/chat/completions")
                    or not key or not key.isascii() or not key.isprintable() or " " in key):
                raise ValueError
            if persistent:
                file.parent.mkdir(parents=True, exist_ok=True)
                staging = file.with_suffix(".tmp")
                staging.write_bytes(protect(json.dumps([address, key]).encode()))
                staging.replace(file)
            else:
                temporary = (address, key)
        elif action != "status":
            raise ValueError
        address, secret = credentials()
        return dict(address=address, configured=bool(secret), custom=bool(saved()), persistent=persistent)


async def configure(request: Request):
    # Never include invalid secret input in a validation response.
    try:
        body = await request.json()
        return update(body["action"], body.get("address", ""), body.get("key", "").strip())
    except (ValueError, AttributeError, KeyError, TypeError, OSError):
        raise HTTPException(400, "Invalid or unavailable provider settings") from None
