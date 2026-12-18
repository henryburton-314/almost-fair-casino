import base64
import hashlib
import hmac
import json
import secrets
import time

from app.errors import GameError


def hash_password(password: str, *, iterations: int, salt: bytes | None = None) -> str:
    if salt is None:
        salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return f"pbkdf2_sha256${iterations}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        algorithm, iterations_text, salt_hex, digest_hex = stored.split("$")
        if algorithm != "pbkdf2_sha256":
            return False
        iterations = int(iterations_text)
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(digest_hex)
    except ValueError:
        return False
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return hmac.compare_digest(digest, expected)


def issue_token(user_id: int, secret: str, *, ttl_seconds: int = 14 * 24 * 3600, now: int | None = None) -> str:
    issued_at = int(time.time()) if now is None else now
    payload = {"uid": user_id, "exp": issued_at + ttl_seconds}
    body = base64.urlsafe_b64encode(json.dumps(payload, separators=(",", ":")).encode()).decode().rstrip("=")
    signature = hmac.new(secret.encode("utf-8"), body.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"{body}.{signature}"


def read_token(token: str, secret: str, *, now: int | None = None) -> int:
    try:
        body, signature = token.split(".")
    except ValueError as exc:
        raise GameError("Authentication required.", 401) from exc
    expected = hmac.new(secret.encode("utf-8"), body.encode("utf-8"), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, signature):
        raise GameError("Authentication required.", 401)
    padded = body + "=" * (-len(body) % 4)
    try:
        payload = json.loads(base64.urlsafe_b64decode(padded.encode()))
        user_id = payload["uid"]
        expires = int(payload["exp"])
    except (KeyError, ValueError, json.JSONDecodeError) as exc:
        raise GameError("Authentication required.", 401) from exc
    if isinstance(user_id, bool) or not isinstance(user_id, int):
        raise GameError("Authentication required.", 401)
    current = int(time.time()) if now is None else now
    if current >= expires:
        raise GameError("Authentication required.", 401)
    return user_id
