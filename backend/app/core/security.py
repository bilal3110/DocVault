from datetime import UTC, datetime, timedelta
import uuid

import jwt
from pwdlib import PasswordHash
from pwdlib.hashers.argon2 import Argon2Hasher

from app.core.config import get_settings

password_hasher = PasswordHash((Argon2Hasher(),))


class TokenError(Exception):
    """Raised when a JWT is invalid, malformed, or expired."""


def hash_secret(secret: str) -> str:
    """Hash a user password or document password using Argon2id."""
    return password_hasher.hash(secret)


def verify_secret(plain_secret: str, hashed_secret: str) -> bool:
    """Verify a plaintext secret against an Argon2id hash."""
    if not hashed_secret:
        return False
    try:
        return password_hasher.verify(plain_secret, hashed_secret)
    except Exception:
        return False


def create_access_token(
    user_id: uuid.UUID,
    role: str,
    expires_minutes: int | None = None,
) -> tuple[str, str, datetime]:
    """Create a signed JWT access token.

    Returns (encoded_token, jti, expires_at).
    """
    settings = get_settings()
    now = datetime.now(UTC)
    expire_delta = timedelta(
        minutes=expires_minutes if expires_minutes is not None else settings.ACCESS_TOKEN_EXPIRE_MINUTES
    )
    expires_at = now + expire_delta
    jti = str(uuid.uuid4())
    payload = {
        "sub": str(user_id),
        "role": role,
        "jti": jti,
        "iat": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
        "type": "access",
    }
    token = jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)
    return token, jti, expires_at


def decode_access_token(token: str) -> dict:
    """Decode and validate a JWT access token."""
    settings = get_settings()
    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM],
            options={"require": ["sub", "jti", "exp", "iat"]},
        )
    except jwt.ExpiredSignatureError as exc:
        raise TokenError("Session has expired. Please sign in again.") from exc
    except jwt.PyJWTError as exc:
        raise TokenError("Invalid authentication token.") from exc

    if payload.get("type") != "access":
        raise TokenError("Invalid token type.")
    return payload
