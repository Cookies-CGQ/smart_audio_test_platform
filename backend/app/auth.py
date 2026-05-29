import base64
import hashlib
import hmac
import json
import os
import time
from typing import Any

from fastapi import HTTPException, status

from .config import SECRET_KEY, TOKEN_EXPIRE_HOURS


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _unb64(data: str) -> bytes:
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + padding)


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 120_000)
    return f"pbkdf2_sha256${_b64(salt)}${_b64(digest)}"


def verify_password(password: str, password_hash: str) -> bool:
    try:
        algo, salt_b64, digest_b64 = password_hash.split("$")
        if algo != "pbkdf2_sha256":
            return False
        salt = _unb64(salt_b64)
        expected = _unb64(digest_b64)
        actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 120_000)
        return hmac.compare_digest(actual, expected)
    except Exception:
        return False


def create_token(payload: dict[str, Any]) -> str:
    now = int(time.time())
    body = {**payload, "iat": now, "exp": now + TOKEN_EXPIRE_HOURS * 3600}
    encoded_body = _b64(json.dumps(body, separators=(",", ":")).encode("utf-8"))
    signature = hmac.new(SECRET_KEY.encode("utf-8"), encoded_body.encode("ascii"), hashlib.sha256).digest()
    return f"{encoded_body}.{_b64(signature)}"


def decode_token(token: str) -> dict[str, Any]:
    try:
        encoded_body, encoded_sig = token.split(".", 1)
        expected_sig = hmac.new(SECRET_KEY.encode("utf-8"), encoded_body.encode("ascii"), hashlib.sha256).digest()
        if not hmac.compare_digest(_unb64(encoded_sig), expected_sig):
            raise ValueError("invalid signature")
        payload = json.loads(_unb64(encoded_body).decode("utf-8"))
        if int(payload.get("exp", 0)) < int(time.time()):
            raise ValueError("expired token")
        return payload
    except Exception:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="登录状态已失效")
